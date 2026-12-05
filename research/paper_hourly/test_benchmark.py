import json
import unittest

import numpy as np
from benchmark import H, close_bar, gate, replay


class HourlyTests(unittest.TestCase):
    def test_market_gap_and_ambiguous_candle(self):
        self.assertEqual(close_bar([89,107,88,102],95,105,0,False),(89,'stop'))
        self.assertEqual(close_bar([101,107,90,102],95,105,0,False),(95,'stop'))

    def test_stop_of_weekly_system_has_no_profit_target(self):
        self.assertEqual(close_bar([101,200,100,102],95,None,0,True),(102,'timeout'))

    def test_timed_exit_costs_and_next_open_only(self):
        a=np.tile([100,101,99,100,1000],(6,1)).astype(float)
        a[0,1]=300
        grid=np.arange(len(a))*H
        out=replay({'BTCUSDT':a},{'BTCUSDT':{0:(5,100,4,2)}},0,6,(.001,.0005,0),grid)
        self.assertEqual(out['exits'],{'timeout':1})
        self.assertAlmostEqual(out['net'],50*((1-.001)**2*(1-.0005)/(1+.0005)-1),places=8)
        self.assertAlmostEqual(out['same_path_before_cost'],0)
        json.dumps(out,allow_nan=False)

    def test_no_trade_crosses_window(self):
        a=np.tile([100,101,99,100,1000],(6,1)).astype(float)
        out=replay({'BTCUSDT':a},{'BTCUSDT':{2:(5,100,4,2)}},0,6,grid=np.arange(len(a))*H)
        self.assertEqual(out['trades'],0)

    def test_gating_rejects_small_sample_even_if_positive(self):
        part={'base':{'net':10.,'by_symbol':{'BTCUSDT':5.,'ETHUSDT':5.},'daily':[1.]*20,'trades':5,'drawdown':.01},'stress':{'net':5.}}
        z=gate({'test_a':part,'test_b':part},'weekly_rotation')
        self.assertFalse(z['advance'])
        self.assertFalse(z['checks']['sufficient_trades'])
