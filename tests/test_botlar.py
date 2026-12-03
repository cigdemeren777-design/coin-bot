"""70 botu internet olmadan, üretilmiş piyasa verisiyle test eder: python -m unittest discover tests"""
import json
import pathlib
import random
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import calistir  # noqa: E402
from botlar import tum_botlar  # noqa: E402
from botlar.ortak import Genel, Veri, Mum, VeriYok  # noqa: E402

ADIM = {"15m": 900_000, "1h": 3_600_000, "1d": 86_400_000}


def sahte_mumlar(aralik, adet, baslangic, rnd, oynaklik, sok=0.0):
    simdi = int(time.time() * 1000)
    adim = ADIM[aralik]
    t = (simdi // adim) * adim - adet * adim
    f, out = baslangic, []
    for i in range(adet):
        o = f
        degisim = rnd.gauss(0, oynaklik) + (sok if i == adet - 1 else 0)
        c = max(o * (1 + degisim), 1e-6)
        h = max(o, c) * (1 + abs(rnd.gauss(0, oynaklik / 2)))
        lo = min(o, c) * (1 - abs(rnd.gauss(0, oynaklik / 2)))
        v = rnd.uniform(50, 150) * (6 if i == adet - 1 and sok else 1)
        out.append(Mum([t, o, h, lo, c, v, t + adim - 1, v * c, int(v * 20), v * rnd.uniform(.3, .7)]))
        f, t = c, t + adim
    return out


class SahteVeri(Veri):
    def __init__(self, sembol, genel, rnd, sok):
        super().__init__(sembol, genel)
        fiyat = 95000 if sembol.startswith("BTC") else 3500
        self._m = {a: sahte_mumlar(a, n, fiyat, rnd, {"15m": .003, "1h": .006, "1d": .03}[a], sok)
                   for a, n in self.ARALIK_LIMIT.items()}
        son = self._m["1h"][-1].c
        self._t = {"lastPrice": str(son), "priceChangePercent": str(rnd.uniform(-10, 10))}
        self._d = ([(son * (1 - i / 5000), rnd.uniform(.1, 2) * (40 if i == 30 else 1)) for i in range(1, 500)],
                   [(son * (1 + i / 5000), rnd.uniform(.1, 2)) for i in range(1, 500)])
        now = int(time.time() * 1000)
        self._i = [(son, rnd.expovariate(1 / 0.5) * (60 if i % 97 == 0 else 1), now - (1000 - i) * 50,
                    rnd.random() < .5) for i in range(1000)]

    def mumlar(self, aralik):
        return self._m[aralik]

    def ticker(self):
        return self._t

    def defter(self):
        return self._d

    def islemler(self):
        return self._i


class SahteGenel(Genel):
    def __init__(self, tohum, sok=0.0, kuresel_yok=False):
        super().__init__()
        self.rnd, self.sok, self.kuresel_yok = random.Random(tohum), sok, kuresel_yok

    def veri(self, sembol):
        if sembol not in self._veriler:
            self._veriler[sembol] = SahteVeri(sembol, self, self.rnd, self.sok)
        return self._veriler[sembol]

    def korku(self):
        return [(self.rnd.randint(5, 95), 0), (50, 0)]

    def kuresel(self):
        if self.kuresel_yok:
            raise VeriYok("coingecko erişilemedi")
        return {"market_cap_percentage": {"btc": 57.0 + self.rnd.random()},
                "market_cap_change_percentage_24h_usd": self.rnd.uniform(-6, 6)}


class BotTestleri(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = pathlib.Path(self.tmp.name)
        calistir.CIKTI, calistir.HAFIZA = d / "uyarilar.json", d / "hafiza.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_70_benzersiz_bot(self):
        nolar = [b[0] for b in tum_botlar()]
        self.assertEqual(nolar, list(range(1, 71)))
        self.assertEqual(len({b[1] for b in tum_botlar()}), 70)

    def test_hicbir_bot_cokmez(self):
        uyari_goren = set()
        for tohum in range(25):
            sok = [0, .06, -.06][tohum % 3]
            for _ in range(3):  # hafıza kullanan botlar için art arda çalıştır
                calistir.calistir(["BTCUSDT", "ETHUSDT"], SahteGenel(tohum, sok))
                c = json.loads(calistir.CIKTI.read_text(encoding="utf-8"))
                for etiket, s in c["sonuclar"].items():
                    for no, x in s.items():
                        self.assertNotEqual(x["durum"], "HATA", f"{etiket} #{no}: {x['mesaj']}")
                        self.assertIn(x["durum"], ("UYARI", "NORMAL"), f"{etiket} #{no}: {x['mesaj']}")
                        if x["durum"] == "UYARI":
                            uyari_goren.add(int(no))
        # Botların çoğu en az bir senaryoda uyarı üretebilmeli
        self.assertGreater(len(uyari_goren), 50, f"Hiç uyarı vermeyenler: {sorted(set(range(1, 71)) - uyari_goren)}")

    def test_veri_yoksa_diger_botlar_calisir(self):
        calistir.calistir(["BTCUSDT"], SahteGenel(1, kuresel_yok=True))
        c = json.loads(calistir.CIKTI.read_text(encoding="utf-8"))
        self.assertEqual(c["sonuclar"]["PIYASA"]["63"]["durum"], "VERI_YOK")
        self.assertEqual(c["sonuclar"]["BTCUSDT"]["1"]["durum"] in ("UYARI", "NORMAL"), True)

    def test_ayni_uyari_tekrar_yeni_sayilmaz(self):
        calistir.calistir(["BTCUSDT"], SahteGenel(7, .06))
        ilk = json.loads(calistir.CIKTI.read_text(encoding="utf-8"))
        calistir.calistir(["BTCUSDT"], SahteGenel(7, .06))
        ikinci = json.loads(calistir.CIKTI.read_text(encoding="utf-8"))
        self.assertTrue(ilk["gecmis"])
        yeni = len(ikinci["gecmis"]) - len(ilk["gecmis"])
        self.assertLess(yeni, len(ilk["gecmis"]))


if __name__ == "__main__":
    unittest.main()
