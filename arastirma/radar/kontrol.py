"""Bağımsız kontroller. Araştırma dizininden python kontrol.py ile çalıştırılır."""
import sys
import unittest
from pathlib import Path

import numpy as np

import gunluk
import saatlik
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import geritest
import ileri_rapor
from botlar import radar


class Kontroller(unittest.TestCase):
    def test_zaman_ve_yol(self):
        t = np.r_[np.arange(75), 77, 78, 79, 80]
        s = np.r_[np.zeros(78), 1]
        once, sonra = saatlik.sureler(t, s)
        np.testing.assert_array_equal(sonra[-5:], [0, 2, 1, 0, 0])
        np.testing.assert_array_equal(once[-5:], [74, 0, 1, 2, 0])
        d = dict(T=t, s=s, c=np.full(len(t), 100.), l=np.full(len(t), 98.), atr=np.full(len(t), .05))
        d['l'][1] = 60  # giriş saatinin başında daha coin yok
        d['l'][73] = 70  # girişten sonraki 72. saat
        d['l'][79-1] = 10  # başka sembol
        i, bit, carpan, stop, kopuk = saatlik.sonuclar(d, sonra, np.array([0, 74, 75]), 1)
        np.testing.assert_array_equal(i, [0, 75])
        np.testing.assert_array_equal(bit, [73, 79])
        np.testing.assert_allclose(carpan, [.9, 1.])
        np.testing.assert_array_equal(stop, [True, False])
        np.testing.assert_array_equal(kopuk, [False, True])

    def test_dilim_degisince_ayni_coin_iki_kez_alinmaz(self):
        t = np.arange(170)
        s = np.zeros(len(t), int)
        d = dict(T=t, s=s, c=np.full(len(t), 100.), l=np.full(len(t), 98.), atr=np.full(len(t), .05),
                 semboller=['A'])
        v = saatlik.simule(d, np.ones(len(t), bool), t//60, saatlik.sureler(t, s)[1], 1)
        np.testing.assert_array_equal(v['kat'], [0, 1, 2])
        np.testing.assert_array_equal(v['kayip'], [False, False, True])

    def test_geritest_puan_esitligi(self):
        rng = np.random.default_rng(123)
        t = np.arange(2400)
        nolar = [1, 2, 3, 70, 61]
        oy = rng.choice(list('UuDdx-!'), size=(len(t), len(nolar)))
        arti = (oy[:, 1] == 'U') | ((oy[:, 4] == 'u') & (oy[:, 2] != 'D')) | (rng.random(len(t)) > .65)
        noktalar = [dict(k=''.join(x), r=1 if a else -1, T=int(i)*geritest.SAAT, atr=.02)
                    for i, a, x in zip(t, arti, oy)]
        k = np.frombuffer(''.join(x['k'] for x in noktalar).encode(), np.uint8).reshape(oy.shape).T
        kod, esit = saatlik.oylar(dict(k=k, T=t, nolar=nolar))
        w = saatlik.agirliklar(t, nolar, kod, t, arti)
        p = saatlik.puanla(kod, w, t)
        _, _, gw = geritest.agirlik_hesapla(noktalar, nolar)
        geritest._hazirla(noktalar, nolar, {'agirlik': gw, 'rejim': {'agirlik': {}}})
        np.testing.assert_array_equal(p, [x['sk'] for x in noktalar])
        np.testing.assert_array_equal(esit, [geritest.karne.esit_al(x['y'], x['a']) for x in noktalar])
        al, ust = saatlik.esikler(p, esit)
        self.assertEqual(al, max(.5, geritest._yuzdelik(p.tolist(), max(.02, esit.mean()))))
        self.assertEqual(ust, geritest._pay_esigi(noktalar, {'al': {'secilen': 'agirlikli', 'esik': al}}, .1))

    def test_gelecegi_degistirmek_ozelligi_etkilemez(self):
        n = 500
        d = dict(T=np.arange(n), s=np.zeros(n, int), c=np.arange(n)+100., l=np.arange(n)+99.,
                 hi=np.arange(n)+102., atr=np.full(n,.03), h=np.full(n,1e8), v=np.full(n, 1e7),
                 bt=np.ones(n), ct=np.ones(n), semboller=['BTCUSDT'])
        a = saatlik.ozellikler(d)
        for x in ('c', 'l', 'hi', 'atr', 'v', 'h', 'ct', 'bt'):
            d[x][251:] *= 100
        b = saatlik.ozellikler(d)
        for aa, bb in zip(a[:-1], b[:-1]):
            np.testing.assert_allclose(aa[:251], bb[:251])

    def test_portfoy_satis_ve_alim_masrafi(self):
        f = np.array([[100.,100.], [200.,100.], [300.,80.], [500.,200.]])
        sin = np.array([[True, True],[False, False],[False, False],[False, False]])
        v, kapanan, acik = gunluk.portfoy(f, sin, .0015, 1)
        self.assertAlmostEqual(v[0], 1.)
        self.assertAlmostEqual(v[1], 1./1.0015)
        self.assertAlmostEqual(v[2], .5*(1.5+.8)*.9985/1.0015)
        self.assertEqual(v[2], v[3])
        self.assertEqual(acik, [])
        self.assertAlmostEqual(kapanan[0][0][2], saatlik.net(1.5,.0015))
        self.assertAlmostEqual(kapanan[1][0][2], saatlik.net(.8,.0015))

    def test_son_tasfiye_ve_geri_donus(self):
        f = np.ones((6,2))
        m = np.array([[True,False],[False,False],[True,True],[True,True],[True,True],[True,True]])
        out = gunluk.giris_filtresi(m,m,3)
        np.testing.assert_array_equal(out[:,0], [True,False,False,False,False,True])
        v, kap, acik = gunluk.portfoy(f, np.ones_like(m), .01, 0)
        self.assertEqual(acik, [0,1])
        self.assertAlmostEqual(v[-1], .99 / 1.01)
        self.assertEqual(kap,[[],[]])


class IleriKontroller(unittest.TestCase):
    def ornek(self, gec=120):
        bas = 86400*20000
        son = bas + 86400*gec
        def veri(cikis):
            def islem(i):
                an = bas+i*86400
                return dict(s='X', an=an, son=an+7200, giris=100, cikis=cikis,
                            net=round(radar.net(100, cikis), 5))
            return dict(bas=bas, son=son, acik={}, sonuclar=[islem(i) for i in range(gec)])
        return dict(H0=veri(101), H1=veri(103)), son

    def test_ileri_olgunluk_ve_ortak_hafta(self):
        d, son = self.ornek()
        a = ileri_rapor.rapor(d, son)
        self.assertEqual(a["kollar"]["H1"]["n"], 117)  # Son 3 günün erken stopları da dışarıda.
        self.assertEqual(a["engel"], [])
        self.assertFalse(a["kisa_al"])
        self.assertFalse(a["otomatik_terfi"])
        self.assertAlmostEqual(a["alt_sinir"]["H1_eksi_H0"], radar.net(100, 103)-radar.net(100, 101), 4)
        d["H1"]["sonuclar"] = list(d["H0"]["sonuclar"])
        b = ileri_rapor.rapor(d, son)
        self.assertEqual(b["alt_sinir"]["H1_eksi_H0"], 0)
        self.assertTrue(b["engel"])

    def test_ileri_eksik_yol_yinelenen_ve_az_veri(self):
        d, son = self.ornek()
        self.assertTrue(ileri_rapor.rapor(d, son-40*86400)["engel"])
        x = d["H0"]["sonuclar"].pop(0)
        d["H0"].update(eksik=1, eksikler=[x])
        a = ileri_rapor.rapor(d, son)
        self.assertTrue(a["engel"])
        self.assertLess(a["kollar"]["H0"]["eksik_tam_kayip_ort"], 0.)
        d["H1"]["sonuclar"].append(d["H1"]["sonuclar"][0])
        with self.assertRaises(ValueError):
            ileri_rapor.rapor(d, son)


if __name__ == '__main__':
    unittest.main()
