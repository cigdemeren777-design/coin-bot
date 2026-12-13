"""Geri test motorunun testleri (internetsiz, üretilmiş veriyle)."""
import json
import math
import pathlib
import random
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import geritest  # noqa: E402
from botlar import karne, kesin  # noqa: E402
from botlar.ortak import Mum, Sonuc, VeriYok  # noqa: E402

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
            veriler, korku = sahte_veri(12, 2000, tohum=1, momentum=0.6)
            cls._momentum = (veriler, korku) + geritest.noktalari_hesapla(veriler, korku, adim=4, is_parcacigi=2)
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

    def test_fonlama_gecmisi_gelecegi_gostermez(self):
        """Geri testte fonlama botları yalnızca T anına kadar ödenmiş son 4 günün oranlarını görür."""
        from botlar.ortak import _normallestir
        veriler, korku = sahte_veri(2, 800)
        m = veriler["C1USDT"]["1h"]
        veriler["C1USDT"]["fonlama"] = [(m[0].t + i * 8 * SAAT, 0.01 * (i % 5)) for i in range(100)]
        g = geritest.GeriGenel(veriler, korku)
        T = m[600].t + SAAT
        g.an(T)
        f = g.veri("C1USDT").fonlama()
        self.assertTrue(all(T - 4 * GUN <= t < T for t, _ in f))
        self.assertEqual(len(f), 12)
        self.assertRaises(VeriYok, g.veri("C0USDT").fonlama)  # fonlama geçmişi olmayan coin
        self.assertRaises(VeriYok, g.veri("C1USDT").acik_pozisyon)
        # kaynaktan bağımsız birim: saatlik ödenen oran 8 saatlik eşdeğere çevrilir
        self.assertAlmostEqual(_normallestir([(0, 0.0000125), (SAAT, 0.0000125)])[0][1], 0.01)
        self.assertAlmostEqual(_normallestir([(0, 0.0001), (8 * SAAT, 0.0001)])[0][1], 0.01)

    def test_acik_pozisyon_arsivi(self):
        """Günlük arşivden yalnızca saat başı kayıtlar alınır; geri testte bot 78 yalnızca T'den önceki saatleri görür."""
        from botlar import tum_botlar
        gun = "2026-01-02"
        satirlar = ["create_time,symbol,sum_open_interest,sum_open_interest_value,a,b,c,d"]
        for dk in range(0, 24 * 60, 5):
            satirlar.append(f"{gun} {dk // 60:02d}:{dk % 60:02d}:00,XUSDT,10,{1000 + dk},1,1,1,1")
        eski = geritest._zip_csv
        try:
            geritest._zip_csv = lambda url, deneme=3: satirlar
            oi = geritest._oi_gun("XUSDT", gun)
        finally:
            geritest._zip_csv = eski
        self.assertEqual(len(oi), 24)
        self.assertTrue(all(t % SAAT == 0 for t, _ in oi))
        self.assertEqual(oi[1][1], 1060.0)
        veriler, korku = sahte_veri(2, 800)
        m = veriler["C1USDT"]["1h"]
        veriler["C1USDT"]["oi"] = [(x.t, 1e6 * (1 + i / 100)) for i, x in enumerate(m)]
        g = geritest.GeriGenel(veriler, korku)
        T = m[600].t + SAAT
        g.an(T)
        o = g.veri("C1USDT").acik_pozisyon()
        self.assertEqual(len(o), 30)
        self.assertEqual(o[-1][0], m[600].t)  # T anında yayımlanmış son saat başı kaydı
        self.assertTrue(all(t < T for t, _ in o))
        b78 = next(f for no, _, _, f in tum_botlar() if no == 78)
        self.assertIsInstance(b78(g.veri("C1USDT"), {}), Sonuc)
        self.assertRaises(VeriYok, g.veri("C0USDT").acik_pozisyon)

    def test_dokum_gidis_donus(self):
        """Araştırma dökümü okununca aynı ölçümler geri gelir."""
        veriler, korku = sahte_veri(2, 700)
        noktalar = [{"s": "C1USDT", "T": 5 * SAAT, "k": "Uu-x", "r": 1.23456, "c": 10.5, "l": 10.1, "hi": 11.0,
                     "v": 1234.4, "atr": 0.0412345, "b": None, "p24": -2.5, "dip": 1.0, "h": 99999.6}]
        with tempfile.TemporaryDirectory() as d:
            yol = pathlib.Path(d) / "n.json.gz"
            geritest.dokum_yaz(noktalar, [1, 2, 3, 4], veriler, yol)
            geri, nolar, ham = geritest.dokum_oku(yol)
        self.assertEqual(nolar, [1, 2, 3, 4])
        x = geri[0]
        self.assertEqual((x["s"], x["T"], x["k"], x["r"], x["c"], x["b"]), ("C1USDT", 5 * SAAT, "Uu-x", 1.2346, 10.5, None))
        self.assertEqual(len(x["kc"]), len(geritest.CIKISLAR))
        self.assertEqual(len(ham["gunluk"]["C1USDT"]), len(veriler["C1USDT"]["1d"]))

    def test_dokum_xz_parcali_ve_eski_gz(self):
        """Yeni döküm .xz ve sütun düzeninde; parçalara bölünmüşse birleştirilir; eski satır düzenli .gz okunur."""
        import gzip
        noktalar = [{"s": s, "T": t * SAAT, "k": "U.", "r": 0.5, "c": 2.0, "l": 1.9, "hi": 2.1, "v": 10, "atr": 0.01,
                     "b": 1.0, "p24": 0.1, "dip": 0.2, "h": 5, "bt": True, "ct": False}
                    for s, t in (("B", 7), ("A", 9), ("A", 8))]
        with tempfile.TemporaryDirectory() as d:
            yol = pathlib.Path(d) / "noktalar.json.xz"
            geritest.dokum_yaz(noktalar, [1], {}, yol)
            veri = yol.read_bytes()
            self.assertEqual(veri[:6], b"\xfd7zXZ\x00")
            yol.unlink()
            for i in range(3):  # workflow 'split -d' gibi parçalar
                (pathlib.Path(d) / f"noktalar.json.xz.{i:02d}").write_bytes(veri[i * len(veri) // 3:(i + 1) * len(veri) // 3])
            geri, _, _ = geritest.dokum_oku(yol)
            self.assertEqual([(x["s"], x["T"] // SAAT, x["bt"], x["ct"]) for x in geri],
                             [("A", 8, True, False), ("A", 9, True, False), ("B", 7, True, False)])
            eski = pathlib.Path(d) / "eski.json.gz"
            with gzip.open(eski, "wt", encoding="utf-8") as f:
                json.dump({"nolar": [1], "semboller": ["A"], "alanlar": ["s", "T", "r"], "noktalar": [[0, 3, 1.5]]}, f)
            geri, _, _ = geritest.dokum_oku(eski)
            self.assertEqual((geri[0]["s"], geri[0]["T"], geri[0]["r"]), ("A", 3 * SAAT, 1.5))

    def test_fonlama_arsivi_ve_kalan_gunler(self):
        """Aylık arşiv + arşivde olmayan son günler Hyperliquid'den; çakışan kayıt iki kez sayılmaz."""
        import datetime as dt
        eski_ay, eski_hl = geritest._arsiv_ay, geritest.fonlama_gecmisi
        simdi = int(time.time() * 1000)
        bas = simdi - 70 * GUN
        try:
            geritest._arsiv_ay = lambda s, y, a: [(int(dt.datetime(y, a, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
                                                   + i * 8 * SAAT, 0.01) for i in range(10)]
            geritest.fonlama_gecmisi = lambda s, b: [(b - SAAT, 9.9), (b + SAAT, 0.02)]
            f = geritest.fonlama_arsivden("XUSDT", bas)
        finally:
            geritest._arsiv_ay, geritest.fonlama_gecmisi = eski_ay, eski_hl
        t = [x[0] for x in f]
        self.assertEqual(t, sorted(t))
        self.assertTrue(all(x >= bas for x in t))
        self.assertNotIn(9.9, [x[1] for x in f])
        self.assertEqual(f[-1][1], 0.02)

    def test_islem_simulasyonu(self):
        """AL çıkınca al, AL bitince sat; açık işlem varken yeni AL sayılmaz; AL sürerse 24. saatte satılır."""
        kural = {"al": {"secilen": "agirlikli", "esik": 1.0}}
        def n(saat, sk, c, r=0.0, s="A"):
            return {"s": s, "T": saat * SAAT, "sk": sk, "c": c, "r": r}
        # 0-2. saat AL (fiyat 100 → 103), 3. saatte AL bitti (fiyat 105) → +%5, 3 saat
        lst = [n(0, 2, 100), n(1, 2, 101), n(2, 2, 103), n(3, 0, 105), n(4, 0, 90)]
        self.assertEqual([(round(g, 6), sa) for g, _, sa in geritest.islem_simulasyonu(lst, kural)], [(5.0, 3.0)])
        # 30 saat kesintisiz AL: 0. saatte girip 24. saatte (r ile) satar, 25. saatten yeniden girer
        lst = [n(h, 2, 100, r=2.0) for h in range(30)] + [n(30, 0, 100)]
        isl = geritest.islem_simulasyonu(lst, kural)
        self.assertEqual(isl[0], (2.0, 0, 24.0))
        self.assertEqual(isl[1][1], 25 * SAAT)
        self.assertEqual(len(isl), 2)
        # giriş eşiği: yalnızca güçlü skorla girilir
        self.assertEqual(geritest.islem_simulasyonu([n(0, 2, 100), n(1, 0, 100)], kural, 5.0), [])
        # 'sure' çıkışı: AL bitse de 24 saat tutulur; fiyat zarar-durdura inerse orada satılır
        lst = [dict(n(0, 2, 100, r=3.0), dd24=-1.0, atr=0.02)] + [n(h, 0, 100) for h in range(1, 30)]
        self.assertEqual(geritest.islem_simulasyonu(lst, kural, cikis="sure", vade=24), [(3.0, 0, 24)])
        lst[0]["dd24"], lst[5]["l"] = -7.0, 93.0  # zarar-durdur: 3 × %2 = %6 aşağıda (94), 5. saatte
        isl = geritest.islem_simulasyonu(lst, kural, cikis="sure", vade=24)
        self.assertEqual([(round(g, 6), sa) for g, _, sa in isl], [(-6.0, 5.0)])
        self.assertEqual(geritest.islem_simulasyonu(lst, kural, cikis="sure", vade=72), [])  # 72 saatlik veri yok
        lst[0]["bt"] = False  # BTC trend filtresi: BTC ortalamanın altındayken giriş yok
        self.assertEqual(geritest.islem_simulasyonu(lst, kural, cikis="sure", filtre="bt"), [])
        # hedef: 'y8' → fiyat 108'e çıkınca (3. saatte) satılır; aynı saatte stop da görülürse stop sayılır
        lst = [dict(n(0, 2, 100, r=3.0), dd72=-1.0, r72=3.0, atr=0.02)] + [dict(n(h, 0, 100), l=99, hi=101) for h in range(1, 80)]
        lst[3]["hi"] = 109
        isl = geritest.islem_simulasyonu(lst, kural, cikis="sure", vade=72, hedef="y8")
        self.assertEqual([(round(g, 6), sa) for g, _, sa in isl], [(8.0, 3.0)])
        lst[3]["l"], lst[0]["dd72"] = 90, -10.0
        isl = geritest.islem_simulasyonu(lst, kural, cikis="sure", vade=72, hedef="y8")
        self.assertEqual([(round(g, 6), sa) for g, _, sa in isl], [(-6.0, 3.0)])
        lst[3]["l"], lst[3]["hi"], lst[0]["dd72"] = 99, 101, -1.0  # hedefe hiç değmez: 72 saat sonunda r72
        self.assertEqual(geritest.islem_simulasyonu(lst, kural, cikis="sure", vade=72, hedef="y8")[0][0], 3.0)
        o = geritest._islem_ozeti([(1.0, 0, 3), (-0.5, SAAT, 2)])
        self.assertEqual((o["adet"], o["ort_brut"], o["ort_net"]), (2, 0.25, 0.05))

    def test_kesin_sonucu(self):
        def mum(h, lo, c=100):
            return Mum([0, c, h, lo, c, 1, 0, 1, 1, 0.5])
        def sirali(m):
            return [Mum([i*SAAT, x.o, x.h, x.l, x.c, 1, 0, 1, 1, .5]) for i,x in enumerate(m)]
        def sonuc(m):
            s, g = geritest._kesin_sonuc(sirali(m), 0, 100.0, 10.0)
            return s, round(g, 6)
        dolgu = [mum(100, 90)] * 80  # sonuç ancak süre dolacak kadar veri varsa sayılır (erken bitenler kayırılmasın)
        self.assertEqual(sonuc([mum(100, 100)] + [mum(101, 99)] * 5 + [mum(111, 99)] + dolgu), ("HEDEF", 10.0))
        self.assertEqual(sonuc([mum(100, 100)] + [mum(101, 94, 96)] + [mum(111, 99)] + dolgu), ("STOP", -5.0))
        m = [mum(100, 100)] + [mum(101, 99, 102)] * 80
        self.assertEqual(sonuc(m), ("SURE", 2.0))
        self.assertEqual(geritest._kesin_sonuc(m[:30], 0, 100.0, 10.0), (None, None))  # henüz sonuçlanmadı
        # 24 saatlik çıkış: süre 24. saatte dolar
        s24, g24 = geritest._kesin_sonuc(sirali(m), 0, 100.0, 10.0, 1.0, 1.0, 24)
        self.assertEqual((s24, round(g24, 6)), ("SURE", 2.0))
        # izleyen stop (hedef 0): fiyat 130'a çıkınca stop 120'ye taşınır, 119'a inince kârla çıkılır
        iz = [mum(100, 100), mum(110, 99), mum(130, 121), mum(125, 119)] + dolgu
        si, gi = geritest._kesin_sonuc(sirali(iz), 0, 100.0, 10.0, 0, 1.0)
        self.assertEqual((si, round(gi, 6)), ("STOP", 20.0))

    def test_ortak_model_tekrari_saymaz(self):
        """Aynı bilgiyi taşıyan iki bot (hep birlikte görülür): ağırlıklı kural etkiyi iki kez sayar, ortak model
        toplamda bir kez sayar. Etkisiz bot ağırlık almaz. Canlı karar geri testteki skorla aynıdır."""
        rnd = random.Random(7)
        nolar = [1, 2, 3]
        noktalar = []
        for i in range(20000):
            dip = rnd.random() < 0.3
            k = ("D" if dip else ".") + ("D" if dip else ".") + ("u" if rnd.random() < 0.5 else ".")
            p = 0.62 if dip else 0.42
            noktalar.append({"s": "A", "T": i * SAAT, "k": k, "r": 1.0 if rnd.random() < p else -1.0, "atr": 0.0, "h": 0.0,
                             "kc": [(None, None)] * len(geritest.CIKISLAR)})
        tek = geritest.agirlik_hesapla(noktalar, nolar)[2]
        om = geritest.ortak_model(noktalar, nolar)
        fark = (0.62 - 0.42) * 100
        self.assertGreater(tek["1"]["D"] + tek["2"]["D"], 1.6 * fark * 0.7)  # ayrı ayrı: ~iki kat
        toplam = om["agirlik"]["1"]["D"] + om["agirlik"]["2"]["D"]
        self.assertAlmostEqual(toplam, fark * 0.7, delta=4.0)  # ortak: bir kez (taban kaymasıyla birlikte)
        self.assertLess(abs(om["agirlik"].get("3", {}).get("u", 0.0)), 1.5)
        x = noktalar[0]
        model = {"agirlik": tek, "rejim": {"agirlik": {}, "taban": {}}, "ortak": om}
        geritest._hazirla(noktalar, nolar, model)
        kural = geritest.kurallari_ogren(noktalar, nolar, model, "ortak", "esit", hazirla=False)
        self.assertEqual(geritest._anahtar(kural), "sko")
        for x in noktalar[:50]:
            yon = lambda c: "yukari" if c in "Uu" else "asagi"
            g = {no: (Sonuc(True, "", yon(c)) if c in "UD" else Sonuc(False, "", egilim=yon(c)) if c in "ud"
                      else Sonuc(False, "")) for no, c in zip(nolar, x["k"])}
            k = karne.karar(g, kural)
            self.assertEqual(k[3], x["sko"])
            self.assertEqual(k[0], "AL" if x["sko"] >= kural["al"]["esik"] else "BEKLE")
            t, kt = karne.katkilar(g, kural)
            self.assertAlmostEqual(t + sum(c["agirlik"] for c in kt), x["sko"], delta=0.02)

    def test_secim_gurultuye_dayanikli(self):
        """Daha isabetli aday, getirisi eşit oydan yalnızca hata payı içinde düşükse yine seçilir; açıkça düşükse seçilmez."""
        e = {"adet": 1000, "isabet": 45.0, "taban": 47.0, "ort_getiri": 0.115, "ss": 0.2}
        a = {"adet": 900, "isabet": 51.0, "taban": 47.0, "ort_getiri": 0.106, "ss": 0.2}
        self.assertTrue(geritest._daha_iyi_al(a, e))
        self.assertFalse(geritest._daha_iyi_al({**a, "ort_getiri": -0.5}, e))
        self.assertFalse(geritest._daha_iyi_al({**a, "isabet": 44.0}, e))
        # standart hata: aynı 2 günün ölçümleri tek küme sayılır
        liste = [{"T": 0, "r": 1.0}, {"T": 1, "r": 1.0}, {"T": geritest.KUME, "r": -1.0}, {"T": geritest.KUME + 1, "r": -1.0}]
        self.assertAlmostEqual(geritest._standart_hata(liste, lambda x: x["r"]), round(math.sqrt(8) / 4, 3))

    def test_karli_kesin_kurali_yoksa_kapali(self):
        """Hiçbir Kesin AL kuralı hiç görmediği dönemlerde kâr etmediyse canlıda Kesin AL verilmez."""
        d = lambda adet, g: {"adet": adet, "ort_getiri": g}
        self.assertTrue(geritest._kesin_karli(d(100, 0.5), [d(30, 0.4), d(30, 0.9), d(30, -0.2), d(10, 0.1)]))
        self.assertFalse(geritest._kesin_karli(d(100, -0.2), [d(30, 0.4), d(30, 0.9), d(30, -2.0), d(10, 0.1)]))
        self.assertFalse(geritest._kesin_karli(d(100, 0.5), [d(30, 2.5), d(30, -0.1), d(30, -0.2), d(3, 0.1)]))
        self.assertFalse(geritest._kesin_karli(d(10, 1.0), [d(10, 1.0)] * 4))  # çok az sinyal
        kural = {"kesin": {"secilen": "yok"}}
        self.assertEqual(kesin.kosullar({}, ("AL", 20, 0, 50.0), 1e9, 0.05, kural), [kesin.KARLI_KURAL_YOK])
        self.assertIn("verilmiyor", kesin.kriterler(kural)[0])

    def test_kesin_sinyali_tekrar_sayilmaz(self):
        """Canlıdaki gibi: bir coinde açık Kesin AL varken (72 saat) her saat yeni sinyal sayılmaz."""
        nk = len(geritest.CIKISLAR)
        noktalar = [{"s": s, "T": t * SAAT, "kc": [("HEDEF", 1.0)] * nk} for t in range(0, 100) for s in ("A", "B")]
        noktalar.sort(key=lambda x: (x["T"], x["s"]))
        eski = geritest._kesin_mi
        geritest._kesin_mi = lambda x, kural, nolar: x["s"] == "A" or x["T"] >= 50 * SAAT
        try:
            sonuc = geritest._kesin_sonuclari(noktalar, {"kesin": {}}, [])
        finally:
            geritest._kesin_mi = eski
        self.assertEqual([t // SAAT for _, _, t in sonuc], [0, 50, 72])  # A: 0 ve 72. saat, B: 50. saat

    def test_gizli_sinyali_bulur(self):
        veriler, korku, noktalar, nolar = self.momentum_noktalari()
        with tempfile.TemporaryDirectory() as d:
            yol = pathlib.Path(d) / "geritest.json"
            geritest.calistir(veriler, korku, cikti=yol, hazir=([dict(x) for x in noktalar], nolar))
            r = json.loads(yol.read_text(encoding="utf-8"))
        b = r["botlar"]
        self.assertGreater(r["donem"]["nokta"], 4000)
        # işlem simülasyonu alanları: trend durumları, 24/72 saatlik getiri ve en derin düşüş
        x = noktalar[len(noktalar) // 2]
        self.assertIn(x["bt"], (True, False))
        self.assertLessEqual(x["dd24"], x["r"] + 1e-9)
        self.assertLessEqual(x["dd72"], x["dd24"] + 1e-9)
        self.assertFalse(b["52"]["test"])  # emir defteri geçmişi yok
        self.assertIn(51, r["test_edilemeyen"])
        # Momentum piyasasında trend botları işe yarar, ortalamaya dönüş botları ters çıkar
        self.assertEqual(b["5"]["hukum"], "ise_yariyor")
        self.assertEqual(b["74"]["hukum"], "ise_yariyor")
        self.assertEqual(b["22"]["hukum"], "ters")
        self.assertGreater(r["kural"]["agirlik"]["5"]["U"], 0)
        self.assertLess(r["kural"]["agirlik"]["22"]["U"], 0)  # "aşırı satım → yükseliş" dediğinde fiyat düşmüş
        for ad in ("al", "kesin"):
            self.assertEqual(r["kural"][ad].get("aday", r["kural"][ad]["secilen"]), r["karsilastirma"][ad]["secilen"])
            self.assertIsInstance(r["kural"][ad]["esik"], float)
        self.assertIn(r["kural"]["kesin"]["secilen"], ("esit", "agirlikli", "yok"))  # canlı kesin.kosullar'ın anladığı
        self.assertEqual(r["kural"]["kesin"].get("teyit", False), r["karsilastirma"]["kesin"]["secilen"] in ("teyitli", "genis"))
        sd = r["karsilastirma"]["skor_dilimleri"]  # AL kararları skora göre 10 dilim, skor sırasıyla
        self.assertEqual(len(sd), 10)
        self.assertEqual([x["skor_alt"] for x in sd], sorted(x["skor_alt"] for x in sd))
        al = r["karsilastirma"]["al"]
        self.assertGreater(al["esit"]["isabet"], al["esit"]["taban"])  # gizli sinyal gerçekten kazandırıyor
        # Dönem dönem sınav: geçmiş başarıya göre ağırlıklandırma her dönemde eşit oydan iyi çıkmalı ve seçilmeli
        self.assertIn(al["secilen"], geritest.ADAYLAR)
        self.assertGreaterEqual(al["kazanma"]["agirlikli"], 3)
        self.assertEqual(r["donem"]["kat"], geritest.KAT)
        self.assertEqual(sum(k["nokta"] for k in r["katlar"]), r["donem"]["sinama_nokta"])
        for k1, k2 in zip(r["katlar"], r["katlar"][1:]):
            self.assertLessEqual(k1["bit"], k2["bas"])        # dönemler sırayla, üst üste binmeden
            self.assertGreater(k2["egitim"], k1["egitim"])    # her dönemde öğrenme verisi büyür
        self.assertLess(r["katlar"][0]["egitim"] + sum(k["nokta"] for k in r["katlar"]), r["donem"]["nokta"] + 1)
        # Trend botu dönemlerin çoğunda aynı yönde çalışmış olmalı (tutarlılık)
        t = b["5"]["tutarlilik"]
        self.assertGreaterEqual(t[0] * 4, t[1] * 3)
        self.assertEqual(len(b["5"]["kodlar"]["U"]["donem"]), geritest.KAT)
        self.assertTrue(set(r["rejim"]) <= {"yukari", "asagi", "yok"})
        # Yön söylemeyen dikkat botları kendi işlerine göre (sonrasında fiyat çok oynadı mı) ölçülür
        yonsuz = [no for no in ("33", "34", "35", "40", "47", "48") if "!" in b[no].get("kodlar", {})]
        self.assertTrue(yonsuz)
        for no in yonsuz:
            self.assertGreater(b[no]["kodlar"]["!"]["oran"], 0)
            self.assertIn(b[no]["hukum"], ("ise_yariyor", "ters", "etkisiz", "az_veri"))
        k = r["karsilastirma"]["kesin"]
        for c in k["agirlikli"]["cikislar"]:  # her dönemde çıkış o döneme kadarki veriyle seçildi
            self.assertIn(tuple(c[:3]), geritest.CIKISLAR)
            self.assertIn(c[3], geritest.BTC_FILTRELER)
        kk = r["kural"]["kesin"]
        self.assertIn((kk["hedef_atr"], kk["stop_atr"], kk.get("vade_saat", 72)), geritest.CIKISLAR)
        ka = k["agirlikli"]
        if ka["adet"]:  # sinyal çıkan gün sayısı ve kârla kapananların oranı da raporlanır
            self.assertTrue(1 <= ka["gun"] <= ka["adet"])
            self.assertTrue(0 <= ka["kazanan"] <= 100)

    def test_donem_sinavi_gelecegi_kullanmaz(self):
        """Bir dönemin kararları yalnızca ondan önceki veriyle öğrenilir: sonraki dönemlerin sonuçları değişse de
        önceki dönemlerin kararları ve sonuçları aynı kalmalı."""
        _, _, noktalar, nolar = self.momentum_noktalari()
        d1 = geritest.ileri_dogrulama([dict(x) for x in noktalar], nolar)
        bas, _ = geritest.donemler(noktalar)[1]
        ters = [dict(x, r=-x["r"]) if x["T"] >= bas else dict(x) for x in noktalar]  # 2. dönemden sonrası tersine
        d2 = geritest.ileri_dogrulama(ters, nolar)
        self.assertEqual(d1["katlar"][0]["al"], d2["katlar"][0]["al"])
        self.assertEqual(d1["katlar"][0]["egitim"], d2["katlar"][0]["egitim"])
        self.assertEqual({c: x["adet"] for c, x in d1["katlar"][1]["al"].items()},  # kararlar aynı, sonuç farklı
                         {c: x["adet"] for c, x in d2["katlar"][1]["al"].items()})
        self.assertNotEqual(d1["katlar"][1]["al"]["esit"]["isabet"], d2["katlar"][1]["al"]["esit"]["isabet"])
        # kıyas (rastgele alım) raporlanır ama işlem kuralı olarak seçilemez
        self.assertIn("rastgele72", d1["islem"])
        self.assertIn("rastgele72", d1["katlar"][0]["islem"])
        self.assertNotEqual(d1["islem"]["secilen"], "rastgele72")
        self.assertGreaterEqual(d1["islem"]["rastgele72"]["adet"], max(d1["islem"][a]["adet"] for a in geritest.ISLEM_ADAYLARI
                                                                        if geritest.ISLEM_ADAYLARI[a]["vade"] == 72))
        # Telegram güçlü AL bildirimi için olasılık: sinyal ve rastgele giriş, dönem dönem ve birleşik
        for ad in ("sinyal", "rastgele"):
            self.assertIn("hedef_oran", d1["bildirim"][ad])
            self.assertIn(ad, d1["katlar"][0]["bildirim"])

    def test_hedef_olasiligi(self):
        """Önce hedef mi önce stop mu: saat saat yürür, aynı saatte ikisi varsa stop; sonucu belli olana kadar aynı
        coinde yeni sinyal sayılmaz; sonrasında yeterli verisi olmayan sinyal sayılmaz."""
        S = geritest.SAAT
        kural = {"al": {"secilen": "agirlikli", "esik": 1.0}}
        def seri(sembol, fiyatlar, sk):  # fiyatlar: [(kapanış, en yüksek, en düşük)]
            return [{"s": sembol, "T": i * S, "c": c, "hi": h, "l": l, "atr": 0.02, "sk": sk[i] if i < len(sk) else 0.0,
                     "r72": 0.0 if i + 72 < len(fiyatlar) else None} for i, (c, h, l) in enumerate(fiyatlar)]
        duz = [(100, 100, 100)] * 80
        hedef = duz[:5] + [(108, 111, 107)] + duz[6:]           # 5. saatte +%11: hedef
        stop = duz[:5] + [(95, 96, 93)] + duz[6:]               # 5. saatte −%7 (stop 3×%2 = %6): stop
        ikisi = duz[:5] + [(100, 112, 93)] + duz[6:]            # aynı saatte ikisi: stop sayılır
        sk = [5.0, 5.0, 5.0, 0.0, 0.0, 0.0, 0.0, 5.0]           # 0-2. saat sinyal (tek sayılır), 7. saat yeni sinyal
        n = geritest.hedef_olasiligi(seri("A", hedef, sk) + seri("B", stop, sk[:1]) + seri("C", ikisi, sk[:1])
                                     + seri("D", duz, sk[:1]), kural, 3.0)
        self.assertEqual(n, {"adet": 5, "hedef": 1, "stop": 2})  # A: hedef + 7. saatteki yeni sinyal (sonuçsuz)
        self.assertEqual(geritest.hedef_olasiligi(seri("A", hedef, sk), kural, 6.0)["adet"], 0)  # eşiğin altı
        self.assertEqual(geritest._olasilik_orani(n), {"adet": 5, "hedef_oran": 20.0, "stop_oran": 40.0})
        # vade içinde veri boşluğu olan ve sonucu görülmemiş sinyal (yolu yarım) sayılmaz; boşluktan önce
        # hedefe ulaşmışsa sayılır
        bosluklu = [x for x in seri("E", duz, sk[:1]) if x["T"] != 30 * S]
        self.assertEqual(geritest.hedef_olasiligi(bosluklu, kural, 3.0)["adet"], 0)
        bosluklu = [x for x in seri("E", hedef, sk[:1]) if x["T"] != 30 * S]
        self.assertEqual(geritest.hedef_olasiligi(bosluklu, kural, 3.0), {"adet": 1, "hedef": 1, "stop": 0})

    def test_rejime_gore_agirlik(self):
        """Bir bot boğa piyasasında doğru, ayıda ters çalışıyorsa: genel ağırlığı ~0 olur ama rejimli kural bunu
        yakalar; canlı karar fonksiyonu geri testteki skorun aynısını hesaplar."""
        rnd = random.Random(3)
        nolar, noktalar = [5, 73], []
        for g in range(80):
            rejim = "u" if g < 40 else "d"  # bot 73'ün görüşü: ilk 40 gün boğa, sonra ayı
            for c in range(20):
                sinyal = rnd.random() < 0.3
                p = (0.8 if rejim == "u" else 0.2) if sinyal else 0.5
                noktalar.append({"s": f"C{c}", "T": g * GUN + c, "k": ("U" if sinyal else ".") + rejim,
                                 "r": 1.0 if rnd.random() < p else -1.0, "kc": [(None, None)] * 4,
                                 "h": 1e9, "atr": 0.05})
        model = geritest.model_ogren(noktalar, nolar)
        self.assertNotIn("5", model["agirlik"])  # tüm dönemde ortalamada etkisiz görünür
        self.assertGreater(model["rejim"]["agirlik"]["yukari"]["5"]["U"], 10)
        self.assertLess(model["rejim"]["agirlik"]["asagi"]["5"]["U"], -10)
        self.assertGreater(model["rejim"]["taban"]["yukari"], 0)  # boğada genel olarak daha çok yükselmiş
        kural = geritest.kurallari_ogren(noktalar, nolar, model, "rejimli", "esit")
        boga = {5: Sonuc(True, "", "yukari"), 73: Sonuc(False, "", egilim="yukari")}
        ayi = {5: Sonuc(True, "", "yukari"), 73: Sonuc(False, "", egilim="asagi")}
        self.assertEqual(karne.karar(boga, kural)[0], "AL")
        self.assertEqual(karne.karar(ayi, kural)[0], "BEKLE")
        x = next(x for x in noktalar if x["k"] == "Uu")
        self.assertEqual(karne.karar(boga, kural)[3], x["skr"])
        x = next(x for x in noktalar if x["k"] == "Ud")
        self.assertEqual(karne.karar(ayi, kural)[3], x["skr"])
        self.assertEqual(karne.karar({5: boga[5]}, kural)[3], 0.0)  # rejim bilinmiyorsa genel ağırlıklar
        self.assertTrue(karne.agirlikli_mi(kural))

    def test_sinyalsiz_piyasada_az_yanilir(self):
        """Saf rastgele piyasada bot 'işe yarıyor' sanılmamalı (yanlış pozitifler sınırlı)."""
        veriler, korku = sahte_veri(12, 1300, tohum=5, momentum=0.0)
        noktalar, nolar = geritest.noktalari_hesapla(veriler, korku, adim=4, is_parcacigi=2)
        _, ist, agirlik = geritest.agirlik_hesapla(noktalar, nolar)
        test_edilen = sum(1 for d in ist.values() for s in d.values() if s["n"] >= geritest.EN_AZ_N)
        self.assertLessEqual(sum(len(x) for x in agirlik.values()), max(3, test_edilen // 10))

    def test_kurallar_ayni_sinyal_sikligi(self):
        """Ağırlıklı kuralın eşiği, eşit kuralla aynı sayıda AL üretecek şekilde seçilir (adil karşılaştırma)."""
        _, _, noktalar, nolar = self.momentum_noktalari()
        model = geritest.model_ogren(noktalar, nolar)
        agirlik = model["agirlik"]
        kural = geritest.kurallari_ogren(noktalar, nolar, model)
        esit = sum(1 for x in noktalar if karne.esit_al(x["y"], x["a"]))
        agir = sum(1 for x in noktalar if x["sk"] >= kural["al"]["esik"])
        self.assertLess(abs(esit - agir), 0.1 * esit + 5)
        # Canlı karar fonksiyonu geri testteki skorla aynı sonucu verir
        x = max(noktalar, key=lambda x: x["sk"])
        sonuclar = {}
        for no, c in zip(nolar, x["k"]):
            if c in "UuDd":
                yon = "yukari" if c in "Uu" else "asagi"
                sonuclar[no] = Sonuc(True, "", yon) if c.isupper() else Sonuc(False, "", egilim=yon)
        self.assertEqual(round(karne.skor(sonuclar, agirlik), 2), x["sk"])
        self.assertEqual(karne.esit_puan({n: s for n, s in sonuclar.items() if n not in (61, 62, 63, 64)}),
                         (x["y"], x["a"]))
        kd = geritest.kodlar_sozlugu(x, nolar)
        self.assertEqual(kesin.kosullar(kd, ("BEKLE", 0, 0, None), 1e9, 0.05), ["karar AL değil",
                         *kesin.kosullar(kd, ("AL", 0, 0, None), 1e9, 0.05)])


class DelistArsivTesti(unittest.TestCase):
    """Hayatta kalma yanlılığı düzeltmesi: arşiv ayrıştırma ve delist coinlerinin eski verisinin gösterilmemesi."""

    def test_arsiv_satiri(self):
        ms = geritest.arsiv_satiri("1704067200000,1.0,2.0,0.5,1.5,100,1704070799999,150.5,42,60,90,0")
        self.assertEqual((ms.t, ms.o, ms.h, ms.l, ms.c, ms.qv, ms.n), (1704067200000, 1.0, 2.0, 0.5, 1.5, 150.5, 42))
        us = geritest.arsiv_satiri("1735689600000000,1,1,1,1,1,1735693199999999,1,1,1,1,0")  # 2025+: mikrosaniye
        self.assertEqual(us.t, 1735689600000)
        self.assertIsNone(geritest.arsiv_satiri("open_time,open,high,low,close,volume,close_time,qv,n,tb,tq,i"))

    def test_s3_liste_sayfali(self):
        sayfalar = [
            b'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><Prefix>data/x/</Prefix>'
            b'<IsTruncated>true</IsTruncated><NextMarker>data/x/BBBUSDT/</NextMarker>'
            b'<CommonPrefixes><Prefix>data/x/AAAUSDT/</Prefix></CommonPrefixes>'
            b'<CommonPrefixes><Prefix>data/x/BBBUSDT/</Prefix></CommonPrefixes></ListBucketResult>',
            b'<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/"><Prefix>data/x/</Prefix>'
            b'<IsTruncated>false</IsTruncated><Contents><Key>data/x/A-1h-2024-03.zip</Key></Contents>'
            b'<CommonPrefixes><Prefix>data/x/CCCUSDT/</Prefix></CommonPrefixes></ListBucketResult>']
        istekler = []

        class Cevap:
            def __init__(self, b):
                self.b = b

            def read(self):
                return self.b

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def sahte(req, timeout=None):
            istekler.append(req.full_url)
            return Cevap(sayfalar[len(istekler) - 1])
        eski = geritest.urllib.request.urlopen
        geritest.urllib.request.urlopen = sahte
        try:
            k, d = geritest._s3_liste("data/x/")
        finally:
            geritest.urllib.request.urlopen = eski
        self.assertEqual(k, ["data/x/AAAUSDT/", "data/x/BBBUSDT/", "data/x/CCCUSDT/"])
        self.assertEqual(d, ["data/x/A-1h-2024-03.zip"])
        self.assertIn("marker=data%2Fx%2FBBBUSDT%2F", istekler[1])

    def test_delist_coininin_eski_verisi_gorunmez(self):
        v = sahte_veri(coin=3, saat=1200)[0]
        s = [x for x in v if x != "BTCUSDT"][0]
        v[s]["1h"] = v[s]["1h"][:800]  # 800. saatten sonra işlem görmüyor (delist)
        g = geritest.GeriGenel(v, [])
        t_son = v[s]["1h"][-1].t
        g.an(t_son + geritest.SAAT)
        self.assertEqual(len(g.veri(s).mumlar("1h")), 500)
        self.assertIn(s, g.goreli())
        g.an(t_son + 10 * geritest.SAAT)
        with self.assertRaises(VeriYok):
            g.veri(s).mumlar("1h")
        self.assertNotIn(s, g.goreli())


if __name__ == "__main__":
    unittest.main()
