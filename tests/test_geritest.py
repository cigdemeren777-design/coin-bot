"""Geri test motorunun testleri (internetsiz, üretilmiş veriyle)."""
import json
import pathlib
import random
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import geritest  # noqa: E402
from botlar import karne, kesin  # noqa: E402
from botlar.ortak import Mum, VeriYok  # noqa: E402

SAAT, GUN = geritest.SAAT, geritest.GUN


def sahte_veri(coin=12, saat=1200, tohum=1, momentum=0.0):
    """Rastgele yürüyüş. momentum > 0 ise fiyat son 24 saatin yönünde sürüklenir: geri testin bulması gereken
    gizli bir sinyal (trend botları işe yaramalı, 'aşırı alım → düşüş' diyen botlar ters çıkmalı)."""
    rnd = random.Random(tohum)
    son = (int(time.time() * 1000) // GUN) * GUN - GUN
    bas = son - saat * SAAT
    gun_bas = bas - 450 * GUN
    piyasa = [rnd.gauss(0, 0.006) for _ in range(saat)]
    veriler = {}
    for c in range(coin):
        s = "BTCUSDT" if c == 0 else f"C{c}USDT"
        f = 100.0 * (1 + c)
        gunluk = []
        for i in range(450):
            o = f
            f *= 1 + rnd.gauss(0, 0.03)
            gunluk.append(Mum([gun_bas + i * GUN, o, max(o, f) * 1.01, min(o, f) * 0.99, f, 1000, 0, 1000 * f, 100, 500]))
        saatlik, gecmis = [], []
        for i in range(saat):
            o = f
            r = piyasa[i] + rnd.gauss(0, 0.008) + (momentum * sum(gecmis[-24:]) / 24 if gecmis else 0)
            gecmis.append(r)
            f = max(f * (1 + r), 1e-6)
            v = rnd.uniform(50, 150) * (1 + 30 * abs(r))
            saatlik.append(Mum([bas + i * SAAT, o, max(o, f) * (1 + abs(rnd.gauss(0, .003))),
                                min(o, f) * (1 - abs(rnd.gauss(0, .003))), f, v, 0, v * f * 1000, int(v * 20),
                                v * (0.5 + 10 * r)]))
        for g in range(saat // 24):
            p = saatlik[g * 24:(g + 1) * 24]
            gunluk.append(Mum([p[0].t, p[0].o, max(x.h for x in p), min(x.l for x in p), p[-1].c,
                               sum(x.v for x in p), 0, sum(x.qv for x in p), sum(x.n for x in p), sum(x.tb for x in p)]))
        veriler[s] = {"1h": saatlik, "1d": gunluk}
    korku = [((gun_bas + i * GUN) // 1000, rnd.randint(5, 95)) for i in range(450 + saat // 24 + 2)]
    return veriler, korku


class GeriTestTestleri(unittest.TestCase):
    _momentum = None

    @classmethod
    def momentum_noktalari(cls):
        if cls._momentum is None:
            veriler, korku = sahte_veri(12, 1300, tohum=1, momentum=0.6)
            cls._momentum = (veriler, korku) + geritest.noktalari_hesapla(veriler, korku, is_parcacigi=2)
        return cls._momentum

    def test_bot_gelecegi_goremez(self):
        veriler, korku = sahte_veri(3, 800)
        g = geritest.GeriGenel(veriler, korku)
        m = veriler["C1USDT"]["1h"]
        T = m[600].t + SAAT  # 600. mumun kapandığı an
        g.an(T)
        v = g.veri("C1USDT")
        self.assertEqual(v.mumlar("1h")[-1].t, m[600].t)          # son görülen mum: tam T'de kapanan
        self.assertEqual(len(v.mumlar("1h")), 500)
        self.assertTrue(all(x.t + GUN <= T for x in v.mumlar("1d")))  # açık günlük mum görünmez
        self.assertEqual(float(v.ticker()["lastPrice"]), m[600].c)
        self.assertAlmostEqual(float(v.ticker()["priceChangePercent"]), (m[600].c / m[577].o - 1) * 100)
        self.assertEqual(v.zaman(), T / 1000)
        self.assertEqual(g.korku()[0][1], max(t for t, _ in korku if t <= T / 1000 - 3600))
        for f in (lambda: v.mumlar("15m"), v.defter, v.islemler, g.kuresel):
            self.assertRaises(VeriYok, f)
        self.assertEqual(g.goreli()["C1USDT"][1], (m[600].c / m[576].c - 1) * 100)
        g.an(T + SAAT)  # bir saat sonra bir mum daha görünür
        self.assertEqual(g.veri("C1USDT").mumlar("1h")[-1].t, m[601].t)

    def test_kesin_sonucu(self):
        def mum(h, lo, c=100):
            return Mum([0, c, h, lo, c, 1, 0, 1, 1, 0.5])
        def sonuc(m):
            s, g = geritest._kesin_sonuc(m, 0, 100.0, 10.0)
            return s, round(g, 6)
        self.assertEqual(sonuc([mum(100, 100)] + [mum(101, 99)] * 5 + [mum(111, 99)] + [mum(100, 90)]), ("HEDEF", 10.0))
        self.assertEqual(sonuc([mum(100, 100)] + [mum(101, 94, 96)] + [mum(111, 99)]), ("STOP", -5.0))
        m = [mum(100, 100)] + [mum(101, 99, 102)] * 80
        self.assertEqual(sonuc(m), ("SURE", 2.0))
        self.assertEqual(geritest._kesin_sonuc(m[:30], 0, 100.0, 10.0), (None, None))  # henüz sonuçlanmadı

    def test_gizli_sinyali_bulur(self):
        veriler, korku, noktalar, nolar = self.momentum_noktalari()
        with tempfile.TemporaryDirectory() as d:
            yol = pathlib.Path(d) / "geritest.json"
            geritest.calistir(veriler, korku, cikti=yol, hazir=([dict(x) for x in noktalar], nolar))
            r = json.loads(yol.read_text(encoding="utf-8"))
        b = r["botlar"]
        self.assertGreater(r["donem"]["nokta"], 1500)
        self.assertFalse(b["52"]["test"])  # emir defteri geçmişi yok
        self.assertIn(51, r["test_edilemeyen"])
        # Momentum piyasasında trend botları işe yarar, ortalamaya dönüş botları ters çıkar
        self.assertEqual(b["5"]["hukum"], "ise_yariyor")
        self.assertEqual(b["74"]["hukum"], "ise_yariyor")
        self.assertEqual(b["22"]["hukum"], "ters")
        self.assertGreater(r["kural"]["agirlik"]["5"]["U"], 0)
        self.assertLess(r["kural"]["agirlik"]["22"]["U"], 0)  # "aşırı satım → yükseliş" dediğinde fiyat düşmüş
        for ad in ("al", "kesin"):
            self.assertIn(r["kural"][ad]["secilen"], ("esit", "agirlikli"))
            self.assertIn(r["karsilastirma"][ad]["secilen"], ("esit", "agirlikli"))
            self.assertIsInstance(r["kural"][ad]["esik"], float)
        al = r["karsilastirma"]["al"]
        self.assertGreater(al["esit"]["isabet"], al["esit"]["taban"])  # gizli sinyal gerçekten kazandırıyor
        # Yön söylemeyen dikkat botları kendi işlerine göre (sonrasında fiyat çok oynadı mı) ölçülür
        yonsuz = [no for no in ("33", "34", "35", "40", "47", "48") if "!" in b[no].get("kodlar", {})]
        self.assertTrue(yonsuz)
        for no in yonsuz:
            self.assertGreater(b[no]["kodlar"]["!"]["oran"], 0)
            self.assertIn(b[no]["hukum"], ("ise_yariyor", "ters", "etkisiz", "az_veri"))
        k = r["karsilastirma"]["kesin"]
        self.assertIn((k["agirlikli"]["hedef_atr"], k["agirlikli"]["stop_atr"]), geritest.CIKISLAR)
        self.assertIn("hedef_atr", r["kural"]["kesin"])

    def test_sinyalsiz_piyasada_az_yanilir(self):
        """Saf rastgele piyasada bot 'işe yarıyor' sanılmamalı (yanlış pozitifler sınırlı)."""
        veriler, korku = sahte_veri(12, 1300, tohum=5, momentum=0.0)
        noktalar, nolar = geritest.noktalari_hesapla(veriler, korku, is_parcacigi=2)
        _, ist, agirlik = geritest.agirlik_hesapla(noktalar, nolar)
        test_edilen = sum(1 for d in ist.values() for s in d.values() if s["n"] >= geritest.EN_AZ_N)
        self.assertLessEqual(sum(len(x) for x in agirlik.values()), max(3, test_edilen // 10))

    def test_kurallar_ayni_sinyal_sikligi(self):
        """Ağırlıklı kuralın eşiği, eşit kuralla aynı sayıda AL üretecek şekilde seçilir (adil karşılaştırma)."""
        _, _, noktalar, nolar = self.momentum_noktalari()
        _, _, agirlik = geritest.agirlik_hesapla(noktalar, nolar)
        kural = geritest.kurallari_ogren(noktalar, nolar, agirlik)
        esit = sum(1 for x in noktalar if karne.esit_al(x["y"], x["a"]))
        agir = sum(1 for x in noktalar if x["sk"] >= kural["al"]["esik"])
        self.assertLess(abs(esit - agir), 0.1 * esit + 5)
        # Canlı karar fonksiyonu geri testteki skorla aynı sonucu verir
        from botlar.ortak import Sonuc
        x = max(noktalar, key=lambda x: x["sk"])
        sonuclar = {}
        for no, c in zip(nolar, x["k"]):
            if c in "UuDd":
                yon = "yukari" if c in "Uu" else "asagi"
                sonuclar[no] = Sonuc(True, "", yon) if c.isupper() else Sonuc(False, "", egilim=yon)
        self.assertAlmostEqual(karne.skor(sonuclar, agirlik), x["sk"], places=6)
        self.assertEqual(karne.esit_puan({n: s for n, s in sonuclar.items() if n not in (61, 62, 63, 64)}),
                         (x["y"], x["a"]))
        self.assertEqual(kesin.kosullar(x["kd"], ("BEKLE", 0, 0, None), 1e9, 0.05), ["karar AL değil",
                         *kesin.kosullar(x["kd"], ("AL", 0, 0, None), 1e9, 0.05)])


if __name__ == "__main__":
    unittest.main()
