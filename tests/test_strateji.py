import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import strateji  # noqa: E402
from botlar.ortak import Mum  # noqa: E402

GUN = 86_400_000


def seri(fiyatlar):
    return {"1d": [Mum([i * GUN, f, f, f, f, 1, i * GUN + 1, 1, 1, 0.5]) for i, f in enumerate(fiyatlar)]}


class StratejiTestleri(unittest.TestCase):
    def test_trend_ve_kiyas(self):
        yukari = [100 * 1.01 ** i for i in range(200)]
        asagi = [100 * 0.99 ** i for i in range(200)]
        r = strateji.sina({"BTCUSDT": seri(yukari), "XUSDT": seri(asagi), **{f"C{i}USDT": seri(yukari) for i in range(5)}})
        # sürekli yükselen BTC: trend stratejisi hep içeride, al-tuttan yalnızca komisyon kadar az
        self.assertAlmostEqual(r["btc_trend"]["toplam"], r["btc_tut"]["toplam"], delta=1.0)
        self.assertGreater(r["btc_tut"]["toplam"], 0)
        # sürekli düşen coin trend sepetine girmez → sepet, eşit al-tuttan iyi
        self.assertGreater(r["trend_sepeti"]["toplam"], r["esit_tut"]["toplam"])
        self.assertEqual(r["btc_tut"]["en_buyuk_dusus"], 0.0)

    def test_gelecegi_gormez(self):
        """t gününün kararı t+1 getirisine uygulanır: tek günlük sıçramayı önceden yakalayamaz."""
        f = [100.0] * 120
        f[100:] = [200.0] * 20  # 100. günde ani sıçrama, öncesinde trend yok
        r = strateji.sina({"BTCUSDT": seri(f)})
        self.assertLess(r["btc_trend"]["toplam"], 1.0)  # sıçrama gününde içeride değildi


    def test_saglamlik_ve_canli_durum(self):
        f = [100 * 1.005 ** i for i in range(400)] + [100 * 1.005 ** 400 * 0.99 ** i for i in range(1, 120)]
        m = seri(f)["1d"]
        g = strateji.btc_saglamlik(m)
        for n in ("sma50", "sma100", "sma200"):  # düşüşte nakde geçen her ortalama al-tuttan az kaybeder
            self.assertGreater(g[n]["toplam"], g["btc_tut"]["toplam"])
        d = strateji.btc_trend_durumu(m)
        self.assertFalse(d["ici"])  # son 120 gün düşüş: 50 günlük ortalamanın altında
        self.assertTrue(strateji.btc_trend_durumu(m[:400])["ici"])
        self.assertIsNone(strateji.btc_trend_durumu(m[:10]))

    def test_gelistirme_denemeleri(self):
        import math
        # dalgalı, uzun seri: yükseliş + düşüş dönemleri ve değişken oynaklık
        f = [100 * math.exp(0.002 * i + 0.3 * math.sin(i / 40) + 0.02 * math.sin(i * 1.7)) for i in range(900)]
        btc, eth = seri(f)["1d"], seri([x * 0.05 * (1 + 0.1 * math.sin(i / 25)) for i, x in enumerate(f)])["1d"]
        g = strateji.gelistirme_denemeleri(btc, eth)
        for ad in ("temel", "vol40", "vol60", "vol80", "kade100", "kade200", "btc_eth", "eth_trend", "btc_tut"):
            self.assertIn(ad, g)
            self.assertEqual(len(g[ad]["yarilar"]), 2)
        self.assertEqual(set(g["karar"]), {"vol", "kade", "eth"})
        self.assertTrue(all(isinstance(v, bool) for v in g["karar"].values()))
        self.assertTrue(g["donem"]["bas"] < g["donem"]["yari"] < g["donem"]["bit"])
        self.assertLessEqual(g["vol40"]["en_buyuk_dusus"] * -1, g["temel"]["en_buyuk_dusus"] * -1 + 1e-9)
        # ETH yoksa eth fikri hiç denenmez; kısa veride None
        self.assertNotIn("eth", strateji.gelistirme_denemeleri(btc)["karar"])
        self.assertIsNone(strateji.gelistirme_denemeleri(btc[:300]))

    def test_pozisyon_onerisi(self):
        """Sakin piyasada tam pozisyon; oynaklık hedefin iki katıyken yarım. Kararı değiştirmez."""
        sakin = [100 * 1.001 ** i for i in range(60)]
        self.assertEqual(strateji.pozisyon_onerisi(seri(sakin)["1d"])[0], 1.0)
        # günlük ±%4,2 zikzak: yıllık oynaklık ≈ 0,042 * √365 ≈ 0,8 → öneri ≈ 0,4 / 0,8 = 0,5
        oynak = [100 * (1.042 if i % 2 else 1.0) for i in range(60)]
        pay, v = strateji.pozisyon_onerisi(seri(oynak)["1d"])
        self.assertAlmostEqual(v, 0.8, delta=0.05)
        self.assertAlmostEqual(pay, 0.5, delta=0.04)
        self.assertIsNone(strateji.pozisyon_onerisi(seri(sakin[:20])["1d"]))
        d = strateji.btc_trend_durumu(seri(oynak)["1d"])
        self.assertEqual(d["pozisyon"], pay)
        self.assertIn(f"%{round(pay * 100)} kadarı", strateji.pozisyon_metni(d))
        self.assertEqual(strateji.pozisyon_metni({"pozisyon": None}), "")

    def test_canli_karne(self):
        k = strateji.KOMISYON / 100
        f = [100 * 1.01 ** i for i in range(100)]  # sürekli yükseliş: trendde
        ilk = strateji.canli_karne(None, seri(f)["1d"], 40.0)
        self.assertTrue(ilk["ici"])
        self.assertEqual(ilk["islem"], 1)
        self.assertAlmostEqual(ilk["deger"], 1 - k)
        self.assertEqual(ilk["kur_bas"], 40.0)
        self.assertEqual(ilk["bas"], 99 * GUN)
        # aynı veriyle tekrar çağrı: hiçbir şey değişmez (gün iki kez sayılmaz)
        self.assertEqual(strateji.canli_karne(ilk, seri(f)["1d"]), {**ilk, "gecmis": ilk["gecmis"]})
        # +%2 gün (içeride: kazanç), sonra %50 çöküş (o gün de içeride: kayıp, kapanışta BEKLE'ye geçer),
        # sonra düz günler (dışarıda: değer değişmez, BTC tutan değişmez)
        f2 = f + [f[-1] * 1.02, f[-1] * 1.02 * 0.5] + [f[-1] * 0.51] * 5
        k2 = strateji.canli_karne(ilk, seri(f2)["1d"])
        self.assertFalse(k2["ici"])
        self.assertEqual(k2["islem"], 2)
        self.assertAlmostEqual(k2["deger"], (1 - k) * 1.02 * 0.5 * (1 - k))
        self.assertAlmostEqual(k2["tut"], (1 - k) * 1.02 * 0.5)
        self.assertEqual(len(k2["gecmis"]), 1 + 7)
        self.assertEqual(k2["son"], 106 * GUN)
        self.assertEqual(ilk["islem"], 1)  # önceki kayıt yerinde değiştirilmedi
        self.assertEqual(len(ilk["gecmis"]), 1)
        # trendin dışındayken başlayan kayıt: komisyon yalnızca BTC tutana düşer
        d = strateji.canli_karne(None, seri([100 * 0.99 ** i for i in range(100)])["1d"])
        self.assertFalse(d["ici"])
        self.assertEqual((d["deger"], d["islem"]), (1.0, 0))
        self.assertIsNone(strateji.canli_karne(None, seri(f[:10])["1d"]))

    def test_trend_portfoy(self):
        yuk, dus = [100 * 1.01 ** i for i in range(100)], [100 * 0.99 ** i for i in range(100)]
        p = strateji.trend_portfoy({"BTCUSDT": seri(yuk)["1d"], "ETHUSDT": seri(dus)["1d"]})
        self.assertTrue(p["coinler"]["BTCUSDT"]["ici"])
        self.assertFalse(p["coinler"]["ETHUSDT"]["ici"])
        self.assertEqual(p["agirlik"], {"BTCUSDT": 0.5, "ETHUSDT": 0.0})
        p = strateji.trend_portfoy({"BTCUSDT": seri(yuk)["1d"]})  # ETH verisi yoksa ETH payı beklemede
        self.assertIsNone(p["coinler"]["ETHUSDT"])
        self.assertEqual(p["agirlik"]["ETHUSDT"], 0.0)

    def test_portfoy_karne(self):
        k = strateji.KOMISYON / 100
        yuk, dus = [100 * 1.01 ** i for i in range(100)], [100 * 0.99 ** i for i in range(100)]
        ilk = strateji.portfoy_karne(None, {"BTCUSDT": seri(yuk)["1d"], "ETHUSDT": seri(dus)["1d"]}, 40.0)
        self.assertEqual(ilk["ici"], {"BTCUSDT": True, "ETHUSDT": False})
        self.assertAlmostEqual(ilk["pay"]["BTCUSDT"], 0.5 / (1 - 0.5 * k))  # komisyon nakitten ödendi
        self.assertEqual(ilk["pay"]["ETHUSDT"], 0.0)
        self.assertAlmostEqual(ilk["deger"], 1 - 0.5 * k)
        self.assertEqual((ilk["islem"], ilk["kur_bas"], ilk["bas"]), (1, 40.0, 99 * GUN))
        same = strateji.portfoy_karne(ilk, {"BTCUSDT": seri(yuk)["1d"], "ETHUSDT": seri(dus)["1d"]})
        self.assertEqual(same["deger"], ilk["deger"])  # aynı gün iki kez sayılmaz
        # 1. gün: BTC +%10 (yarısı içeride → portföy +%5 civarı), ETH düz; 2. gün ETH sert yükselip trende girer
        btc2 = yuk + [yuk[-1] * 1.1, yuk[-1] * 1.1]
        eth2 = dus + [dus[-1], dus[-1] * 1.5]
        k2 = strateji.portfoy_karne(ilk, {"BTCUSDT": seri(btc2)["1d"], "ETHUSDT": seri(eth2)["1d"]})
        self.assertAlmostEqual(k2["gecmis"][1][1], ilk["deger"] * (1 + ilk["pay"]["BTCUSDT"] * 0.1), places=5)
        self.assertTrue(k2["ici"]["ETHUSDT"])
        self.assertEqual(k2["islem"], 2)
        # ETH'ye girerken nakit (≈ %47,6) yarıdan az: eldeki nakitle sınırlı, hiç borç yok
        self.assertAlmostEqual(sum(k2["pay"].values()), 1.0, places=6)
        self.assertGreater(k2["pay"]["ETHUSDT"], 0.4)
        self.assertAlmostEqual(k2["tut"], (1 - k) * 1.1)  # 2. gün BTC düz
        self.assertAlmostEqual(k2["btc"], (1 - k) * 1.1)
        self.assertEqual(len(k2["gecmis"]), 3)
        # ikisi de trendin dışında başlarsa komisyon yok, değer 1
        d = strateji.portfoy_karne(None, {"BTCUSDT": seri(dus)["1d"], "ETHUSDT": seri(dus)["1d"]})
        self.assertEqual((d["deger"], d["islem"], d["btc"]), (1.0, 0, 1.0))
        self.assertIsNone(strateji.portfoy_karne(None, {"BTCUSDT": seri(yuk[:10])["1d"], "ETHUSDT": seri(dus)["1d"]}))
        # ikisi de trendde başlarsa alış + komisyon eldeki nakdi aşmaz (borç yok)
        iki = strateji.portfoy_karne(None, {"BTCUSDT": seri(yuk)["1d"], "ETHUSDT": seri(yuk)["1d"]})
        self.assertLessEqual(sum(iki["pay"].values()), 1.0 + 1e-12)


    def test_uydu_secimi(self):
        t0 = 1_000 * GUN
        tick = [{"symbol": "BTCUSDT", "quoteVolume": "9e9", "lastPrice": "1", "closeTime": t0},
                {"symbol": "USDCUSDT", "quoteVolume": "8e9", "lastPrice": "1", "closeTime": t0},
                {"symbol": "SOLUSDT", "quoteVolume": "5e8", "lastPrice": "1", "closeTime": t0},
                {"symbol": "ESKIUSDT", "quoteVolume": "9e8", "lastPrice": "1", "closeTime": t0 - 5 * GUN},
                {"symbol": "XRPUSDT", "quoteVolume": "6e8", "lastPrice": "1", "closeTime": t0},
                {"symbol": "SOLBTC", "quoteVolume": "9e9", "lastPrice": "1", "closeTime": t0}]
        self.assertEqual(strateji.uydu_adaylari(tick, t0), ["XRPUSDT", "SOLUSDT"])

        def m(n, hacim):
            return [Mum([i * GUN, 1, 1, 1, 1, 1, i * GUN + 1, hacim, 1, 0.5]) for i in range(n)]
        g = {"SOLUSDT": m(400, 5.0), "XRPUSDT": m(400, 7.0), "YENIUSDT": m(100, 99.0), "ETHUSDT": m(400, 50.0)}
        self.assertEqual(strateji.uydu_sec(g, adet=6), ["XRPUSDT", "SOLUSDT"])  # yeni coin ve ETH hariç
        self.assertEqual(strateji.uydu_sec(g, adet=1), ["XRPUSDT"])

    def test_sepet_karne(self):
        k = strateji.KOMISYON / 100
        yuk, dus = [100 * 1.01 ** i for i in range(100)], [100 * 0.99 ** i for i in range(100)]
        g = {"AUSDT": seri(yuk)["1d"], "BUSDT": seri(dus)["1d"]}
        ilk = strateji.sepet_karne(None, g, ["AUSDT", "BUSDT"], 1 / 6)
        self.assertEqual(set(ilk["pay"]), {"AUSDT"})  # yalnız trenddeki alınır
        self.assertAlmostEqual(ilk["deger"], 1 - k / 6)
        self.assertEqual(ilk["islem"], 1)
        # A +%10; sonra A listeden çıkarılır: satılır
        g2 = {"AUSDT": seri(yuk + [yuk[-1] * 1.1])["1d"], "BUSDT": seri(dus + [dus[-1]])["1d"]}
        k2 = strateji.sepet_karne(ilk, g2, ["BUSDT"], 1 / 6)
        self.assertEqual(k2["pay"], {})
        self.assertEqual(k2["islem"], 2)
        self.assertAlmostEqual(k2["deger"], ilk["deger"] * (1 + ilk["pay"]["AUSDT"] * 0.1) * (1 - k * 1.1 / 6 / (1 + 0.1 / 6)),
                               places=4)
        self.assertEqual(len(k2["gecmis"]), 2)
        self.assertEqual(strateji.sepet_karne(k2, g2, ["BUSDT"], 1 / 6)["deger"], k2["deger"])  # gün iki kez sayılmaz

