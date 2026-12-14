"""Educational, no-export energy scheduling with SciPy MILP."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint

DEFAULT = dict(dt=1., battery_kwh=20., battery_kw=5., battery_initial=10.,
               ev_kwh=40., ev_kw=7., ev_initial=20., ev_target=26.,
               efficiency=.95, flexible_kwh=12., flexible_kw=4.,
               v2g=True, throughput_cost=.005)
FIELDS = ('pv_kw', 'base_kw', 'price', 'ev_connected', 'flex_allowed')
NAMES = ('grid', 'curtail', 'battery_charge', 'battery_discharge', 'ev_charge',
         'ev_discharge', 'flex', 'battery_soc', 'ev_soc', 'battery_mode', 'ev_mode')


def example():
    h = np.arange(24)
    return np.column_stack((np.maximum(0, 14*np.sin(np.pi*(h-6)/12)),
                            5 + 2*((h >= 17) & (h < 22)),
                            np.where((h >= 17) & (h < 22), .32, .12),
                            (h >= 8) & (h < 20), (h >= 9) & (h < 21)))


def optimize(data, config=None):
    """Return a dispatch dictionary; power in kW, state of charge in kWh."""
    p = DEFAULT | (config or {})
    if set(p) != set(DEFAULT) or any(not np.isfinite(float(v)) for v in p.values()):
        raise ValueError('Unknown or nonfinite configuration value')
    a = np.asarray(data, dtype=float)
    if a.ndim != 2 or a.shape[1] != 5 or not len(a) or not np.isfinite(a).all():
        raise ValueError('Expected nonempty finite N x 5 input')
    if (a < 0).any() or not np.isin(a[:, 3:], [0, 1]).all():
        raise ValueError('Nonnegative inputs and binary availability required')
    if any(v < 0 for v in p.values()) or not 0 < p['efficiency'] <= 1 or p['dt'] <= 0:
        raise ValueError('Invalid configuration bounds')
    if p['battery_initial'] > p['battery_kwh'] or max(p['ev_initial'], p['ev_target']) > p['ev_kwh']:
        raise ValueError('SOC exceeds capacity')
    pv, base, price, connected, allowed = a.T
    session = np.flatnonzero(connected)
    if len(session) and session[-1]-session[0]+1 != len(session):
        raise ValueError('Only one contiguous EV session is supported')
    n = len(a); dt = p['dt']; eta = p['efficiency']; size = len(NAMES)*n
    def ix(k,t): return k*n+t
    upper = np.concatenate((np.full(n, np.inf), pv, np.full(n,p['battery_kw']),
        np.full(n,p['battery_kw']), connected*p['ev_kw'], connected*p['ev_kw']*bool(p['v2g']),
        allowed*p['flexible_kw'], np.full(n,p['battery_kwh']), np.full(n,p['ev_kwh']),
        np.ones(n), np.ones(n)))
    obj = np.zeros(size); obj[:n] = price*dt; obj[2*n:6*n] = p['throughput_cost']*dt
    integrality = np.zeros(size); integrality[9*n:] = 1
    rows, lo, hi = [], [], []
    def add(terms, lower, higher):
        row = np.zeros(size)
        for k,t,v in terms: row[ix(k,t)] += v
        rows.append(row); lo.append(lower); hi.append(higher)
    for t in range(n):
        # grid + PV + discharge = load + charging + curtailment
        add([(k,t,v) for k,v in enumerate([1,-1,-1,1,-1,1,-1])], base[t]-pv[t], base[t]-pv[t])
        for ch,dis,soc,mode,power,initial in [(2,3,7,9,p['battery_kw'],p['battery_initial']),
                                             (4,5,8,10,p['ev_kw'],p['ev_initial'])]:
            terms = [(soc,t,1),(ch,t,-eta*dt),(dis,t,dt/eta)]
            if t: terms.append((soc,t-1,-1))
            add(terms, 0 if t else initial, 0 if t else initial)
            add([(ch,t,1),(mode,t,-power)], -np.inf, 0)
            add([(dis,t,1),(mode,t,power)], -np.inf, power)
    add([(6,t,dt) for t in range(n)], p['flexible_kwh'], p['flexible_kwh'])
    add([(7,n-1,1)], p['battery_initial'], p['battery_initial'])
    # One EV session, no off-site energy consumption modeled.
    add([(8,n-1,1)], p['ev_target'], p['ev_kwh'])
    res = milp(obj, integrality=integrality, bounds=Bounds(np.zeros(size),upper),
               constraints=LinearConstraint(np.asarray(rows),lo,hi))
    if not res.success: raise RuntimeError('Optimization failed: '+res.message)
    out = {name:res.x[k*n:(k+1)*n] for k,name in enumerate(NAMES[:9])}
    out['pv_kw'] = pv; out['base_kw'] = base
    out['grid_cost'] = float(np.dot(price,out['grid'])*dt)
    out['curtail_kwh'] = float(sum(out['curtail'])*dt)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, help='CSV with columns '+','.join(FIELDS))
    parser.add_argument('--config', type=Path, help='JSON overrides of DEFAULT')
    parser.add_argument('--output', type=Path, default=Path('dispatch.csv'))
    parser.add_argument('--plot', type=Path, help='Optional PNG plot')
    args = parser.parse_args()
    data = example()
    if args.input:
        with args.input.open(newline='') as f:
            data = [[float(r[k]) for k in FIELDS] for r in csv.DictReader(f)]
    config = json.loads(args.config.read_text()) if args.config else {}
    result = optimize(data, config)
    keys = list(NAMES[:9])+['pv_kw','base_kw']
    with args.output.open('w',newline='') as f:
        writer = csv.writer(f); writer.writerow(['step']+keys)
        writer.writerows([i,*[float(result[k][i]) for k in keys]] for i in range(len(data)))
    if args.plot:
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(9,4))
        for k in ('pv_kw','grid','base_kw','flex','battery_discharge','ev_discharge'):
            ax.plot(result[k],label=k)
        ax.set(xlabel='Time step',ylabel='Power (kW)'); ax.legend(ncol=2); fig.tight_layout()
        fig.savefig(args.plot,dpi=150); plt.close(fig)
    print(json.dumps({k:result[k] for k in ('grid_cost','curtail_kwh')},indent=2))


if __name__ == '__main__':
    main()
