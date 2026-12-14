import unittest
import numpy as np
from energyflex import DEFAULT, example, optimize

class DispatchTests(unittest.TestCase):
    def test_balance_and_soc(self):
        a = example(); r = optimize(a); p = DEFAULT
        np.testing.assert_allclose(r['grid']+a[:,0]+r['battery_discharge']+r['ev_discharge'],
            a[:,1]+r['flex']+r['battery_charge']+r['ev_charge']+r['curtail'],atol=1e-7)
        for s,c,d,initial in [('battery_soc','battery_charge','battery_discharge',p['battery_initial']),
                              ('ev_soc','ev_charge','ev_discharge',p['ev_initial'])]:
            np.testing.assert_allclose(np.diff(np.r_[initial,r[s]]),p['dt']*(p['efficiency']*r[c]-r[d]/p['efficiency']),atol=1e-7)
            self.assertTrue(np.all(r[c]*r[d] < 1e-7))
        self.assertAlmostEqual(sum(r['flex'])*p['dt'],p['flexible_kwh'])
        self.assertAlmostEqual(r['battery_soc'][-1],p['battery_initial'])
        self.assertGreaterEqual(r['ev_soc'][-1]+1e-7,p['ev_target'])
        self.assertTrue(np.all(r['grid'] >= -1e-7))
        self.assertTrue(np.allclose(r['ev_charge'][a[:,3]==0],0))
        self.assertTrue(np.allclose(r['ev_discharge'][a[:,3]==0],0))
    def test_v2g_disabled(self):
        r = optimize(example(),{'v2g':False})
        np.testing.assert_allclose(r['ev_discharge'],0,atol=1e-7)
    def test_infeasible(self):
        with self.assertRaises(RuntimeError): optimize(example(),{'flexible_kwh':1000})
    def test_invalid(self):
        with self.assertRaises(ValueError): optimize([[-1,1,1,1,1]])

if __name__ == '__main__': unittest.main()
