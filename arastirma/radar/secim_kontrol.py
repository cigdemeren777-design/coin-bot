"""Ön kayıttaki karar sırası ve aynı an kıyası için küçük, sonucu elle bilinen örnekler."""
import unittest

import numpy as np

import saatlik as st
import secim
import yon


def ornek(n=8, uzunluk=90):
    t = np.tile(np.arange(uzunluk), n)
    s = np.repeat(np.arange(n), uzunluk)
    veri = dict(T=t, s=s, c=np.full(len(t),100.), atr=np.full(len(t),.05),
                semboller=np.array([f"C{i}" for i in range(n)]))
    return veri, np.ones(len(t),bool), np.zeros(len(t),bool)


class Denetim(unittest.TestCase):
    def test_ilk_saat_kazanci_hicbir_sonuca_girmez(self):
        d, f, p = ornek()
        t,s,c = d["T"], d["s"], d["c"]
        p[0] = True
        c[(s==0) & (t>=1)] = 110.
        takip = secim.ikinci_kapanis(d, f, p, secim.saatler(t,f))
        i = secim.tek(d,takip,1)
        self.assertEqual(i.tolist(),[1])
        _, sonra = st.sureler(t,s)
        y, r, eksik, basari = yon.olcum(d,sonra,i,1,.0015)
        self.assertFalse(y[0] or eksik[0] or basari[0])
        self.assertAlmostEqual(r[0],100*(.9985/1.0015-1))
        c[t>1] = 220.
        tekrar = secim.ikinci_kapanis(d, f, p, secim.saatler(t,f))
        np.testing.assert_array_equal(takip,tekrar)

    def test_digerleri_ortancasi_esitlik_sinir_ve_kesinti(self):
        d, f, p = ornek(6)
        p[0] = True
        d['c'][d["T"]==1] = [101.,100.,100.,101.,102.,104.]
        def karar():
            return secim.ikinci_kapanis(d,f,p,secim.saatler(d["T"],f))[1]
        self.assertFalse(karar())
        d['c'][1] = 101.01
        self.assertTrue(karar())
        f[-90] = False
        self.assertFalse(karar())
        f[-90] = True
        d['T'][0] = -1
        self.assertFalse(karar())

    def test_riski_onceki_saatten_al_sembolle_esitlik_boz(self):
        d,f,p = ornek()
        p[0]=p[90]=True
        d["c"][1]=d["c"][91]=101.
        def kim():
            return np.flatnonzero(secim.ikinci_kapanis(d,f,p,secim.saatler(d["T"],f))).tolist()
        self.assertEqual(kim(),[1])
        d["atr"][0] = .06
        d["atr"][1] = .01
        self.assertEqual(kim(),[91])
        d["c"][1]=99.
        d["c"][91]=98.
        self.assertEqual(kim(),[])

    def test_tek_pozisyon_ve_saat_sirasi(self):
        d, _, sec = ornek()
        sec[[2*90+5,6,30,31,56,57,84]]=True
        self.assertEqual(secim.tek(d,sec,0).tolist(),[185,30,56,84])
        self.assertEqual(secim.tek(d,sec,1).tolist(),[185,31,57,84])
        self.assertEqual(secim.tek(d,sec,2).tolist(),[185,56,84])

    def test_secim_saatinde_digerleri_eksik_dahil(self):
        d,f,p = ornek(6)
        p[0]=True
        i = np.array([0])
        t,s,c = d["T"],d["s"],d["c"]
        c[24]=c[25]=110.
        c[90+24]=c[90+25]=120.
        c[2*90+24]=c[2*90+25]=90.
        c[3*90+24]=c[3*90+25]=100.1
        c[4*90+24]=99.
        c[4*90+25]=110.
        # Son karşılaştırma coininin 25. saati kayıp. Sonraki büyük sıçrama kullanılmaz.
        c[5*90+24]=105.
        c[5*90+25]=180.
        _, sonra = st.sureler(t,s)
        sonra[5*90] = 24
        o,sat = secim.esle(d,sonra,i,secim.saatler(t,f),t*0)
        self.assertFalse(o["gecti"])
        self.assertEqual(o["diger_adet"],5)
        self.assertEqual(o["diger_eksik"],1)
        self.assertEqual(o["secim"]["gun_ort"]["birlikte"],100.)
        self.assertEqual(o["diger"]["gun_ort"]["birlikte"],20.)
        self.assertEqual(o["diger"]["gun_ort"]["yukari"],60.)
        self.assertEqual(o["diger"]["gun_ort"]["karli"],40.)
        self.assertEqual(o["fark"]["gun_ort"]["birlikte"],80.)
        self.assertLess(o["diger"]["gun_ort"]["stres"],-10.)
        self.assertEqual(sat[0]["f1"],100.)
        f[90] = False
        o,sat = secim.esle(d,sonra,i,secim.saatler(t,f),t*0)
        self.assertEqual(o["eslesmeyen"],1)
        self.assertFalse(o["gecti"])
        self.assertEqual(sat[0]["diger_adet"],4)

    def test_gunde_yuz_islem_de_bir_gun(self):
        gun = np.r_[np.zeros(100,int),7,14,21]
        x = np.r_[np.ones(100)*20.,-1.,-2.,-3.]
        a = np.tile(x[:,None],(1,5))
        oo=secim.alt_sinirlar(gun,dict(secim=a,diger=a,fark=a-a))
        self.assertEqual(oo["gun"],4)
        self.assertEqual(oo["secim"]["gun_ort"]["net"],3.5)
        self.assertEqual(oo["fark"]["alt"]["net"],0.)
        self.assertLess(oo["secim"]["alt"]["net"],0.)

    def test_etiketin_fiyat_ve_zaman_denetimi(self):
        d,_,_ = ornek(2,50)
        d.update(k=np.zeros((1,100)),nolar=[1],o=d["c"],l=d["c"],hi=d["c"],r=np.zeros(100),
                 h=np.full(100,1e7),v=np.full(100,1e5))
        d["r"][-1] = np.nan
        self.assertEqual(secim.dogrula(d,1)["dogrulanan_fiyat_cifti"],52)
        with self.assertRaises(ValueError):
            secim.dogrula(d,0)
        d["r"][0] = .0001
        with self.assertRaises(ValueError):
            secim.dogrula(d,1)
        d["r"][0]=0
        d["T"][1]=0
        with self.assertRaises(ValueError):
            secim.dogrula(d,1)


if __name__ == "__main__":
    unittest.main()
