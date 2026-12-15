import unittest
from unittest.mock import patch

from botlar import net_izle as n, radar
from test_radar import Piyasa, SAAT, mum, gunler

AN = 500016 * SAAT
KURAL = {"al": {"secilen": "rejimli", "esik": .5}}
KARAR = {"BTCUSDT": {"karar": "AL", "skor": 1.}, "X": {"karar": "BEKLE"}}


def piyasa():
    g = Piyasa()
    g.d["1d"] = gunler(AN)
    g.d["1h"] = [mum(AN-i*SAAT) for i in range(168, -1, -1)]
    return g


class NetTest(unittest.TestCase):
    def test_kapanis_ve_model(self):
        g = piyasa()
        def gor():
            return n.gozlem(g, AN+300, KARAR, KURAL, "egitim")
        x = gor()
        self.assertEqual(list(x["R1"]), ["BTCUSDT"])
        g.d["1h"].append(mum(AN+SAAT, 1000))
        self.assertEqual(x, gor())
        del g.d["1h"][50]
        self.assertIsNone(gor())
        self.assertIsNone(n.gozlem(piyasa(), AN, KARAR, {"al":{"secilen":"esit"}}, "x"))

    def test_filtre(self):
        for r,p,adet in ((.29,1,0),(.30,0,0),(.30,1,1)):
            with patch.object(n, "puan", side_effect=[r,p]):
                z = n.gozlem(piyasa(), AN, KARAR, KURAL, "x")
                self.assertEqual(len(z["N1"]), adet)
                self.assertEqual(len(z["R1"]), 1)

    def test_ayri_defterler(self):
        g, h = piyasa(), {}
        with patch.object(n, "puan", side_effect=[.8,.5]):
            z = n.gozlem(g, AN+300, KARAR, KURAL, "x")
        for t in (AN+300, AN+800):
            radar.deney(h,g,t,{},None,gozlem=z)
        g.d["1h"].extend(mum(AN+i*SAAT, 110.) for i in range(1,26))
        a = radar.deney(h,g,AN+25*SAAT,{},None)["yon24"]
        self.assertEqual(a["P1"]["n"], 0)
        self.assertEqual(a["P2"]["n"], 0)
        for k in ("R1","N1"):
            self.assertEqual((a[k]["n"],a[k]["karli"],a[k]["yukari"]),(1,0,1))
            self.assertAlmostEqual(a[k]["ort"], radar.net(110.,110.), places=4)
            self.assertEqual(a[k]["gozlenen_saat"],1)
        self.assertFalse(h["ileri"]["N1"]["acik"])

    def test_fiyat_tahmini(self):
        g = piyasa()
        rows = [{"s":"BTCUSDT","k":"AL"},{"s":"X","k":"BEKLE"}]
        n.fiyatlar(g, AN+100, rows)
        x = rows[0]["tahmin"]
        self.assertNotIn("tahmin", rows[1])
        self.assertAlmostEqual(radar.net(x["al"], x["hedef"]), x["net"])
        g.d["1h"].append(mum(AN+SAAT, 1200))
        n.fiyatlar(g, AN+200, rows)
        self.assertEqual(rows[0]["tahmin"], x)

    def test_onay(self):
        x = dict(an=AN, tahmin=.30, ortak_puan=.52, toparlanma=False)
        z = {"N1":{"X":x}}
        self.assertTrue(n.onay(z,"X","yukari",AN))
        self.assertFalse(n.onay(z,"X","asagi",AN))
        x["toparlanma"] = True
        self.assertTrue(n.onay(z,"X","asagi",AN))
        self.assertFalse(n.onay(z,"X","yok",AN))
        self.assertFalse(n.onay(z,"X","asagi",AN+SAAT))
        self.assertFalse(n.onay(None,"X","yukari",AN))
        x["ortak_puan"] = .519
        self.assertFalse(n.onay(z,"X","asagi",AN))


