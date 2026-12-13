"""Yön denetleyicisini sahte kapanışlarla sına. İnternet veya üretim verisi gerekmez."""
import unittest
import datetime as dt

import yon_ileri as yi

SAAT=yi.SAAT
T=20_000*86400


def defter():
    fiyatlar=[100.]*23+[108.,104.]
    x=dict(s="XYZUSDT",an=T, tespit=T+600, egitim=dt.datetime.fromtimestamp(T-2*SAAT,dt.timezone.utc).isoformat(),
           esik=8.,skor=10.,h1=True,karar_fiyat=99.,yol=fiyatlar,son=T+25*SAAT,sonuc_tespit=T+25*SAAT+23,
           yukari=True,karli=True,dogru=True,giris=100.,fiyat24=108.,cikis=104.,net=round(yi.giderli(100,104),7))
    return dict(bas=T,son=T+25*SAAT,acik={},sonuclar=[x],eksik=0)


class Dogrula(unittest.TestCase):
    def test_ayri_zaman_ve_net(self):
        d=defter()
        o=yi.yon("P1",d,T+26*SAAT)
        self.assertEqual(o["n"],1)
        self.assertEqual(o["basari_yuzde"],100.)
        self.assertEqual(len(o["engel"]),2)
        self.assertAlmostEqual(o["ort_net"],(104./100.*.9985/1.0015-1)*100,5)
        for a,y in [("tespit",T+SAAT),("son",T+24*SAAT),("egitim","2032-01-01T12:00:00+00:00"),
                    ("giris",99.),("fiyat24",104.),("dogru",False),("net",4.),("skor",7.99),
                    ("h1",False),("an",T+1),("yol",[100.]*24)]:
            d=defter()
            d["sonuclar"][0][a]=y
            with self.subTest(a=a), self.assertRaises(ValueError):
                yi.yon("P2", d, T+26*SAAT)

    def test_mukerrer_veya_grafik_uyusmazligi(self):
        d=defter()
        anahtar=("XYZUSDT",T+24*SAAT)
        o=yi.yon("P1",d,T+26*SAAT,mumlar={anahtar:108.})
        self.assertEqual(o["grafik_kontrol"],1)
        with self.assertRaises(ValueError):
            yi.yon("P1",d,T+26*SAAT,mumlar={anahtar:104.})
        with self.assertRaises(ValueError):
            yi.yon("P1",d,T+26*SAAT,es={("XYZUSDT",T):{"giris":110.}})
        d["sonuclar"]*=2
        with self.assertRaises(ValueError):
            yi.yon("P1",d,T+26*SAAT)

    def test_vadesi_gelmemis_ve_kayip_farkli(self):
        d=defter()
        d["acik"]["Y"]=dict(an=T,esik=8.,skor=9.,karar_fiyat=2.)
        d["acik"]["Z"]=dict(an=T+5*SAAT,esik=8.,skor=9.,karar_fiyat=2.)
        o=yi.yon("P1",d,T+26*SAAT)
        self.assertEqual(o["bekleyen"],1)
        self.assertEqual(o["basari_yuzde"],50.)
        self.assertEqual(o["belirsiz"],1)
        self.assertEqual(o["toplam"],2)

    def test_eski_yon_icin_yalniz_gecerli_kapanis(self):
        durum = dict(karar="AL",zaman=T+360.,fiyat=100.,sonuc=True,bitis_fiyat=108.)
        son = T+24*SAAT
        self.assertEqual(yi.ham([durum],son)["bekleyen"],1)
        self.assertEqual(yi.ham([durum],son+360)["n"],0)
        durum["teyit24"]=dict(an=son+900,fiyat=108.)
        self.assertIsNone(yi.ham([durum],son+360)["yukselme_yuzde"])
        durum["teyit24"]=dict(an=son,fiyat=99.)
        o=yi.ham([durum],son+360)
        self.assertEqual(o["farkli_yon"],1)
        self.assertEqual(o["yeniden_olculen"],1)
        self.assertEqual(o["yukselme_yuzde"],0)
        self.assertTrue(durum["sonuc"])


if __name__ == "__main__":
    unittest.main()
