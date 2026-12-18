import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import tg_ayar  # noqa: E402


class TgAyarTestleri(unittest.TestCase):
    def test_varsayilan_gurultulu_turler_kapali(self):
        a = tg_ayar.varsayilan()
        self.assertTrue(a["guclu"] and a["islem"] and not a["pompa"])
        self.assertFalse(a["uyari"] or a["karar"] or a["denetci"])

    def test_pompa_gecisi(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"TELEGRAM_TOKEN": ""}):
            yol = pathlib.Path(d) / "t.json"
            yol.write_text(json.dumps({"ayar":{"pompa":True,"islem":False}}))
            a = tg_ayar.guncelle(yol)
            self.assertFalse(a["pompa"] or a["islem"])
            v = json.loads(yol.read_text())
            tg_ayar.komut_isle("/start ac_pompa", v["ayar"])
            yol.write_text(json.dumps(v))
            self.assertTrue(tg_ayar.guncelle(yol)["pompa"])

    def test_komutlar(self):
        a = tg_ayar.varsayilan()
        self.assertIn("Kapatıldı", tg_ayar.komut_isle("/kapat pompa", a))
        self.assertFalse(a["pompa"])
        tg_ayar.komut_isle("/start ac_pompa", a)  # panel düğmesi: t.me/bot?start=ac_pompa
        self.assertTrue(a["pompa"])
        tg_ayar.komut_isle("/kapat@CoinBot güçlü", a)
        self.assertFalse(a["guclu"])
        tg_ayar.komut_isle("/kapat hepsi", a)
        self.assertFalse(any(a.values()))
        self.assertIn("Bilinmeyen", tg_ayar.komut_isle("/ac yok", a))
        self.assertIsNone(tg_ayar.komut_isle("merhaba", a))
        self.assertIn("✅", tg_ayar.komut_isle("/ac hepsi", a))
        self.assertTrue(all(a.values()))

    def test_guncelle_yalnizca_kendi_sohbeti(self):
        giden = []

        def api(token, yol, p):
            if yol == "getMe":
                return {"result": {"username": "CoinBot"}}
            if yol == "getUpdates":
                return {"result": [{"update_id": 5, "message": {"chat": {"id": 999}, "text": "/kapat islem"}},
                                   {"update_id": 6, "message": {"chat": {"id": 42}, "text": "/kapat uyari"}},
                                   {"update_id": 7, "message": {"chat": {"id": 42}, "text": "/kapat pompa"}}]}
            giden.append(p)
            return {}
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.dict(os.environ, {"TELEGRAM_TOKEN": "1:x", "TELEGRAM_CHAT_ID": "42"}):
            yol = pathlib.Path(d) / "t.json"
            a = tg_ayar.guncelle(yol, api)
            self.assertTrue(a["islem"])  # başka sohbetten gelen komut yok sayılır
            self.assertFalse(a["pompa"])
            self.assertEqual(len(giden), 2)
            with open(yol) as f:
                v = json.load(f)
            self.assertEqual(v["offset"], 8)
            self.assertEqual(v["bot"], "CoinBot")
            self.assertFalse(tg_ayar.birlestir(v)["pompa"])


if __name__ == "__main__":
    unittest.main()