class N2Test(unittest.TestCase):
    """N2 gölge modeli: ayrı defter, N1 onayını ve kararları değiştirmez."""
    def model(self, son_saat=0):
        bos = {"taban": 0., "agaclar": []}
        return {"surum": "N2", "girdi": n.yukle()["girdi"], "son_saat": son_saat, "sha": "n2",
                "esik": {"getiri": .30, "ortak": .52}, "getiri": bos, "ortak_logit": bos}

    def test_yukle(self):
        import json, tempfile, pathlib
        with tempfile.TemporaryDirectory() as d:
            yol = pathlib.Path(d) / "n2_model.json"
            self.assertIsNone(n.n2_yukle(yol))  # dosya yok
            yol.write_text("{bozuk")
            self.assertIsNone(n.n2_yukle(yol))
            m = self.model()
            del m["sha"]
            yol.write_text(json.dumps({**m, "girdi": ["baska"]}))
            self.assertIsNone(n.n2_yukle(yol))  # girdi listesi N1 ile aynı olmalı
            yol.write_text(json.dumps(m))
            self.assertEqual(len(n.n2_yukle(yol)["sha"]), 64)

    def test_golge_kayit(self):
        # sıra: N1 getiri, N1 ortak, N2 getiri, N2 ortak
        with patch.object(n, "puan", side_effect=[.1, -5., .8, 5.]):
            z = n.gozlem(piyasa(), AN, KARAR, KURAL, "x", self.model())
        self.assertEqual(list(z["N1"]), [])
        self.assertEqual(list(z["N2"]), ["BTCUSDT"])
        self.assertEqual((z["N2"]["BTCUSDT"]["tahmin"], z["N2"]["BTCUSDT"]["model"]), (.8, "n2"))
        self.assertEqual(z["R1"]["BTCUSDT"]["tahmin"], .1)  # R1 / N1 kaydı N2 tarafından değişmez
        self.assertFalse(n.onay(z, "BTCUSDT", "yukari", AN))  # onay yalnızca N1'e bakar
        # eğitimiyle örtüşen saatte N2 kaydı yok
        with patch.object(n, "puan", side_effect=[.1, -5.]):
            z = n.gozlem(piyasa(), AN, KARAR, KURAL, "x", self.model(son_saat=AN // SAAT))
        self.assertNotIn("N2", z)

    def test_ayri_defter(self):
        g, h = piyasa(), {}
        with patch.object(n, "puan", side_effect=[.1, -5., .8, 5.]):
            z = n.gozlem(g, AN+300, KARAR, KURAL, "x", self.model())
        radar.deney(h, g, AN+300, {}, None, gozlem=z)
        g.d["1h"].extend(mum(AN+i*SAAT, 110.) for i in range(1, 26))
        a = radar.deney(h, g, AN+25*SAAT, {}, None)["yon24"]
        self.assertEqual((a["N2"]["n"], a["N1"]["n"], a["R1"]["n"]), (1, 0, 1))


class ErkenDurmaTest(unittest.TestCase):
    def defter(self, netler, gun_basi=20000):
        # her gün 2 işlem; günler ardışık, an = gün başı - 1 saat (giriş günü = gün)
        return {"sonuclar": [{"an": (gun_basi + i // 2) * radar.GUN - SAAT, "net": r} for i, r in enumerate(netler)]}

    def test_bakis_ve_karar(self):
        d = self.defter([-2.] * 49)
        self.assertEqual(radar.erken_durma(d, 1)["bakislar"], [])  # 50'den önce bakılmaz
        d = self.defter([-2. + (i % 3) * .1 for i in range(50)])
        e = radar.erken_durma(d, 1)
        self.assertEqual((e["karar"], e["bakislar"][0]["esik"]), ("birakildi", 50))
        self.assertLess(e["bakislar"][0]["ust"], 0)
        d["sonuclar"] += d["sonuclar"][:30]
        self.assertEqual(len(radar.erken_durma(d, 2)["bakislar"]), 1)  # bırakılınca yeni bakış yok

    def test_kazanan_surer(self):
        d = self.defter([1. if i % 2 else -1.5 for i in range(50)] + [3.] * 30)
        e = radar.erken_durma(d, 1)
        self.assertEqual(e["karar"], "suruyor")
        self.assertEqual([b["esik"] for b in e["bakislar"]], [50, 75])  # tek çağrıda iki eşik de geçildiyse ikisi
        self.assertEqual(radar.erken_durma(d, 2), e)  # aynı eşikte tekrar bakılmaz
