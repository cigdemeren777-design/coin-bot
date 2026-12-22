"""Tüm botları internet olmadan, üretilmiş piyasa verisiyle test eder: python -m unittest discover tests"""
import json
import pathlib
import random
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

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
        self._t = {"lastPrice": str(son), "priceChangePercent": str(rnd.uniform(-10, 10)),
                   "quoteVolume": str(rnd.uniform(1e6, 5e8))}
        self._d = ([(son * (1 - i / 5000), rnd.uniform(.1, 2) * (40 if i == 30 else 1)) for i in range(1, 500)],
                   [(son * (1 + i / 5000), rnd.uniform(.1, 2)) for i in range(1, 500)])
        now = int(time.time() * 1000)
        self._i = [(son, rnd.expovariate(1 / 0.5) * (60 if i % 97 == 0 else 1), now - (1000 - i) * 50,
                    rnd.random() < .5) for i in range(1000)]
        t1 = self._m["1h"][-1].t
        self._f = [(t1 - (11 - i) * 8 * 3_600_000, rnd.uniform(-0.03, 0.08)) for i in range(12)]
        self._oi = [(t1 - (29 - i) * 3_600_000, 1e9 * rnd.uniform(0.8, 1.2)) for i in range(30)]

    def mumlar(self, aralik):
        return self._m[aralik]

    def ticker(self):
        return self._t

    def defter(self):
        return self._d

    def islemler(self):
        return self._i

    def fonlama(self):
        return self._f

    def acik_pozisyon(self):
        return self._oi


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

    def tum_tickerlar(self):  # ağsız: uydu listesi adayları
        t = int(time.time() * 1000)
        return [{"symbol": s, "quoteVolume": str(v), "lastPrice": "1", "closeTime": t}
                for s, v in (("BTCUSDT", 9e9), ("USDCUSDT", 8e9), ("ETHUSDT", 5e9), ("SOLUSDT", 2e9), ("XRPUSDT", 1e9))]

    def duyuru_json(self, url):  # ağsız: vadeli duyuruları
        return {"data": {"catalogs": []}}

    def delist_json(self, url):
        return {"data": {"catalogs": [{"articles": []}]}}

    def goreli(self):
        # Göreli güç botu en az 10 coinle kıyas yapar; test evrenine 20 hayali coin ekle
        return {**{f"X{i}USDT": (i - 10.0, 0.0) for i in range(20)}, **super().goreli()}

    def kuresel(self):
        if self.kuresel_yok:
            raise VeriYok("coingecko erişilemedi")
        return {"market_cap_percentage": {"btc": 57.0 + self.rnd.random()},
                "market_cap_change_percentage_24h_usd": self.rnd.uniform(-6, 6)}


