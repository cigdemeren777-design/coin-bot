"""Gerçek zamanlı kâğıt kayıtlarında giriş ve ölçüm anları birbirinin yerini alamaz."""
import unittest

from botlar import radar
from test_radar import Piyasa, AN, SAAT, mum


class YolDenetimi(unittest.TestCase):
    def test_geciken_tarama_ve_23_saatlik_yataylik(self):
        g,h=Piyasa(),{}
        egitim="2024-10-03T18:00:00+00:00"
        radar.deney(h,g,AN+731,{"X":9.5},9.,egitim)
        g.d["1h"].extend(mum(AN+i*SAAT,c=110.) for i in range(1,27))
        r = radar.deney(h,g,AN+24*SAAT+30,{},None)
        x = r["yon24"]["P1"]
        self.assertEqual((x["toplam"],x["acik"]),(0,1))
        self.assertEqual(x["izlenen"][0]["yol"],[110.]*24)
        self.assertNotIn("dogru",x["izlenen"][0])
        # Bir daha önceki mumlar gelmezse okuduğumuz fiyatları kaybetme.
        g.d["1h"]=g.d["1h"][-2:]
        r = radar.deney(h,g,AN+27*SAAT,{},None)
        x = r["yon24"]["P1"]["son"][0]
        self.assertEqual(x["tespit"],AN+731)
        self.assertEqual(x["egitim"],egitim)
        self.assertEqual(x["son"],AN+25*SAAT)
        self.assertTrue(x["yukari"])
        self.assertFalse(x["karli"] or x["dogru"])
        self.assertLess(x["net"],0.)
        self.assertEqual(len(x["yol"]),25)
        radar.deney(h,g,AN+28*SAAT,{},None)
        self.assertEqual(len(h["ileri"]["P1"]["sonuclar"]),1)

    def test_yinelenen_mum_farkliysa_sonucu_uydurma(self):
        g,h=Piyasa(),{}
        radar.deney(h,g,AN,{"X":2.},1.)
        g.d["1h"].append(mum(AN+SAAT,c=99.))
        radar.deney(h,g,AN+SAAT,{},None)
        g.d["1h"][-1]=mum(AN+SAAT,c=101.)
        g.d["1h"].extend(mum(AN+i*SAAT,c=105.) for i in range(2,26))
        y = radar.deney(h,g,AN+25*SAAT,{},None)["yon24"]["P1"]
        self.assertEqual((y["dogru"],y["toplam"],y["belirsiz"]),(0,1,1))
        self.assertTrue(y["izlenen"][0]["celiski"])
        self.assertEqual(y["izlenen"][0]["yol"],[99.])

    def test_guncel_tahmin_olmasa_da_eski_kayit_tamamlanir(self):
        g,h=Piyasa(),{}
        radar.deney(h,g,AN,{"X":4.},1.)
        g.d["1h"].extend(mum(AN+i*SAAT,c=101. if i==1 else 110.) for i in range(1,26))
        y = radar.deney(h,g,AN+25*SAAT,{},None)
        self.assertFalse(y["aktif"])
        z = y["yon24"]["P1"]
        self.assertEqual(z["dogru"],1)
        self.assertEqual(z["toplam"],1)
        self.assertEqual(z["son"][0]["giris"],101.)
        self.assertEqual(z["son"][0]["cikis"],110.)
        self.assertFalse(y["otomatik_terfi"])

    def test_gecerli_json_ama_defter_kaybi(self):
        import copy
        g,h=Piyasa(),{}
        deney=radar.deney(h,g,AN+731,{"X":9.5},9.)
        g.d["1h"].append(mum(AN+SAAT,c=99.))
        deney=radar.deney(h,g,AN+SAAT,{},None)
        o=copy.deepcopy({"radar":{"surum":2,"deney":deney}, "islemler":{"acik":[],"son":[]}})
        veri=dict(KARNE=[],ISLEM={},ISLEM_GECMIS=[],ONCEKI={},BOTKARNE={},RADAR2=h)
        radar.hafiza_kontrol(veri,o)
        h["ileri"]["P1"]["acik"]["X"]["yol"][0]=85.
        with self.assertRaises(RuntimeError):
            radar.hafiza_kontrol(veri,o)
        h["ileri"]["P1"]["acik"]={}
        with self.assertRaises(RuntimeError):
            radar.hafiza_kontrol(veri,o)
        del veri["RADAR2"]
        with self.assertRaises(RuntimeError):
            radar.hafiza_kontrol(veri,o)