if __name__ == "__main__":
    unittest.main()


class SakinTesti(unittest.TestCase):
    def test_oynaklik_esik_ve_sure(self):
        import math
        f = [100 * (1.02 if i % 2 else 1.0) for i in range(40)]
        mm = seri(f)["1d"]
        o = strateji.gunluk_oynaklik(mm, 40 * GUN)
        r = [math.log(b / a) for a, b in zip(f[9:40], f[10:40])]
        ort = sum(r) / len(r)
        self.assertAlmostEqual(o, math.sqrt(sum((x - ort) ** 2 for x in r) / (len(r) - 1)))
        self.assertEqual(strateji.gunluk_oynaklik(mm, 39 * GUN + 5), strateji.gunluk_oynaklik(mm[:-1], 39 * GUN + 5))
        self.assertIsNone(strateji.gunluk_oynaklik(mm[:10], 40 * GUN))
        self.assertEqual(strateji.sakin_esigi([0.01] * 50), strateji.SAKIN_BAS_ESIK)
        self.assertAlmostEqual(strateji.sakin_esigi([i / 100 for i in range(101)]), 0.33)
        k = [{"s": "X", "t": 0, "f": 1.0, "sakin": True}]
        strateji.sakin_izle(k, {}, 72 * 3600)
        self.assertEqual(k[0]["sonuc"], "sure")
        # vade dolduktan sonra görülen fiyat hedef sayılmaz
        k = [{"s": "X", "t": 0, "f": 1.0, "sakin": True}]
        strateji.sakin_izle(k, {"X": 1.05}, 10 * 3600)
        strateji.sakin_izle(k, {"X": 1.30}, 80 * 3600)
        self.assertEqual((k[0]["sonuc"], k[0]["getiri"]), ("sure", 5.0))
