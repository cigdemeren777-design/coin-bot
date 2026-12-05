import json
import unittest
import numpy as np
from backtest import exit_from_bar, promotion_gate, replay

class ReplayTest(unittest.TestCase):
    def test_worse_gap_and_ambiguous_bar(self):
        p={'stop':98,'target':105}
        self.assertEqual(exit_from_bar([94,107,92,103],p,0,False),(94,'stop'))
        self.assertEqual(exit_from_bar([100,107,95,103],p,0,False),(98,'stop'))
        self.assertEqual(exit_from_bar([106,107,101,103],p,0,False),(105,'target'))

    def test_delays_entry_until_next_open(self):
        a=np.tile([100.,101.,99.,100.,5.],(40,1))
        a[0]=[100,200,1,100,5]
        out=replay({'BTCUSDT':a},{'BTCUSDT':{0:(2,100)}},0,40,spread=0)
        json.dumps(out,allow_nan=False)
        self.assertEqual(out['trades'],1)
        self.assertEqual(out['by_exit'],dict(timeout=1))
        self.assertLess(out['net'],0)

    def test_split_boundary_and_open_gap_guard(self):
        a=np.tile([100.,101.,99.,100.,5.],(40,1))
        a[1]=[103,104,99,100,5]
        out=replay({'BTCUSDT':a},{'BTCUSDT':{0:(2,100),10:(2,100)}},0,40)
        self.assertEqual(out['trades'],0)

    def test_costs_deducted_once_per_side(self):
        a=np.tile([100.,101.,99.,100.,5.],(40,1))
        for fee,slip in [(0,0),(.001,.0005)]:
            out=replay({'BTCUSDT':a},{'BTCUSDT':{0:(2,100)}},0,40,fee=fee,slip=slip,spread=0)
            self.assertAlmostEqual(out['net'],50*((1-fee)**2*(1-slip)/(1+slip)-1),places=8)

    def test_does_not_promote_a_small_or_concentrated_positive_result(self):
        sample={'net':8,'trades':2,'by_symbol':{'BTCUSDT':8},'bootstrap5':1,'drawdown':.02}
        gate=promotion_gate(sample,sample,sample)
        self.assertFalse(gate['pass'])
        self.assertFalse(gate['checks']['enough_holdout_trades'])
        self.assertFalse(gate['checks']['holdout_concentration_below_50_pct'])
