import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pompa  # noqa: E402

SAAT = 3_600_000
SIMDI = 1_800_000_000_000


def mumlar(son_fiyat=1.0, son_hacim=100_000, n=171, pompa_saat=0, kat=10, yukselis=1.2):
    """Düz seyreden coin; son `pompa_saat` saatte fiyat `yukselis` katına, hacim `kat` katına çıkar."""
    out, f = [], son_fiyat
    for i in range(n):
        t = SIMDI - (n - i) * SAAT
        if i >= n - pompa_saat:
            a = f
            f = f * yukselis ** (1 / pompa_saat)
            out.append((t, a, f, f, son_hacim * kat, a))
        else:
            out.append((t, f, f, f * 1.001, son_hacim, f * 0.999))
    return out


def ticker(s, d=20.0, h=5e6, f=1.2, t=SIMDI):
    return {"symbol": s, "priceChangePercent": str(d), "quoteVolume": str(h), "lastPrice": str(f),
            "closeTime": t - 1000}


class PompaTestleri(unittest.TestCase):
    def test_kural(self):
        r = pompa.hacimli_yukselis([(m[1], m[2], m[4]) for m in mumlar(pompa_saat=2)])
        self.assertEqual(r["saat"], 2)
        self.assertAlmostEqual(r["yukselis"], 20.0, places=1)
        self.assertGreaterEqual(r["kat"], 9.9)
        # hacimsiz yükseliş ya da hacimli ama yükselmeyen hareket yakalanmaz
        self.assertIsNone(pompa.hacimli_yukselis([(m[1], m[2], m[4]) for m in mumlar(pompa_saat=2, kat=1.5)]))
        self.assertIsNone(pompa.hacimli_yukselis([(m[1], m[2], m[4]) for m in mumlar(pompa_saat=2, yukselis=1.02)]))
        # pencere hacmi çok küçükse (likit olmayan coin) yakalanmaz
        self.assertIsNone(pompa.hacimli_yukselis([(m[1], m[2], m[4]) for m in mumlar(son_hacim=1000, pompa_saat=1)]))

    def test_on_eleme(self):
        t = [ticker("SHELLUSDT", 49.9), ticker("BTCUSDT", 1.0), ticker("USDCUSDT", 30), ticker("AUSDT", 30, h=1e5),
             ticker("XUPUSDT", 40), ticker("SHELLTRY", 50)]
        self.assertEqual(pompa.on_eleme(t, SIMDI), ["SHELLUSDT"])

    def test_tarama_soguma_ve_takip(self):
        gonderilen = []
        tum = [ticker("SHELLUSDT", 49.9, f=1.2), ticker("USDTTRY", 0, f=42.0), ticker("BTCUSDT", 1.0)]
        with tempfile.TemporaryDirectory() as d:
            yol = pathlib.Path(d) / "pompa.json"
            getir = lambda s: mumlar(pompa_saat=2)
            yeni = pompa.tarama(yol, SIMDI, tum, getir, gonderilen.append)
            self.assertEqual([x["s"] for x in yeni], ["SHELLUSDT"])
            self.assertIn("HACİMLİ YÜKSELİŞ", gonderilen[0][0])
            self.assertIn("SHELL", gonderilen[0][1])
            self.assertIn("AL sinyali değil", "\n".join(gonderilen[0]))
            # 1 saat sonra tekrar yakalansa da 6 saat dolmadan yeniden bildirilmez; 1 saatlik sonuç kaydedilir
            tum[0] = ticker("SHELLUSDT", 40, f=1.08, t=SIMDI + SAAT)
            yeni = pompa.tarama(yol, SIMDI + SAAT, tum, getir, gonderilen.append)
            self.assertEqual(yeni, [])
            self.assertEqual(len(gonderilen), 1)
            with open(yol) as f:
                v = json.load(f)
            k = v["kayitlar"][0]
            self.assertAlmostEqual(k["f1"], -10.0)
            self.assertEqual(k["dip"], 1.08)
            self.assertEqual(v["karne"]["f1"]["yukselen"], 0.0)
            self.assertEqual(len(v["simdi"]), 1)  # şu an hâlâ yükselişte görünür
            tum[0] = ticker("SHELLUSDT", 40, f=1.08, t=SIMDI + 7 * SAAT)
            yeni = pompa.tarama(yol, SIMDI + 7 * SAAT, tum, getir, gonderilen.append)
            self.assertEqual(len(yeni), 1)

    def test_olay_calismasi(self):
        m = mumlar(n=171, pompa_saat=0)
        # 171. saatte pompa, sonra 30 saat boyunca geri veriş
        t0 = m[-1][0]
        m.append((t0 + SAAT, 1.0, 1.25, 1.25, 1_500_000, 1.0))
        f = 1.25
        for i in range(30):
            a, f = f, f * 0.99
            m.append((t0 + (i + 2) * SAAT, a, f, a, 100_000, f))
        o = pompa.olay_calismasi(m)
        self.assertEqual(len(o), 1)
        self.assertLess(o[0]["f24"], 0)
        self.assertEqual(o[0]["sonuc"], "stop")
        oz = pompa.gecmis_ozeti(o)
        self.assertEqual(oz["f24"]["yukselen"], 0.0)
        self.assertEqual(oz["hedef_once"], 0.0)


if __name__ == "__main__":
    unittest.main()
