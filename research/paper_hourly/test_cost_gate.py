import unittest

import numpy as np
from cost_gate import A_MIN, filter_signals, fit, gate, path_outcome, predict


class CostGateTests(unittest.TestCase):
    def test_exit_label_cannot_cross_cutoff(self):
        bars=np.tile([100.,101.,99.,100.,1.],(10,1))
        self.assertIsNone(path_outcome(bars,(3,100,4,2),2,6))
        self.assertAlmostEqual(path_outcome(bars,(3,100,4,2),2,7),0)

    def test_training_parameters_do_not_change_when_future_bars_change(self):
        arr=np.tile([100.,101.,99.,100.,1.],(300,1))
        signals={'X':{i:(3,100,4,2) for i in range(180)}}
        features={'X':{i:np.array([i,i*i,1,i%7]) for i in range(180)}}
        m=fit({'X':arr},signals,features,0,120)
        altered=arr.copy()
        altered[120:,:4]*=3
        alt=fit({'X':altered},signals,features,0,120)
        for key in m:
            np.testing.assert_array_equal(m[key],alt[key])

    def test_minimum_atr_and_expected_move_do_not_relax(self):
        signals={'X':{1:(3,100,4,2),2:(3,100,4,2)}}
        feature={'X':{1:np.array([A_MIN]),2:np.array([A_MIN/2])}}
        model=dict(low=[0],upper=[1],center=np.array([0]),scale=np.array([1]),w=np.array([1]),intercept=0.)
        self.assertAlmostEqual(predict(model,feature['X'][1]),A_MIN)
        self.assertEqual(set(filter_signals(signals,feature,model,'atr_budget')['X']),{1})
        self.assertEqual(filter_signals(signals,feature,model,'ridge_net')['X'],{})

    def test_few_trades_and_failed_stress_reject(self):
        r={'standard':{'net':5.,'drawdown':.02,'trades':3},'stress':{'net':-1.}}
        b={'original':{'a':r,'b':r},'external':{'a':r,'b':r}}
        checks=gate(b)
        self.assertFalse(checks['positive_each'])
        self.assertFalse(checks['adequate'])
