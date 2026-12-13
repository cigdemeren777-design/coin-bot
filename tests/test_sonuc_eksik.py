"""Sinyalin oluşumu, daha sonra veri bulunmasına bağlanamaz."""
import json
import tempfile
import unittest
from pathlib import Path

import geritest as g
from calistir import olasilik_satiri
from botlar import islem, ortak
from test_geritest import sahte_veri

S = g.SAAT
KR = {"al": {"secilen": "agirlikli", "esik": 1.}}


def satir(i, s="A", sk=4., taban=99., tavan=101.):
    return dict(s=s, T=i*S, c=100., l=taban, hi=tavan, sk=sk, atr=.04, r=None, r72=None)


class ZamanSiniri(unittest.TestCase):
    def test_acik_islem_eksik_gecmiste_gerceklesen_temas(self):
        def mum(i,lo=99.,hi=101.,o=100.):
            return ortak.Mum([i*900000,o,hi,lo,100.,1,0,1,1,.5])
        class Genel:
            def veri(self,s):
                return self
            def mumlar(self,aralik):
                return seri if aralik=="15m" else []
        for erken in (True,False):
            seri = [mum(0,80.,110.,82.) if erken else mum(0), mum(2,95.,112.)]
            x = dict(giris=100.,zaman=0,stop=90.,hedef=110.,sembol="A",vade_saat=24)
            a = {"A":x}
            _,kapanan = islem.guncelle(a, [], {}, Genel(), 90000, "t", None)
            if erken:
                self.assertEqual(kapanan[0]["sonuc"],"STOP")
                self.assertEqual(kapanan[0]["cikis"],82.)
                self.assertEqual(kapanan[0]["bitis"],900.)
            else:
                self.assertFalse(kapanan)
                self.assertTrue(a["A"]["veri_bekliyor"])

    def test_kesin_eski_kural_bosluk_ve_komisyon(self):
        def mum(i, o=100., hi=101., lo=99.):
            return ortak.Mum([i*S,o,hi,lo,o,1,0,1,1,.5])
        k = [mum(0),mum(1, 85, 112, 83)]
        ne, getiri = g._kesin_sonuc(k,0,100.,10.)
        self.assertEqual(ne,"STOP")
        self.assertAlmostEqual(getiri,-15.)
        k = [mum(0),mum(2, 102, 113, 99)]
        self.assertEqual(g._kesin_sonuc(k,0,100.,10.),(None,None))
        k[1].t=S
        self.assertEqual(g._kesin_sonuc(k,0,100.,10.)[0],"HEDEF")
        z=g._kesin_ozeti([("SURE",.1,i*S) for i in range(30)],1)
        self.assertGreater(z["ort_getiri"],0)
        self.assertLess(z["ort_net"],0)
        self.assertLess(z["tam_kayip_net"],-3)
        self.assertFalse(g._kesin_karli(z,[z]*6))

    def test_hedef_ve_stop_esitliginde_fiyat_hassasiyeti(self):
        self.assertEqual(islem.hedef_fiyati(100., None, "y10"),110.)
        self.assertTrue(ortak.hedefe_degdi(110.,100.*1.1))
        self.assertTrue(ortak.stopa_degdi(.3,.1*3-.0000000000000001))
        self.assertFalse(ortak.hedefe_degdi(.00000011,.000000110001))
        self.assertFalse(ortak.stopa_degdi(.000000110001,.00000011))
        yol=[satir(0),satir(1, tavan=110.),satir(72,"B",0)]
        self.assertEqual(g.hedef_olasiligi(yol, KR, 2)["hedef"],1)
        islem1=g.islem_simulasyonu(yol,KR,cikis="sure",hedef="y10",vade=72)
        self.assertAlmostEqual(islem1[0][0],10.)

    def test_eksik_veride_tahmin_yuzdesi_yok(self):
        tam = dict(adet=40, hedef_oran=30., stop_oran=20.)
        for eksik in ("sinyal", "rastgele"):
            b = dict(sinyal=tam,rastgele=tam)
            b[eksik] = dict(tam,eksik=2)
            yazi = olasilik_satiri(b)
            self.assertIn("belirsiz",yazi)
            self.assertNotIn("%",yazi)

    def test_dilim_oncesi_eksik_silinmez(self):
        yol=[dict(satir(i,sk=i),kc=[(None,None)]*len(g.CIKISLAR),r=1 if i%2 else None)
             for i in range(200)]
        sd=g.skor_dilimleri(yol,"sk")
        self.assertEqual(len(sd),10)
        self.assertTrue(all(x["eksik"]==10 and x["isabet"]==50. for x in sd))
        self.assertEqual(g._al_ozeti([dict(satir(0),r=-90.)],1,0.)["tam_kayip"],-90.)

    def test_delist_son_kararlar_kaybolmaz(self):
        veri, korku = sahte_veri(2, 560)
        tam, _ = g.noktalari_hesapla(veri, korku, adim=1, is_parcacigi=1)
        del veri["C1USDT"]["1h"][-32:]
        kesik, nolar = g.noktalari_hesapla(veri, korku, adim=1, is_parcacigi=1)
        bos = [x for x in kesik if x["r"] is None]
        self.assertEqual(len(bos), 24)
        for x in bos:
            self.assertEqual(x["s"], "C1USDT")
            once = next(v for v in tam if v["s"] == x["s"] and v["T"] == x["T"])
            self.assertIsNotNone(once["r"])
            for k in ("k","c","atr","h","o","bt","ct"):
                self.assertEqual(once[k], x[k])
        with tempfile.TemporaryDirectory() as d:
            yol = Path(d)/"nokta.json.xz"
            g.dokum_yaz(kesik, nolar, veri, yol)
            y, _, ham = g.dokum_oku(yol)
            self.assertEqual(ham["etiket_eksik"], 24)
            self.assertEqual(len([x for x in y if x["r"] is None]), 24)
            self.assertEqual(y[-1]["o"], bos[-1]["o"])
        with self.assertRaises(ValueError):
            g.model_ogren(bos, nolar)

    def test_72_saat_sonrasi_bilinmese_de_stop_ve_hedef(self):
        yol = [satir(0), satir(1, taban=74., tavan=125.), satir(2), satir(94,"B",0)]
        yol[1]["o"] = 80.
        for stop in (True, False):
            if not stop:
                yol[1].update(l=99., o=100.)
            h = g.hedef_olasiligi(yol, KR, 2)
            self.assertEqual(h["adet"], 1)
            self.assertEqual(h["stop"], int(stop))
            self.assertEqual(h["hedef"], int(not stop))
            x = g.islem_simulasyonu(yol, KR, cikis="sure", hedef="y10", vade=72)
            self.assertEqual(len(x), 1)
            self.assertAlmostEqual(x[0][0], -20. if stop else 10.)
            self.assertEqual(x[0][2], 1.)

    def test_boslukta_eksik_islem_ve_ikinci_giris(self):
        yol = [satir(0), satir(2), satir(3, tavan=121), satir(100,"B",0)]
        # 0. saatteki işlemin sonu bilinmeden 2. saatte tekrar girilemez.
        h = g.hedef_olasiligi(yol, KR, 2)
        self.assertEqual(h, dict(adet=0, hedef=0, stop=0, eksik=1))
        self.assertEqual(g._olasilik_orani(h)["hedef_alt"], 0)
        eksik = []
        self.assertEqual(g.islem_simulasyonu(yol, KR, cikis="sure", hedef="y10", vade=72, eksikler=eksik), [])
        self.assertEqual(eksik, [("A",0)])
        o = g._islem_ozeti([(2., 0, 72)], len(eksik))
        self.assertGreater(o["ort_net"], 0)
        self.assertLess(o["tam_kayip_net"], -49)
        self.assertEqual(o["eksik"], 1)

    def test_sinir_ve_eksik_payda(self):
        v = [satir(i) for i in range(25)]
        for x in v:
            x["r"] = 1. if (x["T"]//S)%2 else None
        o = g._al_ozeti(v[:2], 2, .5)
        self.assertEqual(o["isabet"], 50)
        self.assertEqual(o["eksik"], 1)
        self.assertEqual(o["tam_kayip"], -49.5)
        self.assertEqual(o["ort_getiri"], 1)
        v[-1]["c"] = 105.
        self.assertAlmostEqual(g.islem_simulasyonu(v, KR, cikis="sure")[0][0], 5.)

    def test_ileri_sinav_eksik_kayit(self):
        veri, korku = sahte_veri(3, 790)
        del veri["C2USDT"]["1h"][-49:]
        noktalar, nolar = g.noktalari_hesapla(veri, korku, adim=1, is_parcacigi=1)
        r = g.analiz(noktalar, nolar)
        dogrulama = r["dogrulama"]
        self.assertEqual(sum(k["eksik"] for k in dogrulama["katlar"]),24)
        b = g.rapor(r, noktalar, nolar, {}, 0, 3)
        self.assertEqual(b["donem"]["etiket_eksik"], 24)
        json.dumps(b,allow_nan=False)
        for kat in dogrulama["katlar"]:
            self.assertEqual(kat["egitim"],sum(x["r"] is not None and x["T"]+g.EN_UZUN_VADE*S<kat["bas"] for x in noktalar))
