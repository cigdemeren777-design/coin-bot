import unittest
import numpy as np
import pandas as pd
from four_hour import H, aggregate, promote, replay


def prices(n=12):
    return {'X':np.tile([100.,101.,99.,100.,10.],(n,1))}


class FourHourTests(unittest.TestCase):
    def test_only_completed_hours_enter_signal_bar(self):
        f=pd.DataFrame(np.arange(30).reshape(6,5)+1,columns=['o','h','l','c','v'],index=np.arange(6)*H)
        a=aggregate(f)
        self.assertEqual(list(a.index),[3*H])
        self.assertEqual(a.iloc[0]['c'],f.iloc[3]['c'])
        self.assertEqual(a.iloc[0]['v'],f.iloc[:4].v.sum())

    def test_no_btc_trend_no_trade_even_with_breakout(self):
        a=prices();clock=np.arange(12)*H
        signals={'X':{4:(True,100.,1.,False)}}
        x=replay(a,signals,{4:False},0,12,grid=clock)
        self.assertEqual((x['trades'],x['net']),(0,0))
        y=replay(a,signals,{4:False},0,12,grid=clock,filtered=False)
        self.assertEqual(y['trades'],1)
        self.assertEqual(y['exits'],{'window_end':1})

    def test_exit_on_regime_change_first_open_and_gap_not_ideal_stop(self):
        a=prices();clock=np.arange(12)*H
        signals={'X':{4:(True,100.,1.,False),8:(False,100.,1.,False)}}
        x=replay(a,signals,{4:True,8:False},0,12,grid=clock,costs=(0,0,0))
        self.assertEqual(x['exits'],{'trend_exit':1})
        a['X'][8]=[90,93,89,92,10]
        y=replay(a,signals,{4:True,8:False},0,12,grid=clock,costs=(0,0,0))
        self.assertEqual(y['exits'],{'gap_stop':1})
        self.assertAlmostEqual(y['net'],-5.)

    def test_no_trailing_update_from_unfinished_high(self):
        a=prices();clock=np.arange(12)*H
        a['X'][4]=[100,130,99,125,10]
        signals={'X':{4:(True,100.,1.,False)}}
        x=replay(a,signals,{4:True},0,12,grid=clock,costs=(0,0,0))
        self.assertEqual(x['exits'],{'window_end':1})
        self.assertAlmostEqual(x['net'],0.)

    def test_small_positive_sample_does_not_pass(self):
        a={'standard':{'trades':3,'net':10.,'drawdown':.01},'stress':{'net':2.,'drawdown':.01}}
        self.assertFalse(promote({'x':{'trend':{'test_a':a,'test_b':a}}})['passed'])