class BotTestleri(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = pathlib.Path(self.tmp.name)
        calistir.VERI = d / "veri"

    def ozet(self):
        return json.loads((calistir.VERI / "ozet.json").read_text(encoding="utf-8"))

    def coin(self, s):
        return json.loads((calistir.VERI / "coin" / f"{s}.json").read_text(encoding="utf-8"))

    def hepsi(self):
        """Eski testlerin beklediği biçim: {etiket: sonuçlar} ve {sembol: sohbet}."""
        o = self.ozet()
        sonuclar, sohbet = {"PIYASA": o["piyasa"]}, {}
        for c in o["coinler"]:
            d = self.coin(c["s"])
            sonuclar[c["s"]], sohbet[c["s"]] = d["sonuclar"], d["sohbet"]
        return o, sonuclar, sohbet

    def tearDown(self):
        self.tmp.cleanup()

    def test_benzersiz_botlar(self):
        nolar = [b[0] for b in tum_botlar()]
        self.assertEqual(nolar, list(range(1, 82)))
        self.assertEqual(len({b[1] for b in tum_botlar()}), 81)
        from botlar.sohbet import KATEGORI, kategori
        self.assertEqual({kategori(n) for n in nolar}, set(range(len(KATEGORI))))

    def test_hafta_ve_ay_basinda_ilk_kapanisi_bekle(self):
        import datetime
        from botlar import b_piyasa
        for gun, bot in (("2026-12-14", b_piyasa.haftalik_acilis),
                         ("2026-12-01", b_piyasa.aylik_acilis)):
            t = datetime.datetime.fromisoformat(gun+"T00:00:00+00:00").timestamp()
            with self.subTest(gun=gun), patch("time.time", return_value=t+3599):
                with self.assertRaisesRegex(VeriYok, "Açılış mumu bulunamadı"):
                    bot(SahteGenel(1).veri("BTCUSDT"), {})
            with self.subTest(gun=gun), patch("time.time", return_value=t+3600):
                self.assertIsNotNone(bot(SahteGenel(1).veri("BTCUSDT"), {}))

    @patch("time.time", new=lambda: 1796817600)  # 9 Aralık 2026 Çarşamba, 12 UTC
    def test_hicbir_bot_cokmez(self):
        uyari_goren = set()
        for tohum in range(25):
            sok = [0, .06, -.06][tohum % 3]
            for _ in range(3):  # hafıza kullanan botlar için art arda çalıştır
                calistir.calistir(["BTCUSDT", "ETHUSDT"], SahteGenel(tohum, sok),
                                  simdi="2026-12-09T12:00:00+00:00")
                _, sonuclar, _ = self.hepsi()
                for etiket, s in sonuclar.items():
                    for no, x in s.items():
                        self.assertNotEqual(x["durum"], "HATA", f"{etiket} #{no}: {x['mesaj']}")
                        if no in ("79", "80") and x["durum"] == "VERI_YOK":
                            continue  # piyasa kıyası en az 10 coin ister; sahte evrende 2 coin var
                        self.assertIn(x["durum"], ("UYARI", "NORMAL"), f"{etiket} #{no}: {x['mesaj']}")
                        if x["durum"] == "UYARI":
                            uyari_goren.add(int(no))
        # Botların çoğu en az bir senaryoda uyarı üretebilmeli
        self.assertGreater(len(uyari_goren), 52, f"Hiç uyarı vermeyenler: {sorted(set(range(1, 76)) - uyari_goren)}")

    def test_veri_yoksa_diger_botlar_calisir(self):
        calistir.calistir(["BTCUSDT"], SahteGenel(1, kuresel_yok=True))
        _, sonuclar, _ = self.hepsi()
        self.assertEqual(sonuclar["PIYASA"]["63"]["durum"], "VERI_YOK")
        self.assertIn(sonuclar["BTCUSDT"]["1"]["durum"], ("UYARI", "NORMAL"))

    def test_bos_bot_hafizasi_saklanmaz(self):
        calistir.VERI.mkdir(parents=True, exist_ok=True)
        (calistir.VERI / "hafiza.json").write_text(json.dumps({"ESKIUSDT:5": {}, "ESKIUSDT:6": {"x": 1}}))
        calistir.calistir(["BTCUSDT"], SahteGenel(7, .06))
        h = json.loads((calistir.VERI / "hafiza.json").read_text(encoding="utf-8"))
        self.assertNotIn("ESKIUSDT:5", h)
        self.assertEqual(h["ESKIUSDT:6"], {"x": 1})
        self.assertFalse([k for k, v in h.items() if ":" in k and v == {}])
        calistir.calistir(["BTCUSDT"], SahteGenel(8, .06))  # boş kayıtlar yeniden açılabiliyor

    def test_ayni_uyari_tekrar_yeni_sayilmaz(self):
        calistir.calistir(["BTCUSDT"], SahteGenel(7, .06))
        ilk = [o for o in self.ozet()["olaylar"] if o["tur"] == "uyari"]
        calistir.calistir(["BTCUSDT"], SahteGenel(7, .06))
        ikinci = [o for o in self.ozet()["olaylar"] if o["tur"] == "uyari"]
        self.assertTrue(ilk)
        self.assertLess(len(ikinci) - len(ilk), len(ilk))

    def test_sohbet_uretilir(self):
        calistir.calistir(["BTCUSDT", "ETHUSDT"], SahteGenel(4, .06))
        _, _, sohbetler = self.hepsi()
        for s in ("BTCUSDT", "ETHUSDT"):
            sohbet = sohbetler[s]
            turler = {m["tur"] for m in sohbet}
            self.assertEqual(sohbet[0]["tur"], "denetim")
            self.assertEqual(sohbet[-1]["tur"], "ozet")
            self.assertIn("gozlem", turler)
            # Her cevap bir soruyu izler ve sorulan bottan gelir
            for i, m in enumerate(sohbet):
                if m["tur"] == "cevap":
                    self.assertEqual(sohbet[i - 1]["tur"], "soru")
                    self.assertEqual(sohbet[i - 1]["kime"], m["no"])

    def test_denetci_bozuk_botu_yakalar_ve_susturur(self):
        from botlar import ortak
        kayit = list(ortak.KAYIT)
        try:
            # Bot 1'i boz: eşiği %3 yerine %30 yap -> hareketleri kaçırır
            i = next(i for i, b in enumerate(ortak.KAYIT) if b[0] == 1)
            no, ad, ac, _ = ortak.KAYIT[i]

            def bozuk(v, h):
                m = v.mumlar("1h")[-1]
                d = (m.c - m.o) / m.o * 100
                return ortak.uyari("x", "yukari") if abs(d) >= 30 else ortak.normal("y")
            ortak.KAYIT[i] = (no, ad, ac, bozuk)
            calistir.calistir(["BTCUSDT"], SahteGenel(4, .06))
            o, sonuclar, sohbetler = self.hepsi()
            self.assertEqual(o["denetim"]["botlar"]["1"]["durum"], "ARIZALI")
            self.assertTrue(sonuclar["BTCUSDT"]["1"]["susturuldu"])
            self.assertFalse(any(m["no"] == 1 for m in sohbetler["BTCUSDT"]))
        finally:
            ortak.KAYIT[:] = kayit

    def test_tum_sinavlar_gecer(self):
        from botlar import denetci
        r = denetci.sinav(tum_botlar())
        self.assertGreaterEqual(len(r), 41)
        self.assertEqual([n for n, (g, _) in r.items() if not g], [])

    def test_karar_kurali(self):
        from botlar.karne import karar
        from botlar.ortak import Sonuc
        al = {i: Sonuc(True, "x", "yukari") for i in range(1, 5)}
        self.assertEqual(karar(al)[0], "AL")
        sat = {i: Sonuc(True, "x", "asagi") for i in range(1, 5)}
        self.assertEqual(karar(sat)[0], "BEKLE")  # SAT kararı kaldırıldı
        karisik = {**{i: Sonuc(True, "x", "yukari") for i in range(1, 4)},
                   **{i: Sonuc(True, "x", "asagi") for i in range(4, 7)}}
        self.assertEqual(karar(karisik)[0], "BEKLE")
        self.assertEqual(karar({1: Sonuc(True, "x", "yukari")})[0], "BEKLE")  # çok az görüş

    def test_agirlikli_karar(self):
        from botlar.karne import karar
        from botlar.ortak import Sonuc
        kural = {"agirlik": {"5": {"U": 8.0}, "21": {"D": 3.0}, "61": {"U": 2.0}},
                 "al": {"secilen": "agirlikli", "esik": 6.0}, "kesin": {"secilen": "esit"}}
        g = {5: Sonuc(True, "x", "yukari")}
        self.assertEqual(karar(g, kural)[0], "AL")            # tek ama geçmişte çok isabetli bot
        self.assertEqual(karar(g)[0], "BEKLE")                # eşit kuralda yetersiz
        g[21] = Sonuc(True, "aşırı alım", "asagi")            # 'ters' bot: düşüş dediğinde fiyat yükselmiş
        self.assertEqual(karar(g, kural)[3], 11.0)
        cok = {i: Sonuc(True, "x", "yukari") for i in range(30, 40)}  # ağırlığı olmayan botlar karar veremez
        self.assertEqual(karar(cok, kural)[0], "BEKLE")
        piyasa = {61: Sonuc(True, "aşırı korku", "yukari")}
        self.assertEqual(karar({}, kural, piyasa)[3], 2.0)     # piyasa botları ağırlıklı skora katılır
        kural["al"]["secilen"] = "esit"
        self.assertEqual(karar(cok, kural)[0], "AL")          # eşit kural seçildiyse eski davranış

    def test_karne_24_saat_sonra_degerlendirir(self):
        from botlar import karne
        k = []
        karne.kaydet(k, "BTCUSDT", "AL", 100.0, 0, "t0")
        karne.kaydet(k, "ETHUSDT", "SAT", 10.0, 0, "t0")
        karne.kaydet(k, "BTCUSDT", "AL", 101.0, 3600, "t1")  # aynı karar, 24s dolmadı: kaydedilmez
        self.assertEqual(len(k), 2)
        karne.degerlendir(k, {"BTCUSDT": 110.0, "ETHUSDT": 11.0}, 12 * 3600)
        self.assertTrue(all(x["sonuc"] is None for x in k))  # vade dolmadı
        karne.degerlendir(k, {"BTCUSDT": 110.0, "ETHUSDT": 11.0}, 25 * 3600)
        self.assertEqual([x["sonuc"] for x in k], [True, False])  # AL tuttu, SAT tutmadı
        ist = karne.istatistik(k)
        self.assertEqual(ist["toplam"], {"adet": 2, "dogru": 1, "isabet": 50.0})
        self.assertEqual(ist["kararlar"]["AL"]["ort_getiri"], 10.0)
        # Kural değişince yeni kural ayrı ölçülür; eski kararlar karışmaz
        karne.kaydet(k, "BTCUSDT", "AL", 110.0, 26 * 3600, "t2", "agirlikli")
        self.assertEqual(len(k), 3)  # aynı karar ama farklı kural: yeni kayıt
        karne.degerlendir(k, {"BTCUSDT": 99.0}, 51 * 3600)
        self.assertEqual(karne.istatistik(k, "agirlikli")["toplam"], {"adet": 1, "dogru": 0, "isabet": 0.0})
        self.assertEqual(karne.istatistik(k, "esit")["toplam"]["adet"], 2)

    def test_karne_calistirmada_birikir(self):
        with patch("time.time", return_value=1767225600):
            calistir.calistir(["BTCUSDT", "ETHUSDT"], SahteGenel(4, .06), simdi="2026-01-01T00:00:00+00:00")
        o, _, sohbetler = self.hepsi()
        self.assertEqual({x["s"] for x in o["coinler"]}, {"BTCUSDT", "ETHUSDT"})
        self.assertTrue(all(x["k"] in ("AL", "SAT", "BEKLE") for x in o["coinler"]))
        self.assertIn("KARAR:", sohbetler["BTCUSDT"][-1]["metin"])
        self.assertEqual(o["karne"]["bekleyen"], 2)
        self.assertEqual(o["bot_karne"]["bekleyen"], 1)  # botların görüşleri canlı karne için kaydedildi
        tp = o["trend_portfoy"]  # canlı strateji: BTC + ETH trend portföyü ve ileriye dönük karnesi
        self.assertEqual(set(tp["coinler"]), {"BTCUSDT", "ETHUSDT"})
        self.assertTrue(all(v in (0.0, 0.5) for v in tp["agirlik"].values()))
        if tp["karne"]:
            self.assertEqual(set(tp["karne"]["ici"]), {"BTCUSDT", "ETHUSDT"})
        with patch("time.time", return_value=1767315600):
            calistir.calistir(["BTCUSDT", "ETHUSDT"], SahteGenel(5), simdi="2026-01-02T01:00:00+00:00")
        c = self.ozet()
        biten = [k for k in c["karne"]["son"] if k["sonuc"] is not None]
        self.assertEqual(len(biten), 2)
        self.assertTrue(all(x["olcum_sn"] == 1767312000 for x in biten))
        self.assertTrue(c["radar"]["gecerli"])
        self.assertFalse(c["radar"]["kisa_al"])
        self.assertEqual(self.coin("BTCUSDT")["mumlar"]["1d"][-1][0], 1767312000)
        bk = c["bot_karne"]  # 25 saat sonra: önceki görüntü değerlendirildi, yenisi alındı
        self.assertEqual((bk["gun"], bk["olcum"], bk["bekleyen"]), (1, 2, 1))
        self.assertTrue(all(b["hukum"] == "az_veri" for b in bk["botlar"].values()))
        self.assertTrue({"61", "70"} & set(bk["botlar"]))  # piyasa ve konsensüs botları da ölçülür

    def test_canli_bot_karnesi(self):
        """Görüşler 4 saatte bir kaydedilir, 24 saat sonra gerçek fiyatla karşılaştırılır."""
        from botlar import bot_karne
        rnd = random.Random(7)
        coinler = [f"C{i}" for i in range(10)]
        adim = 6 * 25 + 7
        fiyat = {c: [100.0] for c in coinler}
        for c in coinler:
            for _ in range(adim + 6):
                fiyat[c].append(fiyat[c][-1] * (1 + rnd.gauss(0, 0.02)))
        bk, t0, nolar = {}, 1_780_000_000, [51, 52, 33]
        for i in range(adim):
            simdi = t0 + i * bot_karne.ADIM_SN
            bot_karne.degerlendir(bk, simdi, {c: fiyat[c][i] for c in coinler})
            self.assertTrue(bot_karne.anlik_zamani(bk, simdi))
            # #51 geleceği biliyormuş gibi (24 saat sonra fiyat yüksekse 'U'), #52 rastgele, #33 hep yönsüz uyarı
            kodlar = {c: ("U" if fiyat[c][i + 6] > fiyat[c][i] else "d") + rnd.choice("ud") + "!" for c in coinler}
            bot_karne.anlik_ekle(bk, simdi, nolar, kodlar, {c: fiyat[c][i] for c in coinler},
                                 {c: 0.03 for c in coinler})
            self.assertFalse(bot_karne.anlik_zamani(bk, simdi + 3600))
        self.assertEqual(len(bk["anlik"]), 6)  # son 24 saatin görüntüleri sonucu bekliyor
        ist = bot_karne.istatistik(bk)
        b = ist["botlar"]
        self.assertEqual(ist["olcum"], (adim - 6) * 10)
        self.assertEqual(b["51"]["kodlar"]["U"]["isabet"], 100.0)
        self.assertEqual(b["51"]["kodlar"]["d"]["isabet"], 0.0)
        self.assertEqual(b["51"]["hukum"], "ise_yariyor")
        self.assertIn(b["52"]["hukum"], ("etkisiz", "karisik", "ise_yariyor", "ters"))
        self.assertLessEqual(abs(b["52"]["kodlar"]["u"]["fark"]), 6)
        self.assertEqual(b["33"]["kodlar"]["!"]["oran"], 1.0)  # her ölçümde uyarı: hareket genel ortalamayla aynı
        self.assertEqual(b["33"]["hukum"], "etkisiz")
        # Çalışmalar aksarsa çok bayat görüntüler değerlendirilmeden atılır; eski günler silinir
        geç = t0 + adim * bot_karne.ADIM_SN + bot_karne.VADE_SN + bot_karne.GEC_SN + 3600
        self.assertEqual(bot_karne.degerlendir(bk, geç, {c: 1.0 for c in coinler}), 0)
        self.assertEqual(bk["anlik"], [])
        import datetime
        eski = [(datetime.date(2020, 1, 1) + datetime.timedelta(g)).isoformat() for g in range(100)]
        bk["gun"].update({g: {"t": [1, 1, 0.0, 0], "b": {}} for g in eski})
        bot_karne.degerlendir(bk, geç, {})
        self.assertEqual(len(bk["gun"]), bot_karne.SAKLA_GUN)
        self.assertNotIn("2020-01-01", bk["gun"])

    def test_rejimli_kural_canlida(self):
        """Geri test BTC rejimine göre kuralı seçtiyse canlı karar o rejimin ağırlıklarını kullanır."""
        calistir.VERI.mkdir(parents=True)
        (calistir.VERI / "geritest.json").write_text(json.dumps({
            "guncelleme": "2026-01-01T00:00:00+00:00", "taban": 50.0, "botlar": {},
            "kural": {"agirlik": {"3": {"U": 4.0}},
                      "rejim": {"agirlik": {"yukari": {"5": {"u": 3.0, "d": 1.0}}, "asagi": {"5": {"u": -9.0, "d": -9.0}}},
                                "taban": {"yukari": 2.0, "asagi": -3.0}},
                      "al": {"secilen": "rejimli", "esik": 4.5}, "kesin": {"secilen": "esit"}}}))
        calistir.calistir(["BTCUSDT", "ETHUSDT"], SahteGenel(4), simdi="2026-01-01T00:00:00+00:00")
        o = self.ozet()
        self.assertEqual(o["kural"]["al"], "rejimli")
        self.assertIn(o["kural"]["btc_rejim"], ("yukari", "asagi", None))
        for c in o["coinler"]:
            d = self.coin(c["s"])
            rejim = d["sonuclar"]["73"]["gorus"] or "yok"
            g5 = {"yukari": "u", "asagi": "d"}.get(d["sonuclar"]["5"]["gorus"])
            if d["sonuclar"]["5"]["durum"] == "UYARI":
                g5 = g5.upper() if g5 else None
            beklenen = ({"yukari": 2.0, "asagi": -3.0}[rejim] + {"yukari": {"u": 3.0, "d": 1.0},
                        "asagi": {"u": -9.0, "d": -9.0}}[rejim].get(g5, 0.0)) if rejim != "yok" else 0.0
            self.assertEqual(c["sk"], beklenen)
            self.assertEqual(c["k"], "BEKLE")  # Güncel N1 teyidi yok
            self.assertEqual(c["ham"], "AL" if beklenen >= 4.5 else "BEKLE")
            if rejim != "yok":
                self.assertIn("rejimine göre", d["sohbet"][-1]["metin"])

    def test_tum_coinler_uctan_uca(self):
        """Gerçek akış: coin evreni seçilir, göreli güç tüm coinler arasında hesaplanır, geri test kuralı uygulanır."""
        simdi = int(time.time() * 1000)

        class G(SahteGenel):
            def tum_tickerlar(self):
                return [{"symbol": f"C{i}USDT", "quoteVolume": str(1e8 - i * 1e6), "lastPrice": "1",
                         "closeTime": simdi} for i in range(12)] + [
                    {"symbol": "BTCUSDT", "quoteVolume": "9e9", "lastPrice": "1", "closeTime": simdi}]

            def goreli(self):
                return Genel.goreli(self)  # hayali coin yok: gerçekten 13 coin arasında kıyas
        calistir.VERI.mkdir(parents=True)
        (calistir.VERI / "geritest.json").write_text(json.dumps({
            "guncelleme": "2026-01-01T00:00:00+00:00", "taban": 50.0,
            "botlar": {"21": {"test": True, "hukum": "ters", "kodlar": {"D": {"n": 900, "isabet": 58.0, "fark": 8.0,
                                                                             "z": 4.1, "getiri": 0.5, "agirlik": 6.1}}},
                       "52": {"test": False}},
            "kural": {"agirlik": {"3": {"U": 4.0}, "21": {"D": 6.1}, "71": {"U": 3.0, "D": -3.0}},
                      "al": {"secilen": "agirlikli", "esik": 3.5}, "kesin": {"secilen": "agirlikli", "esik": 6.0}}}))
        calistir.calistir(None, G(3, .06), izlenen=("BTCUSDT",))
        o = self.ozet()
        self.assertEqual(len(o["coinler"]), 13)
        self.assertEqual(o["kural"]["al"], "agirlikli")
        self.assertTrue(all(c["sk"] is not None for c in o["coinler"]))
        self.assertTrue(all(c["k"] == "BEKLE" for c in o["coinler"]))
        self.assertTrue(all((c["ham"] == "AL") == (c["sk"] >= 3.5) for c in o["coinler"]))
        self.assertIn("ağırlıklı skor", o["kesin_kriterler"][0])
        d = o["denetim"]["botlar"]
        self.assertEqual(d["21"]["durum"], "ŞÜPHELİ")  # geri testte ters çalıştığı görüldü
        self.assertTrue(any("TERS" in n for n in d["21"]["notlar"]))
        self.assertTrue(any("ölçülemedi" in n for n in d["52"]["notlar"]))
        c = self.coin("C1USDT")
        self.assertIn(c["sonuclar"]["71"]["durum"], ("UYARI", "NORMAL"))  # 13 coin arasında kıyaslandı
        self.assertIn("ağırlıklı skoru", c["sohbet"][-1]["metin"])
        self.assertIn("gorus", c["sonuclar"]["1"])

    def test_telegram_tl(self):
        self.assertEqual(calistir.tl(2.5, 40.0), "₺100,00 (2.5 $)")
        self.assertEqual(calistir.tl(95000, 40.0), "₺3.800.000 (95000 $)")
        self.assertEqual(calistir.tl(1.5, None), "1.5 $")

    def test_evren_filtreler(self):
        from botlar.ortak import evren
        simdi = int(time.time() * 1000)

        class G(SahteGenel):
            def tum_tickerlar(self):
                def t(s, h, kapanis=simdi):
                    return {"symbol": s, "quoteVolume": str(h), "lastPrice": "1", "closeTime": kapanis}
                return [t("BTCUSDT", 9e9), t("ETHUSDT", 5e9), t("SOLUSDT", 2e9), t("USDCUSDT", 8e9), t("UUSDT", 7e9),
                        t("BTCUPUSDT", 3e9), t("ETHBTC", 9e9), t("AZUSDT", 5e5), t("ESKIUSDT", 4e9, simdi - 9e9),
                        t("DOGEUSDT", 1e9)]
        s = evren(G(1), en_az_hacim=1e6, en_fazla=3, zorunlu=("BTCUSDT", "DOGEUSDT"))
        self.assertEqual(s, ["BTCUSDT", "DOGEUSDT", "ETHUSDT", "SOLUSDT"])  # zorunlular başta, sonra hacme göre

    def _guclu_yukselis(self):
        from botlar.ortak import Sonuc
        g = {n: Sonuc(True, f"bot {n}", "yukari") for n in (1, 3, 11, 17, 24, 41, 45, 52)}
        g[30] = Sonuc(False, "zayıf itiraz", egilim="asagi")
        return g

    def test_kesin_al_kriterleri_ve_fiyatlar(self):
        from botlar import kesin, karne
        from botlar.denetci import SinavGenel
        adlar = {n: f"Bot {n}" for n in range(1, 71)}
        v = SinavGenel().veri("SINAVUSDT")
        v.t["quoteVolume"] = "1e8"
        v.degistir("1d", slice(None), h=lambda x: x.h * 1.02, l=lambda x: x.l * 0.98)  # gerçekçi günlük oynaklık
        g = self._guclu_yukselis()
        sinyal, eksik = kesin.degerlendir(v, g, karne.karar(g), adlar)
        self.assertEqual(eksik, [])
        self.assertLess(sinyal["stop"], sinyal["giris"])
        self.assertLess(sinyal["giris"], sinyal["hedef"])
        self.assertAlmostEqual(sinyal["hedef_yuzde"], -2 * sinyal["stop_yuzde"], delta=0.02)  # kazanç/risk = 2
        self.assertEqual(len(sinyal["destekleyen"]), 8)
        self.assertEqual([x["no"] for x in sinyal["karsi"]], [30])
        # Geri testin seçtiği hedef/stop mesafesi kullanılır (1 ATR / 1 ATR → simetrik)
        kural = {"kesin": {"secilen": "esit", "hedef_atr": 1.0, "stop_atr": 1.0}}
        s2, _ = kesin.degerlendir(v, g, karne.karar(g), adlar, kural)
        self.assertAlmostEqual(s2["hedef_yuzde"], -s2["stop_yuzde"], delta=0.02)
        # Hacim teyidi yoksa kesin değil
        g2 = {n: s for n, s in g.items() if n not in (41,)}
        self.assertIsNone(kesin.degerlendir(v, g2, karne.karar(g2), adlar)[0])
        # Düşük hacimli coin kesin değil
        v.t["quoteVolume"] = "1e6"
        self.assertIsNone(kesin.degerlendir(v, g, karne.karar(g), adlar)[0])
        # Fiyatı hiç oynamayan (stabil) coin kesin değil
        v2 = SinavGenel().veri("RWUSDUSDT")
        v2.t["quoteVolume"] = "1e8"
        self.assertIn("stabil", " ".join(kesin.degerlendir(v2, g, karne.karar(g), adlar)[1]))
        # Aşırı oynak coin (zarar-durdur −%10'dan derin) kesin değil
        self.assertIn("aşırı oynak", " ".join(kesin.kosullar({}, ("AL", 20, 0, None), 1e8, 0.3)))

    def test_kesin_al_skor_dokumu(self):
        """Ağırlıklı kuralda Kesin AL kaydı skoru hangi botların oluşturduğunu gösterir; katkıların toplamı skordur.
        Düşüş diyen bir bot geçmişte düşüşten sonra yükseliş geldiyse skoru artırır (görüş sayısı skoru belirlemez)."""
        from botlar import kesin, karne
        from botlar.denetci import SinavGenel
        from botlar.ortak import Sonuc
        adlar = {n: f"Bot {n}" for n in range(1, 75)}
        v = SinavGenel().veri("SINAVUSDT")
        v.t["quoteVolume"] = "1e8"
        v.degistir("1d", slice(None), h=lambda x: x.h * 1.02, l=lambda x: x.l * 0.98)
        g = {2: Sonuc(True, "24 saatte %-9", "asagi"), 74: Sonuc(False, "48 saatte %-14", egilim="asagi"),
             11: Sonuc(False, "EMA20 altta", egilim="asagi"), 23: Sonuc(True, "RSI 18", "yukari")}
        piyasa = {61: Sonuc(True, "aşırı korku", "yukari")}
        kural = {"agirlik": {"2": {"D": 4.8}, "74": {"d": 5.2}, "61": {"U": 1.5}, "11": {"D": 9.0}},
                 "al": {"secilen": "agirlikli", "esik": 0.5}, "kesin": {"secilen": "agirlikli", "esik": 10.0}}
        k = karne.karar(g, kural, piyasa)
        self.assertEqual(k[0], "AL")
        sinyal, eksik = kesin.degerlendir(v, g, k, adlar, kural, piyasa)
        self.assertEqual(eksik, [])
        self.assertEqual([(x["no"], x["kod"], x["agirlik"]) for x in sinyal["katki"]],
                         [(74, "d", 5.2), (2, "D", 4.8), (61, "U", 1.5)])  # 11'in görüşü 'd', ağırlığı 'D' için
        self.assertEqual(sinyal["katki"][0]["ad"], "Bot 74")
        self.assertAlmostEqual(sinyal["katki_taban"] + sum(x["agirlik"] for x in sinyal["katki"]), sinyal["skor"])
        self.assertEqual(len(sinyal["karsi"]), 3)
        # Rejime göre kuralda rejimin kendi etkisi de dökümde yer alır
        g[73] = Sonuc(False, "BTC rejimi: ayı", egilim="asagi")
        kr = {**kural, "al": {"secilen": "rejimli", "esik": 0.5},
              "rejim": {"agirlik": {"asagi": {"2": {"D": 7.0}}}, "taban": {"asagi": 4.0}}}
        k = karne.karar(g, kr, piyasa)
        taban, kt = karne.katkilar(g, kr, piyasa)
        self.assertEqual((taban, kt), (4.0, [{"no": 2, "kod": "D", "agirlik": 7.0}]))
        self.assertAlmostEqual(k[3], 11.0)
        # Eşit oy kuralında döküm yoktur
        s3, _ = kesin.degerlendir(v, self._guclu_yukselis(), karne.karar(self._guclu_yukselis()), adlar)
        self.assertNotIn("katki", s3)

    def test_kisa_gecmisli_coin_cokmez(self):
        from botlar.denetci import SinavGenel
        v = SinavGenel().veri("YENIUSDT")
        v.m = {a: m[-40:] for a, m in v.m.items()}  # yeni listelenmiş: 40 mum
        for no, _, _, f in tum_botlar():
            v.sonuclar = {}
            try:
                f(v, {})
            except VeriYok:
                pass  # "veri yok" kabul, çökme değil

    def test_kesin_karne_hedef_ve_stop(self):
        from botlar import kesin
        from botlar.ortak import Mum

        class G:
            def __init__(self, mumlar):
                self.m = mumlar

            def veri(self, s):
                g = self

                class V:
                    def mumlar(self, a):
                        return g.m[s]
                return V()
        t0 = 1_800_000_000

        def mum(t, h, lo, c=100):
            return Mum([t * 1000, c, h, lo, c, 1, t * 1000 + 1, 1, 1, 0.5])
        k = []
        kesin.kaydet(k, {"sembol": "A", "giris": 100, "hedef": 110, "stop": 95}, t0, "t")
        kesin.kaydet(k, {"sembol": "B", "giris": 100, "hedef": 110, "stop": 95}, t0, "t")
        kesin.kaydet(k, {"sembol": "C", "giris": 100, "hedef": 110, "stop": 95}, t0, "t")
        self.assertFalse(kesin.kaydet(k, {"sembol": "A", "giris": 1, "hedef": 2, "stop": 0.5}, t0, "t"))
        mumlar = {"A": [mum(t0 - 3600, 200, 1), mum(t0, 111, 99)],   # sinyalden önceki mum sayılmaz
                  "B": [mum(t0, 104, 94)],                            # stop
                  "C": [mum(t0, 104, 96, 103)]}                       # henüz bir şey yok
        biten = kesin.takip(k, G(mumlar), t0 + 7200)
        self.assertEqual({x["sembol"]: x["sonuc"] for x in biten}, {"A": "HEDEF", "B": "STOP"})
        kesin.takip(k, G(mumlar), t0 + 73 * 3600)
        # Tek bir eski mum, 72 saatlik süre çıkışının fiyatını kanıtlamaz.
        self.assertIsNone(k[2]["sonuc"])
        self.assertTrue(k[2]["veri_bekliyor"])
        mumlar["C"] = [mum(t0 + i * 3600,104,96,103) for i in range(72)]
        mumlar["C"].append(mum(t0 + 72*3600, 200, 1))
        kesin.takip(k, G(mumlar), t0 + 73 * 3600)
        self.assertEqual(k[2]["sonuc"], "SURE")
        self.assertEqual(k[2]["bitis"], t0 + 72 * 3600)
        self.assertEqual(k[2]["getiri"], 3.0)
        ist = kesin.istatistik(k)
        self.assertEqual((ist["hedef"], ist["stop"], ist["sure"], ist["isabet"]), (1, 1, 1, 50.0))

        # izleyen stop: hedef yok, stop tepe − iz; sonraki çalışmada eski mumlara geriye dönük uygulanmaz
        z = []
        kesin.kaydet(z, {"sembol": "D", "giris": 100, "hedef": None, "stop": 90, "iz": 10, "vade_saat": 24}, t0, "t")
        m2 = {"D": [mum(t0, 101, 95), mum(t0 + 3600, 101, 95), mum(t0 + 7200, 130, 121, 124)]}
        self.assertEqual(kesin.takip(z, G(m2), t0 + 3 * 3600), [])
        self.assertEqual(z[0]["stop"], 120)  # 95'e inen ilk mum yeni stopla yeniden sınanmadı
        m2["D"].append(mum(t0 + 3 * 3600, 125, 118, 123))
        self.assertEqual([x["getiri"] for x in kesin.takip(z, G(m2), t0 + 4 * 3600)], [20.0])
        # 24 saatlik süre: 24 saat sonra kapanır
        z2 = []
        kesin.kaydet(z2, {"sembol": "C", "giris": 100, "hedef": 110, "stop": 95, "vade_saat": 24}, t0, "t")
        self.assertEqual(kesin.takip(z2, G(mumlar), t0 + 25 * 3600)[0]["sonuc"], "SURE")

    def test_kesin_btc_filtresi(self):
        from botlar import kesin
        kural = {"al": {"secilen": "agirlikli", "esik": 0.5},
                 "kesin": {"secilen": "agirlikli", "esik": 1.0, "btc_min": -2.0}}
        k = ("AL", 20, 0, 5.0)
        self.assertEqual(kesin.kosullar({}, k, 1e9, 0.05, kural, -1.0), [])
        self.assertIn("BTC 24 saatte", " ".join(kesin.kosullar({}, k, 1e9, 0.05, kural, -5.0)))
        self.assertTrue(kesin.kosullar({}, k, 1e9, 0.05, kural, None))  # BTC verisi yoksa verilmez
        self.assertTrue(any("BTC" in c for c in kesin.kriterler(kural)))

    def test_grafik_isaretleri(self):
        """Panel grafiği: karnedeki yalnızca karar DEĞİŞİMLERİ ve gönderilen Güçlü AL bildirimleri (30 gün)."""
        h = {"KARNE": [{"sembol": "A", "karar": k, "fiyat": f, "zaman": t} for t, k, f in
                       [(100, "BEKLE", 1.0), (200, "AL", 1.1), (300, "AL", 1.2), (400, "BEKLE", 1.3)]]}
        calistir.al_bildirimi(h, {"A": (("AL", 9, 1, 15.0), 1.1)}, 12.0, {"A": 1.1}, 200, None)
        g = calistir.grafik_isaretleri(h)
        self.assertEqual(g["A"]["k"], [[100, "BEKLE", 1.0], [200, "AL", 1.1], [400, "BEKLE", 1.3]])
        self.assertEqual(g["A"]["g"], [[200, 1.1, 15.0]])
        calistir.al_bildirimi(h, {}, 12.0, {}, 200 + 31 * 86400, None)
        self.assertNotIn("g", calistir.grafik_isaretleri(h)["A"])  # 30 günden eski bildirim düşer

    def test_islem_yol_mumlari_ve_vade(self):
        """15 dakikalık mumla erken stop; vade sonrası hareket sayılmaz; SURE çıkışı vadenin son mumunun kapanışı;
        kural okunamazsa yeni işlem açılmaz."""
        from botlar import islem
        t0 = 1_800_000_000
        def mum(t, h, lo, c=100, o=100):
            return Mum([t * 1000, o, h, lo, c, 1, t * 1000 + 1, 1, 1, 0.5])
        gunluk = [mum(t0 - (40 - i) * 86400, 102, 98) for i in range(40)]
        seri = {"15m": [], "1h": []}
        class G:
            def veri(self, s):
                class V:
                    def mumlar(self, a):
                        return gunluk if a == "1d" else seri[a]
                    def fiyat(self):
                        return 130
                return V()
        kural = {"islem": {"giris_esigi": 5.0, "stop_atr": 3.0, "vade_saat": 24, "komisyon": 0.2, "cikis": "sure"}}
        durum = {"A": (("AL", 10, 0, 6.0), 100.0)}
        self.assertFalse(islem.ayarlar(None)["acik"])
        self.assertEqual(islem.guncelle({}, [], durum, G(), t0, "t", None)[0], [])
        acik = {}
        islem.guncelle(acik, [], durum, G(), t0, "t", kural)
        # girişten 15 dk sonra stopun altına iniş: saatlik mum henüz kapanmadan 15 dakikalıkla yakalanır
        seri["15m"] = [mum(t0 + 900 * i, 101, 99) for i in range(1)] + [mum(t0 + 900, 100, 89)]
        _, kap = islem.guncelle(acik, [], {}, G(), t0 + 1800, "t", kural)
        self.assertEqual(kap[0]["sonuc"], "STOP")
        # vade içinde stop yok, vadeden SONRA stopun altı: sayılmaz; çıkış fiyatı vadenin son saatlik mumunun kapanışı
        acik = {}
        islem.guncelle(acik, [], durum, G(), t0, "t", kural)
        seri["15m"] = []  # 15 dakikalık geçmiş girişe yetişmiyor → saatlik
        seri["1h"] = [mum(t0 + 3600 * i, 101, 99, c=100 + i * 0.2) for i in range(24)] + [mum(t0 + 24 * 3600, 100, 80)]
        _, kap = islem.guncelle(acik, [], {}, G(), t0 + 26 * 3600, "t", kural)
        self.assertEqual(kap[0]["sonuc"], "SURE")
        self.assertAlmostEqual(kap[0]["cikis"], 100 + 23 * 0.2)  # şimdiki fiyat (130) değil

    def test_islem_takibi(self):
        """Güçlü AL'da alış (stop = giriş − 3 ATR), AL bitince / 24 saatte / stopta satış, %1 risk büyüklüğü."""
        from botlar import islem
        t0 = 1_800_000_000
        def mum(t, h, lo, c=100, o=100):
            return Mum([t * 1000, o, h, lo, c, 1, t * 1000 + 1, 1, 1, 0.5])
        gunluk = [mum(t0 - (40 - i) * 86400, 102, 98) for i in range(40)]  # günlük ATR ≈ 4
        saatlik = {"A": [mum(t0, 101, 99)], "B": []}
        class G:
            def veri(self, s):
                class V:
                    def mumlar(self, a):
                        return gunluk if a == "1d" else saatlik[s]
                    def fiyat(self):
                        return 100
                return V()
        kural = {"islem": {"giris_esigi": 5.0, "stop_atr": 3.0, "vade_saat": 24, "komisyon": 0.2}}
        acik, gecmis = {}, []
        durum = {"A": (("AL", 10, 0, 6.0), 100.0), "B": (("AL", 10, 0, 2.0), 100.0)}  # B zayıf AL: alınmaz
        acilan, _ = islem.guncelle(acik, gecmis, durum, G(), t0, "t", kural)
        self.assertEqual([x["sembol"] for x in acilan], ["A"])
        self.assertAlmostEqual(acik["A"]["stop"], 90.0, places=6)  # 3 ATR = %12 ama en fazla %10
        self.assertEqual(acik["A"]["pozisyon"], 9.8)  # %1 risk, %10 stop ve her iki yönde komisyon
        # AL bitti → sat
        _, kap = islem.guncelle(acik, gecmis, {"A": (("BEKLE", 1, 5, 0.0), 103.0)}, G(), t0 + 3600, "t", kural)
        self.assertEqual((kap[0]["sonuc"], kap[0]["getiri"], kap[0]["net"]), ("AL_BITTI", 3.0, 2.79))  # 103 × 0,999 / 1,001 − 100
        self.assertNotIn("A", acik)
        # yeniden aç, sonra fiyat stopun altına iner → stop
        islem.guncelle(acik, gecmis, durum, G(), t0 + 7200, "t", kural)
        saatlik["A"] = [mum(t0 + 2 * 3600, 101, 99), mum(t0 + 3 * 3600, 101, 89)]
        _, kap = islem.guncelle(acik, gecmis, durum, G(), t0 + 4 * 3600, "t", kural)
        self.assertEqual(kap[0]["sonuc"], "STOP")
        # 24 saat dolunca, AL sürse bile sat
        saatlik["A"] = [mum(t0 + i * 3600, 101, 99) for i in range(72)]
        islem.guncelle(acik, gecmis, durum, G(), t0 + 5 * 3600, "t", kural)
        _, kap = islem.guncelle(acik, gecmis, durum, G(), t0 + 30 * 3600, "t", kural)
        self.assertEqual(kap[0]["sonuc"], "SURE")
        self.assertEqual(islem.istatistik(gecmis)["adet"], 3)
        # 'sure' kuralı: AL bitse de süre dolana kadar tutulur; BTC filtresi: BTC trend altındayken alınmaz
        kural2 = {"islem": {**kural["islem"], "cikis": "sure", "vade_saat": 72, "filtre": "bt"}}
        acik2 = {}
        acilan, _ = islem.guncelle(acik2, [], durum, G(), t0, "t", kural2, {"ici": False})
        self.assertEqual(acilan, [])
        acilan, _ = islem.guncelle(acik2, [], durum, G(), t0, "t", kural2, {"ici": True})
        self.assertEqual([x["sembol"] for x in acilan], ["A"])
        _, kap = islem.guncelle(acik2, [], {"A": (("BEKLE", 1, 5, 0.0), 103.0)}, G(), t0 + 3600, "t", kural2)
        self.assertEqual(kap, [])  # AL bitti ama kural 'sure': tutulmaya devam
        _, kap = islem.guncelle(acik2, [], {"A": (("BEKLE", 1, 5, 0.0), 104.0)}, G(), t0 + 72 * 3600, "t", kural2)
        self.assertEqual(kap[0]["sonuc"], "SURE")
        # geri testte hiçbir işlem kuralı kârlı değilse yeni işlem açılmaz
        kapali = {"islem": {**kural["islem"], "acik": False}}
        self.assertEqual(islem.guncelle({}, [], durum, G(), t0, "t", kapali)[0], [])
        # 'bt+ct': coinin kendisi de 50 günlük ortalamanın üstünde olmalı (40 günlük geçmişle karar verilmez)
        cift = {"islem": {**kural2["islem"], "filtre": "bt+ct"}}
        self.assertEqual(islem.guncelle({}, [], durum, G(), t0, "t", cift, {"ici": True})[0], [])
        # hedefli kural: fiyat +%8'e çıkınca HEDEF ile satılır; aynı saatte stop da görülürse STOP (temkinli)
        hed = {"islem": {**kural["islem"], "cikis": "sure", "vade_saat": 72, "hedef": "y8"}}
        acik3 = {}
        islem.guncelle(acik3, [], durum, G(), t0, "t", hed)
        self.assertAlmostEqual(acik3["A"]["hedef"], 108.0)
        self.assertEqual(acik3["A"]["hedef_yuzde"], 8.0)
        saatlik["A"] = [mum(t0, 101, 99), mum(t0 + 3600, 105, 99), mum(t0 + 7200, 109, 101)]
        _, kap = islem.guncelle(acik3, [], durum, G(), t0 + 3 * 3600, "t", hed)
        self.assertEqual((kap[0]["sonuc"], kap[0]["getiri"]), ("HEDEF", 8.0))
        islem.guncelle(acik3, [], durum, G(), t0 + 4 * 3600, "t", hed)
        saatlik["A"] = [mum(t0 + 4 * 3600, 101, 99), mum(t0 + 5 * 3600, 109, 89)]
        _, kap = islem.guncelle(acik3, [], durum, G(), t0 + 6 * 3600, "t", hed)
        self.assertEqual(kap[0]["sonuc"], "STOP")
        # hedefsiz kural + referans: bilgi amaçlı hedef kaydedilir ama satış tetiklemez
        ref = {"islem": {**kural2["islem"], "filtre": None, "referans_hedef_yuzde": 5.0}}
        acik4 = {}
        saatlik["A"] = []
        islem.guncelle(acik4, [], durum, G(), t0, "t", ref)
        self.assertAlmostEqual(acik4["A"]["ref_hedef"], 105.0)
        self.assertNotIn("hedef", acik4["A"])
        saatlik["A"] = [mum(t0 + 3600, 110, 99)]
        self.assertEqual(islem.guncelle(acik4, [], durum, G(), t0 + 2 * 3600, "t", ref)[1], [])
        self.assertAlmostEqual(islem.hedef_fiyati(100, 0.04, "a3"), 112.0)
        self.assertIsNone(islem.hedef_fiyati(100, 0.04, None))
        gunluk[:] = [mum(t0 - (60 - i) * 86400, 102 + i, 98 + i, c=100 + i) for i in range(60)]  # yükselen coin
        self.assertEqual([x["sembol"] for x in islem.guncelle({}, [], durum, G(), t0, "t", cift, {"ici": True})[0]], ["A"])
        self.assertFalse(islem.trend_ici([mum(0, 1, 1, c=100 - i) for i in range(60)]))

    def test_evren_asiri_oynak_coini_elemez_mi(self):
        from botlar.ortak import evren
        t = int(time.time() * 1000)
        class G(Genel):
            def tum_tickerlar(self):
                return [{"symbol": "BTCUSDT", "lastPrice": "100", "highPrice": "160", "lowPrice": "90",
                         "quoteVolume": "1e9", "closeTime": t},
                        {"symbol": "SAKINUSDT", "lastPrice": "10", "highPrice": "10.5", "lowPrice": "9.6",
                         "quoteVolume": "5e7", "closeTime": t},
                        {"symbol": "OYNAKUSDT", "lastPrice": "10", "highPrice": "14", "lowPrice": "9",
                         "quoteVolume": "9e7", "closeTime": t},
                        {"symbol": "NVDABUSDT", "lastPrice": "180", "highPrice": "182", "lowPrice": "179",
                         "quoteVolume": "8e7", "closeTime": t},
                        {"symbol": "XAUTUSDT", "lastPrice": "4000", "highPrice": "4010", "lowPrice": "3990",
                         "quoteVolume": "7e7", "closeTime": t}]
        # BTC zorunlu; aşırı oynak coin ve hisse / altın tokenları elenir
        self.assertEqual(evren(G(), 1e6, 10), ["BTCUSDT", "SAKINUSDT"])

    def test_hisse_benzeri_hafta_sonu(self):
        """Listede olmayan hisse tokenı: hafta sonu fiyat neredeyse durur; coin hafta sonu da hareket eder."""
        from botlar.ortak import hisse_benzeri
        rnd = random.Random(5)
        bas = 1_798_761_600  # bir pazartesi 00:00 UTC
        def seri(hafta_sonu_oynaklik):
            f, out = 100.0, []
            for i in range(500):
                t = bas + i * 3600
                hs = time.gmtime(t).tm_wday >= 5
                f *= 1 + rnd.gauss(0, 0.01 * (hafta_sonu_oynaklik if hs else 1))
                out.append(Mum([t * 1000, f, f, f, f, 1, t * 1000 + 1, 1, 1, 0.5]))
            return out
        self.assertTrue(hisse_benzeri(seri(0.2)))
        self.assertFalse(hisse_benzeri(seri(0.8)))   # kripto: hafta sonu biraz daha sakin olabilir
        self.assertFalse(hisse_benzeri(seri(0.2)[:100]))  # yeterli hafta sonu yok: karar verilmez
        self.assertFalse(hisse_benzeri(seri(0.2)[:100], "YENIUSDT"))
        self.assertTrue(hisse_benzeri(seri(0.8)[:100], "AMZNBUSDT"))  # yeni listelenmiş, adı B ile biten: hisse tokenı

    def test_kesin_teyit(self):
        """Teyitli Kesin AL: düşen bıçak (24 saatin dibinde) ve yalnızca 'aşırı düştü' botları yetmez."""
        from botlar import kesin
        kural = {"al": {"secilen": "agirlikli", "esik": 0.5},
                 "kesin": {"secilen": "agirlikli", "esik": 1.0, "teyit": True}}
        k = ("AL", 20, 0, 5.0)
        self.assertEqual(kesin.kosullar({12: "U", 22: "U"}, k, 1e9, 0.05, kural, None, 2.0), [])  # trend botu 12
        self.assertIn("dibinden", " ".join(kesin.kosullar({12: "U"}, k, 1e9, 0.05, kural, None, 0.2)))
        self.assertIn("teyidi yok", " ".join(kesin.kosullar({22: "U"}, k, 1e9, 0.05, kural, None, 2.0)))
        self.assertIn("Düşen bıçak", " ".join(kesin.kriterler(kural)))



class HaftalikOzetTesti(unittest.TestCase):
    def test_haftada_bir_pazartesi_sabah(self):
        import datetime
        pz = datetime.datetime(2026, 12, 14, 7, 0, tzinfo=datetime.timezone.utc).timestamp()  # pazartesi 10:00 TSİ
        bt = {"coinler": {"BTCUSDT": {"ici": True, "kapanis": 70000.0, "fark_yuzde": 3.5},
                          "ETHUSDT": {"ici": False, "kapanis": 2000.0, "fark_yuzde": -4.0}},
              "agirlik": {"BTCUSDT": 0.5, "ETHUSDT": 0.0}}
        k = {"bas": int((pz - 6 * 86400) * 1000), "son": int((pz - 86400) * 1000), "kur_bas": 40.0, "deger": 1.1,
             "tut": 1.2, "btc": 1.05, "islem": 1}
        g = [{"bitis": pz - 3600, "net": 1.0}, {"bitis": pz - 9 * 86400, "net": -5.0}]
        h = {}
        m = calistir.haftalik_ozet(h, pz, bt, k, g, {}, 40.0)
        self.assertIn("HAFTALIK", m)
        self.assertIn("BTC · Trend sürüyor", m)
        self.assertIn("ETH · Bekle", m)
        self.assertNotIn("AL sinyali", m)  # Haftalık durum yeni bir alım değil
        self.assertIn("₺11.000", m)  # 10.000 TL × 1,1 (kur değişmedi)
        self.assertIn("₺10.500", m)  # yalnız BTC trendi kıyası
        self.assertIn("1 kapandı", m)  # 9 gün önce kapanan sayılmaz
        self.assertIsNone(calistir.haftalik_ozet(h, pz + 900, bt, k, g, {}, 40.0))  # aynı hafta ikinci kez yok
        self.assertIsNone(calistir.haftalik_ozet({}, pz - 2 * 3600, bt, k, g, {}, 40.0))  # 06:00 UTC'den önce
        self.assertIsNone(calistir.haftalik_ozet({}, pz + 86400, bt, k, g, {}, 40.0))  # salı
        self.assertIsNotNone(calistir.haftalik_ozet(h, pz + 7 * 86400, bt, k, g, {}, 40.0))  # sonraki hafta
        self.assertIn("Panel:", calistir.haftalik_ozet({}, pz, None, None, [], {}, None))

    def test_portfoy_mesaji(self):
        p = {"coinler": {"BTCUSDT": {"ici": False, "kapanis": 47000.0, "fark_yuzde": -29.4},
                         "ETHUSDT": {"ici": True, "kapanis": 2100.0, "fark_yuzde": 1.2}},
             "agirlik": {"BTCUSDT": 0.0, "ETHUSDT": 0.5}}
        m = calistir.portfoy_mesaji(p, {"ETHUSDT": True}, None)
        self.assertIn("TREND PORTFÖYÜ", m)
        self.assertIn("ETH · Trend başladı", m)
        self.assertNotIn("AL sinyali", m)
        self.assertIn("2.100,00 USDT", m)
        self.assertNotIn("ETH yarısıyla ETH al", m)
        self.assertIn("BTC · Bekle", m)  # değişmeyen coinin güncel durumu da yazılır
        self.assertIn("Her yönde %0,15 gider", m)
        self.assertNotIn("BTC yarısıyla", m)
        m = calistir.portfoy_mesaji(p, {"BTCUSDT": False}, None)
        self.assertIn("BTC · Trend bitti", m)
        self.assertIn("ETH · Trend sürüyor", m)
        self.assertNotIn("AL sinyali", m)
        self.assertNotIn("elindeki BTC'yi sat", m)


class SatisZamaniTesti(unittest.TestCase):
    def test_tsi_saat_ve_hatirlatma(self):
        import calistir
        # 2026-12-12 16:33:21 UTC = 19:33 TSİ, Cumartesi
        t = 1797093201
        self.assertEqual(calistir.tsi_saat(t), "12.12 Cumartesi 19:33")
        acik = {"A": {"sembol": "AUSDT", "son_satis": t, "giris": 1.0, "stop": 0.9}}
        self.assertEqual(calistir.sat_hatirlatmalari(acik, t - 3 * 3600, None), [])  # henüz erken
        m = calistir.sat_hatirlatmalari(acik, t - 3600, None)
        self.assertEqual(len(m), 1)
        self.assertIn("19:33", m[0])
        self.assertEqual(calistir.sat_hatirlatmalari(acik, t - 1800, None), [])  # bir kez


class AlBildirimTesti(unittest.TestCase):
    def test_yalniz_guclu_al_sirali_ve_12_saat_arali(self):
        import calistir
        h, f = {}, {"AUSDT": 1.5, "BUSDT": 2.0, "CUSDT": 3.0, "DUSDT": 4.0}
        def d(**sk):  # {sembol: (karar, fiyat)}
            return {s + "USDT": (("AL" if v is not None else "BEKLE", 0, 0, v), f[s + "USDT"]) for s, v in sk.items()}
        m = calistir.al_bildirimi(h, d(A=8.0, B=12.0, C=3.0, D=None), 7.0, f, 1000, None, False)
        self.assertIn("KÂĞIT DENEYİ · Güçlü puan (2 coin)", m)
        self.assertNotIn("GÜÇLÜ AL SİNYALİ", m)
        self.assertNotIn("C:", m)  # zayıf AL bildirilmez
        self.assertLess(m.index("B:"), m.index("A:"))  # yüksek skor önce
        self.assertIn("skor 12,0", m)
        self.assertIn("işlem takibi açılmadı", m)
        # hâlâ güçlü AL: tekrar bildirilmez; C güçlüye geçti: bildirilir
        m = calistir.al_bildirimi(h, d(A=8.0, B=12.0, C=9.0), 7.0, f, 1000 + 3600, None)
        self.assertIn("1 coin", m)
        self.assertIn("C:", m)
        # A düştü, 1 saat sonra yeniden güçlü: 4 saat dolmadığı için susturulur; 4 saatten sonra yeniden bildirilir
        calistir.al_bildirimi(h, d(A=2.0), 7.0, f, 1000 + 7200, None)
        self.assertIsNone(calistir.al_bildirimi(h, d(A=8.0), 7.0, f, 1000 + 3 * 3600, None))
        calistir.al_bildirimi(h, d(A=2.0), 7.0, f, 1000 + 4 * 3600, None)
        self.assertIn("A:", calistir.al_bildirimi(h, d(A=8.0), 7.0, f, 1000 + 5 * 3600, None))
        # işlemi açılan coin ayrı mesajla bildirilir; eşik yoksa hiç bildirim yok
        self.assertIsNone(calistir.al_bildirimi({}, d(D=9.0), 7.0, f, 0, None, True, {"DUSDT"}))
        self.assertIsNone(calistir.al_bildirimi({}, d(D=9.0), None, f, 0, None))
        # bildirim ayarı: en güçlü %10 ve gerçekçi beklenti satırı (geri testin hiç görmediği dönemlerden)
        bil = {"esik": 7.0, "pay": 0.10, "hedef_yuzde": 10.0, "vade_saat": 72, "en_fazla_stop": 10.0,
               "sinyal": {"adet": 2900, "hedef_oran": 30.4, "stop_oran": 24.6},
               "rastgele": {"adet": 9000, "hedef_oran": 20.5, "stop_oran": 22.0}}
        m = calistir.al_bildirimi({}, d(B=12.0), 7.0, f, 0, None, False, (), bil)
        self.assertIn("en güçlü %10'u", m)
        self.assertIn("2900 sinyal", m)
        self.assertIn("önce +%10'a ulaşan %30", m)
        self.assertIn("takılan %25", m)
        self.assertIn("ikisi de olmayan %45", m)
        self.assertIn("Rastgele bir coinde: %20 · %22 · %58", m)
        self.assertNotIn("Gerçekçi", calistir.al_bildirimi({}, d(B=12.0), 7.0, f, 0, None, False, (),
                                                            {**bil, "sinyal": None}))


    def test_sakin_coin_etiketi_ve_izleme(self):
        import calistir
        import strateji
        h, f = {}, {"AUSDT": 1.0, "BUSDT": 2.0}
        d = {"AUSDT": (("AL", 0, 0, 9.0), 1.0), "BUSDT": (("AL", 0, 0, 8.0), 2.0)}
        o = {"AUSDT": 0.02, "BUSDT": 0.08}  # başlangıç eşiği 0,0431: A sakin, B değil
        m = calistir.al_bildirimi(h, d, 7.0, f, 1000, None, False, (), None, o.get)
        self.assertIn("A: 1 $ · skor 9,0 · 💤 sakin coin", m)
        self.assertNotIn("skor 8,0 · 💤", m)
        self.assertIn("bildirim engellenmiyor", m)
        k = h["SAKIN"]["kayit"]
        self.assertEqual([(x["s"], x["sakin"]) for x in k], [("AUSDT", True), ("BUSDT", False)])
        strateji.sakin_izle(k, {"AUSDT": 0.89, "BUSDT": 2.21}, 1000 + 3600)
        self.assertEqual([x["sonuc"] for x in k], ["stop", "hedef"])
        kr = strateji.sakin_karne(k)
        self.assertEqual((kr["sakin"]["fark"], kr["diger"]["fark"]), (-100.0, 100.0))
        # oynaklık verilmezse (ya da alınamazsa) etiket yok, kayıt yok
        m = calistir.al_bildirimi({}, d, 7.0, f, 0, None, False, (), None, lambda s: None)
        self.assertNotIn("💤", m)


class VadeliTesti(unittest.TestCase):
    def test_vadeli_duyurusu(self):
        import calistir
        d = {"data": {"catalogs": [{"articles": [
            {"id": 1, "title": "Binance Futures Will Launch USDⓈ-M SOLUSDT and FOOUSDT Perpetual Contract",
             "releaseDate": 1_797_000_000_000},
            {"id": 2, "title": "Binance Will List Foo (FOO)", "releaseDate": 1_797_000_000_000},
            {"id": 3, "title": "Binance Futures Will Launch USDⓈ-M XRPUSDT Perpetual Contract",
             "releaseDate": 1_796_000_000_000}]}]}}
        h = {}
        y = calistir.vadeli_kontrol(h, {"SOL": "SOLUSDT", "XRP": "XRPUSDT"}, 1_797_003_600, lambda u: d)
        self.assertEqual([x["sembol"] for x in y], ["SOLUSDT"])  # listelenen ama izlenmeyen FOO ve eski XRP yok
        self.assertEqual(calistir.vadeli_kontrol(h, {"SOL": "SOLUSDT"}, 1_797_007_200, lambda u: d), [])  # tekrar yok
        m = calistir.vadeli_mesaji(y[0], 25.0, None)
        self.assertIn("VADELİ İŞLEM DUYURUSU: SOL", m)
        self.assertIn("−%6,5", m)
        self.assertIn("sinyal değil", m)
        self.assertEqual(calistir.vadeli_kontrol({}, {}, 0, lambda u: (_ for _ in ()).throw(OSError("yok"))), [])


class DelistTesti(unittest.TestCase):
    def test_duyuru_ayristirma_ve_tekrar_yok(self):
        simdi = 1_800_000_000
        cevap = {"data": {"catalogs": [{"articles": [
            {"id": 1, "title": "Binance Will Delist ABC, XYZ, DOGE on 2027-01-15", "releaseDate": (simdi - 3600) * 1000},
            {"id": 2, "title": "Binance Will Add New Pairs", "releaseDate": (simdi - 3600) * 1000},
            {"id": 3, "title": "Binance Will Delist OLD on 2026-01-01", "releaseDate": (simdi - 30 * 86400) * 1000}]}]}}
        h = {}
        bilinen = {"ABC": "ABCUSDT", "BTC": "BTCUSDT", "OLD": "OLDUSDT"}
        yeni = calistir.delist_kontrol(h, bilinen, simdi, lambda url: cevap)
        self.assertEqual([x["sembol"] for x in yeni], ["ABCUSDT"])  # XYZ izlenmiyor; OLD ilk çalışmada çok eski
        self.assertEqual(calistir.delist_kontrol(h, bilinen, simdi + 900, lambda url: cevap), [])  # aynı duyuru 2. kez yok
        self.assertEqual(len(h["DELIST"]["liste"]), 1)

        def hata(url):
            raise calistir.VeriYok("erişilemedi")
        self.assertEqual(calistir.delist_kontrol(h, bilinen, simdi, hata), [])  # kaynak yoksa sessizce atla


if __name__ == "__main__":
    unittest.main()
