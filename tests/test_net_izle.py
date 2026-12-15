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
