from unittest import TestCase
from unittest.mock import patch
from botlar import ortak as o, bot_karne as bk, denetci as d, b_hacim as h
H = 3600000

class D(TestCase):
    def test_kesit(self):
        g = o.Genel()
        g.kesit_ms = 301*H - 1
        ham = [[i*H,1,1,1,1,1,(i+1)*H-1,1,1,1] for i in range(301)]
        with patch.object(o, "binance", return_value=ham):
            self.assertEqual(g.veri("A").mumlar("1h")[-1].t,299*H)
            ham.pop(40)
            self.assertRaises(o.VeriYok, g.veri("B").mumlar, "1h")
    def test_fon(self):
        a = [(i*H,.0001) for i in [0,8,16]]
        b = a + [(i*H,.0001) for i in [17,18,19,20]]
        self.assertEqual(o._normallestir(a),[x for x in o._normallestir(b) if x[0]<=16*H])
    def test_karne(self):
        self.assertEqual(bk.hukum({"U":dict(n=800,kume=8,z=0,fark=0)},1,200,14),"az_veri")
    def test_duz(self):
        self.assertEqual(o.rsi_seri([1]*15)[-1],50)
        v=d.SinavGenel().veri("SINAVUSDT")
        for x in v.m["1h"]:
            x.v=x.qv=0
        self.assertRaises(o.VeriYok,h.vwap,v,{})
        self.assertFalse(d._bagimsiz(41,v))
