# EnergyFlex

An educational Python tool for scheduling distributed photovoltaic (PV) generation, stationary battery storage, a bidirectional electric vehicle (V2G), and shiftable electrical demand under a no-export constraint.

EnergyFlex uses mixed-integer linear programming (MILP) through SciPy/HiGHS. It is an early-stage simulation project, not a production controller or a reproduction of a research paper. All bundled inputs are synthetic. The initial implementation was developed with AI assistance.

## Features

- Dispatch PV, grid import, stationary storage, and a connected EV.
- Respect battery energy limits, charging/discharging efficiency and mutually exclusive operating modes.
- Schedule flexible load within a specified window while preserving total energy.
- Respect EV plug-in availability and departure energy requirements for one parking session.
- Compare V2G enabled and disabled scenarios; export CSV and optional PNG plots.

## Quick start

Python 3.10 or newer is required. From a terminal in this repository:

```sh
python -m pip install -r requirements.txt
python energyflex.py --output dispatch.csv --plot dispatch.png
python energyflex.py --input examples/day.csv --config examples/no_v2g.json --output no_v2g.csv
python -m unittest discover -s tests -v
```

The first command installs the dependencies; the second runs the built-in synthetic day. The third disables bidirectional EV discharge. The program prints grid energy cost (in the input tariff currency) and curtailed PV energy (kWh).

## Input format

Supply a CSV with one row per equal-duration time step. The default step is one hour; set `dt` in the JSON configuration for other resolutions.

| Column | Meaning |
| --- | --- |
| `pv_kw` | Available PV power, kW |
| `base_kw` | Non-shiftable electrical demand, kW |
| `price` | Nonnegative grid energy tariff, currency/kWh |
| `ev_connected` | 1 if the EV is plugged in, otherwise 0 |
| `flex_allowed` | 1 if flexible load can run, otherwise 0 |

The JSON config overrides any entries in `DEFAULT` in `energyflex.py`. Battery and EV capacities/initial/target energy and flexible energy are in kWh; power ratings are in kW. `efficiency` applies separately to charging and discharging. `v2g` is a boolean and `throughput_cost` is a nonnegative cost per kWh of battery/EV charge or discharge. The EV must have a single contiguous connection session; no driving energy is modeled. Its initial state represents arrival energy, and its target is a minimum departure energy. The stationary battery returns to its initial energy by the end of the horizon.

## Model

For each interval, grid import plus PV and discharge equals base demand, flexible demand, charging and PV curtailment. Grid import and curtailment are nonnegative, and curtailment cannot exceed available PV. Storage states follow the usual efficiency-adjusted energy balance. Binary mode variables prevent simultaneous charge and discharge of each device. Flexible load satisfies its time window, power cap and total energy requirement. The objective minimizes imported electricity cost plus a small throughput cost; PV curtailment is reported, not independently minimized. Grid charging is allowed, and the model does not track the provenance of stored energy.

## Outputs and limitations

The output CSV includes time-step index, grid import, curtailment, device charging/discharging, flexible load, storage states, PV power and base load. All flow quantities are kW; SOC columns are kWh. The optional plot shows selected power series.

This first version assumes perfect forecasts, one EV session, deterministic tariffs, a single electrical bus and fixed storage capacities. It does not model distribution-network constraints, degradation physics, charging-service fees, emissions, PV-origin accounting or uncertainty. Do not use it to control real electrical equipment or make investment decisions without independent engineering validation.

## Contributing

Bug reports and reproducible examples are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). The project is distributed under the MIT License. See [LICENSE](LICENSE).
