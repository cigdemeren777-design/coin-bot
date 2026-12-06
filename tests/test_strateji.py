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


if __name__ == "__main__":
    unittest.main()
