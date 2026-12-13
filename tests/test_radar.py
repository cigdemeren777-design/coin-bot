"""Kapanış zamanı, bilgi sınırı, net ücretler, veri sağlığı ve iki ayrı kâğıt defteri."""
import datetime
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

import calistir
import geritest
import strateji
from botlar import islem, karne, ortak, radar
from botlar.ortak import Mum, VeriYok
from botlar.radar import SAAT, GUN, PARITELER

AN = 20000*GUN


def mum(son, c=100., adim=SAAT, l=98., h=102., o=100., q=1e6):
    return Mum([(son-adim)*1000, o, max(c, o, h), min(c, o, l), c, 1, son*1000-1, q, 1, .5])


def gunler(son=AN, c=101., once=100.):
    return [mum(son-i*GUN, once, GUN) for i in range(80, 0, -1)] + [mum(son, c, GUN)]


class Piyasa:
    def __init__(self):
        self.d = {"1d": gunler(), "1h": [mum(AN-i*SAAT) for i in range(200, -1, -1)], "15m": []}
        self.veri_sayisi = 0

    def veri(self, s):
        self.veri_sayisi += 1
        return self

    def mumlar(self, a):
        if self.d.get(a) is None:
            raise VeriYok(a)
        return self.d[a]


class TrendTesti(unittest.TestCase):
    def test_acik_mum_yok_sonraki_esik(self):
        m = gunler()
        m.append(mum(AN+GUN, 5, GUN))
        x = radar.gunluk_karar(m, AN)
        self.assertEqual(x["durum"], "giris")
        self.assertEqual(x["kapanis"], 101.)
        self.assertAlmostEqual(x["esik"], (48*100 + 101)/49)
        self.assertEqual(x["sonraki_sn"], AN+GUN)
        self.assertEqual(radar.gunluk_karar(gunler(c=100.), AN)["durum"], "bekle")

    def test_gun_bos_olunca_sinyal_yok(self):
        m = gunler()
        del m[-25]
        self.assertIsNone(radar.gunluk_karar(m, AN))
        self.assertIsNone(radar.gunluk_karar(gunler()[-50:], AN))
        self.assertIsNone(radar.gunluk_karar(gunler(), AN+GUN))
        h = {}
        self.assertFalse(radar.gunluk(h, {"BTCUSDT": gunler()}, AN)["gecerli"])
        self.assertEqual(h, {})

    def test_iki_bacak_gecikme_maliyet_tekrar(self):
        h = {}
        d = {s: gunler() for s in PARITELER}
        ilk = radar.gunluk(h, d, AN+5200)
        self.assertEqual(ilk["karne"]["nakit"], 100)
        self.assertEqual(h["M1"]["acik"], {})
        for s in PARITELER:
            d[s].append(mum(AN+GUN, 90., GUN))
        ertesi = radar.gunluk(h, d, AN+GUN+100)
        self.assertEqual(ertesi["karne"]["nakit"], 0.)
        self.assertEqual(ertesi["coin"]["BTCUSDT"]["pozisyon"]["giris"], 90)
        self.assertEqual(ertesi["coin"]["ETHUSDT"]["plan"], "cikis")
        self.assertAlmostEqual(ertesi["karne"]["net"], radar.net(90, 90), places=4)
        self.assertEqual(ertesi, radar.gunluk(h, d, AN+GUN+120))
        for s in PARITELER:
            d[s].append(mum(AN+2*GUN, 99., GUN))
        son = radar.gunluk(h, d, AN+2*GUN)
        self.assertEqual(son["karne"]["adet"], 2)
        self.assertAlmostEqual(son["karne"]["net"], 100*(1.1*.9985/1.0015-1), places=4)

    def test_tarama_atlandi_yapay_ara_islem_yok(self):
        h = {}
        d = {s: gunler(c=90.) for s in PARITELER}
        radar.gunluk(h, d, AN)
        for s in PARITELER:
            d[s].extend([mum(AN+GUN, 180., GUN), mum(AN+2*GUN, 90., GUN)])
        x = radar.gunluk(h, d, AN+2*GUN)
        self.assertEqual(x["karne"]["atlanan"], 1)
        self.assertEqual(x["karne"]["adet"], 0)
        self.assertEqual(x["karne"]["net"], 0)
        self.assertFalse(x["kisa_al"])


    def test_telegram_ayni_gunde_tek_gecis_ve_kayip_gun(self):
        h = {"TREND": {s: {"ici": False, "kapanis_sn": AN-GUN} for s in PARITELER}}
        d = {"BTCUSDT": gunler(c=101.), "ETHUSDT": gunler(c=90.)}
        r = radar.gunluk({}, d, AN)
        pf = strateji.trend_portfoy(d)
        degisen = calistir.trend_gecisleri(h, pf, r, "ilk")
        self.assertEqual(degisen, {"BTCUSDT": True})
        mesaj = calistir.portfoy_mesaji(pf, degisen, 30., AN)
        self.assertIn("BTC · Trend başladı", mesaj)
        self.assertIn("ETH · Bekle", mesaj)
        self.assertIn(calistir.tsi_saat(AN+GUN), mesaj)
        self.assertEqual(calistir.trend_gecisleri(h, pf, r, "ikinci"), {})
        # Dünkü geçiş, kesinti sonrası yeni bir AL olarak duyurulmaz.
        d["ETHUSDT"] += [mum(AN+GUN, 120, GUN), mum(AN+2*GUN, 125, GUN)]
        d["BTCUSDT"] += [mum(AN+GUN, 90, GUN), mum(AN+2*GUN, 105, GUN)]
        pf = strateji.trend_portfoy(d)
        r = radar.gunluk({}, d, AN+2*GUN)
        self.assertEqual(calistir.trend_gecisleri(h, pf, r, "son"), {"BTCUSDT": True})
        self.assertEqual(r["coin"]["ETHUSDT"]["durum"], "tut")
        self.assertTrue(h["TREND"]["ETHUSDT"]["ici"])
        self.assertEqual(calistir.trend_gecisleri({}, pf, r, "kurulum"), {})

    def test_telegram_eksik_kapanis_ve_haftalik_ayrim(self):
        t = datetime.datetime(2026, 12, 14, 7, tzinfo=datetime.timezone.utc).timestamp()
        d = {s: gunler() for s in PARITELER}
        pf = strateji.trend_portfoy(d)
        r = radar.gunluk({}, d, AN)
        rapor = calistir.haftalik_ozet({}, t, pf, None, [], {}, None, r)
        self.assertIn("net %+0,00 (USDT)", rapor)
        self.assertNotIn("AL sinyali", rapor)
        r["gecerli"] = False
        h = {}
        self.assertEqual(calistir.trend_gecisleri(h, pf, r, "son"), {})
        self.assertEqual(h, {})
        rapor = calistir.haftalik_ozet(h, t, pf, None, [], {}, None, r)
        self.assertIn("bekleniyor", rapor)
        self.assertNotIn("Trend sürüyor", rapor)


class SaatTesti(unittest.TestCase):
    @patch("botlar.ortak.binance")
    def test_yeni_coin_yalniz_grafik_acik_mum_ayiklanir(self, cek):
        g = ortak.Genel()
        g.kesit_ms = AN * 1000 + 6000
        v = g.veri("YENIUSDT")

        def yanit(yol):
            adim, n = (GUN, 2) if "interval=1d" in yol else (SAAT, 53)
            return [[(AN-i*adim)*1000, 10, 12, 8, 11 if i else 12, 100,
                     (AN-(i-1)*adim)*1000-1, 1000, 1, 50] for i in range(n, -1, -1)]
        cek.side_effect = yanit
        with self.assertRaises(VeriYok):
            v.mumlar("1h")
        d = radar.fiyat_grafigi(v, AN+6)
        self.assertEqual([len(d["1d"]), len(d["1h"])], [2, 53])
        for aralik in ("1h", "1d"):
            self.assertEqual(d[aralik][-1], [AN, 10, 12, 8, 11, 1000])
            with self.assertRaises(VeriYok):
                v.mumlar(aralik)
        self.assertEqual(cek.call_count, 2)
        self.assertEqual(radar.deney({}, g, AN, {"YENIUSDT": 20}, 2)["yon24"]["P1"]["acik"], 0)

    @patch("botlar.ortak.binance")
    def test_yeni_coin_bozuk_ve_bayat_grafik_reddi(self, cek):
        g = ortak.Genel()
        g.kesit_ms = AN * 1000
        cek.side_effect = [[[(AN-GUN)*1000, 1, 3, 2, 3, 1, AN*1000-1, 100, 1, .5]],
                           [[(AN-2*SAAT)*1000, 2, 3, 1, 2, 1, (AN-SAAT)*1000-1, 100, 1, .5]]]
        self.assertEqual(radar.fiyat_grafigi(g.veri("YENIUSDT"), AN), {})

    def test_aday_sinyal_mumu_ve_yeni_coin(self):
        m = Piyasa().d["1h"]
        m[-1] = mum(AN, l=96., q=2e6)
        self.assertTrue(radar.aday(m, gunler(), AN, 5., 5.)["h1"])
        self.assertIsNone(radar.aday(m[-168:], gunler(), AN, 5., 5.))
        self.assertIsNone(radar.aday(m, gunler(), AN, 4.99, 5.))
        self.assertIsNone(radar.aday(m, gunler(), AN, 10, None))
        m[-1] = mum(AN, l=20., q=2e6)
        self.assertIsNone(radar.aday(m, gunler(), AN, 5., 5.))

    def test_yon_24_gecikme_masraf_ve_iki_kosul(self):
        x = {"an": AN, "karar_fiyat": 100.}
        m = {AN+i*SAAT: mum(AN+i*SAAT, c=102.) for i in range(1,26)}
        bit = AN+25*SAAT
        self.assertIsNone(radar.yon_izle(x, m, bit-1))
        m[bit] = mum(bit, c=102.25)
        r = radar.yon_izle(x, m, bit)
        self.assertTrue(r["yukari"])
        self.assertLess(r["net"], 0.)
        self.assertFalse(r["dogru"])
        m[bit] = mum(bit, c=106.)
        m[bit+SAAT] = mum(bit+SAAT, c=1.)
        self.assertTrue(radar.yon_izle(x, m, bit+10*SAAT)["dogru"])
        m[bit-SAAT] = mum(bit-SAAT, c=99.)
        self.assertFalse(radar.yon_izle(x, m, bit)["dogru"])
        del m[AN+3*SAAT]
        self.assertIsNone(radar.yon_izle(x, m, bit))

    def test_yon_eksik_silmez_72_saatten_ayri(self):
        g, h = Piyasa(), {}
        g.d["1h"][-1] = mum(AN, l=97., q=2e6)
        radar.deney(h, g, AN, {"X": 10.}, 9.)
        g.d["1h"].extend(mum(AN+i*SAAT, c=105. if i>=24 else 100.) for i in range(1,26) if i!=7)
        r = radar.deney(h, g, AN+25*SAAT, {}, None)
        self.assertEqual(r["yon24"]["P2"]["belirsiz"], 1)
        self.assertEqual(r["yon24"]["P2"]["isabet"], 0.)
        g.d["1h"].insert(-18, mum(AN+7*SAAT))
        for t in [AN+26*SAAT, AN+27*SAAT]:
            r = radar.deney(h, g, t, {}, None)
            self.assertEqual(r["yon24"]["P2"]["dogru"], 1)
            self.assertEqual(r["yon24"]["P1"]["toplam"], 1)
            self.assertEqual(r["kurallar"]["H0"]["n"], 0)
            self.assertFalse(r["otomatik_terfi"])

    def test_ileri_gun_agirligi_giris_saatinden(self):
        # Aynı gün açılan üç kazanç bir gün, ertesi günkü tek kayıp da bir gün.
        biten = [{"an": AN+i*SAAT, "net": 4.} for i in range(3)]
        biten.append({"an": AN+23*SAAT, "net": -8.})
        d = dict(sonuclar=biten, acik={}, bas=AN, eksik=0)
        sonuc = radar.deney_ozeti(d, AN+4*GUN)
        self.assertEqual(sonuc["giris_gun"], 2)
        self.assertEqual(sonuc["gun_ort"], -2.)
        self.assertEqual(sonuc["ort"], 1.)
        self.assertEqual(sonuc["karli"], 3)

    def test_ileri_bos_ve_tekrar_tarama_saat_sayilmaz(self):
        h = {}
        for x in ({}, {"X": None}, {"X": float("nan")}):
            r = radar.deney(h, None, AN, x, 8)
            self.assertFalse(r["aktif"])
            self.assertIsNone(r["kurallar"]["H1"]["bas"])
        for t in (AN, AN+300, AN+5*SAAT, AN+5*SAAT):
            r = radar.deney(h, None, t, {"X": -1.}, 8)
        self.assertEqual(r["kurallar"]["H0"]["gozlenen_saat"], 2)
        self.assertIsNone(r["kurallar"]["H0"]["gun_ort"])
        self.assertFalse(r["otomatik_terfi"])

    def test_ileri_defter_gecikme_ve_son_saat(self):
        g = Piyasa()
        g.d["1h"][-1] = mum(AN, l=97., q=2e6)
        h = {}
        for t in (AN+30, AN+120):
            d = radar.deney(h, g, t, {"X": 11.}, 10)
            self.assertEqual(d["kurallar"]["H1"]["acik"], 1)
        g.d["1h"].append(mum(AN+SAAT, l=4., c=100.))
        radar.deney(h, g, AN+SAAT, {}, None)
        self.assertEqual(h["ileri"]["H0"]["acik"]["X"]["giris"], 100.)
        g.d["1h"].extend(mum(AN+h*SAAT) for h in range(2, 73))
        g.d["1h"].append(mum(AN+73*SAAT, o=80., l=78.))
        # Açık mum henüz gerçekleşmedi. Bir tarama sonra son saat stopu tanınır.
        self.assertEqual(radar.deney(h, g, AN+72*SAAT, {}, None)["kurallar"]["H0"]["n"], 0)
        radar.deney(h, g, AN+75*SAAT, {}, None)
        for ad in ("H0", "H1"):
            x = h["ileri"][ad]["sonuclar"][0]
            self.assertEqual(x["neden"], "stop")
            self.assertEqual(x["son"], AN+73*SAAT)
            self.assertAlmostEqual(x["net"], radar.net(100., 80.), places=4)
            self.assertEqual(len(h["ileri"][ad]["acik"]), 0)

    def test_kayip_yol_vade_sonrasi_yok(self):
        x = {"an": AN, "risk": .1}
        m = {AN+i*SAAT: mum(AN+i*SAAT) for i in range(1,75) if i != 15}
        m[AN+74*SAAT] = mum(AN+74*SAAT, c=1.)
        self.assertIsNone(radar.izle(x, m, AN+76*SAAT))
        m[AN+15*SAAT] = mum(AN+15*SAAT)
        self.assertEqual(radar.izle(x, m, AN+76*SAAT)["cikis"], 100.)

    def test_yirmidort_saat_karne_geciken_tarama(self):
        piyasa = Piyasa()
        piyasa.d["15m"] = [mum(AN, 95., 900), mum(AN+900, 110., 900)]
        k = [dict(sembol="X", zaman=AN-GUN+1, karar="AL", fiyat=100.)]
        karne.degerlendir(k, {"X": 130.}, AN+4*SAAT, radar.vade_okuyucu(piyasa, AN+4*SAAT))
        self.assertFalse(k[0]["sonuc"])
        self.assertEqual(k[0]["bitis_fiyat"], 95)
        self.assertEqual(k[0]["olcum_sn"], AN)

    def test_kural_bayat_gelecek_inf(self):
        for fark, ok in ((0, True), (47, True), (49, False), (-1, False)):
            z = datetime.datetime.fromtimestamp(AN-fark*SAAT, datetime.timezone.utc)
            self.assertEqual(radar.guncel_mi({"guncelleme": z.isoformat()}, AN), ok)
        k = {"al": {"secilen": "agirlikli", "esik": 1.}, "kesin": {"secilen": "yok"},
             "agirlik": {"1": {"U": 5.}}, "bildirim": {"esik": 2.}}
        self.assertEqual(radar.deney_esigi(k), 2)
        k["bildirim"]["esik"] = float('inf')
        self.assertIsNone(radar.deney_esigi(k))
        self.assertFalse(islem.ayarlar({"islem": {"acik": True}})["acik"])
        self.assertFalse(islem.ayarlar({"islem": {"giris_esigi": -1}})["acik"])
        self.assertFalse(radar.kural_gecerli({"al": {"secilen": "yok"}}))

    def test_portfoy_risk_butcesi_ve_kayip_veri(self):
        d = {s: (("AL", 10, 0, 10.), 100.) for s in "ABCDE"}
        kr = {"islem": {"giris_esigi": 5., "cikis": "sure", "vade_saat": 72}}
        h, g = {}, Piyasa()
        islem.guncelle(h, [], d, g, AN, "t", kr)
        self.assertTrue(h)
        self.assertLessEqual(sum(x["pozisyon"] for x in h.values()), 100)
        self.assertLessEqual(sum(-radar.net(x["giris"], x["stop"], .001)*x["pozisyon"]/100 for x in h.values()), 2)
        eksikler = []
        del h["A"]["esik"]
        # Veri yokken bugünün fiyatıyla vade doldurulmaz. Eski giriş de kaybolmaz.
        self.assertEqual(islem.guncelle(h, [], {}, g, AN+73*SAAT, "t", kr)[1], [])
        self.assertIn("A", h)
        islem.guncelle(h, [], {}, g, AN+12*GUN, "t", kr, eksikler=eksikler)
        self.assertEqual(h, {})
        self.assertGreater(len(eksikler), 0)

    def test_son_saat_ve_bosluk(self):
        k = {"al": {"secilen": "agirlikli", "esik": 1}}
        yol = [dict(s="A", sk=5., c=100., hi=101., l=99., atr=.05, T=i*geritest.SAAT,
                    r=1., dd24=-2., r72=2., dd72=-2.) for i in range(74)]
        yol[72].update(l=80., hi=115.)
        for cikis in ("sure", "al"):
            r = geritest.islem_simulasyonu(yol, k, vade=72, cikis=cikis, hedef="y8")
            self.assertAlmostEqual(r[0][0], -10.)
            self.assertEqual(r[0][2], 72)
        yol[72]["l"] = 99.
        self.assertAlmostEqual(geritest.islem_simulasyonu(yol, k, vade=72, cikis="sure", hedef="y8")[0][0], 8.)
        del yol[22]
        self.assertEqual(geritest.islem_simulasyonu(yol, k, vade=72, cikis="sure", hedef="y8"), [])
        self.assertEqual(geritest.hedef_olasiligi(yol, k, 3., vade=72, son_giris=1)["adet"], 0)

    def test_kritik_hafiza_ve_atomik_yazim(self):
        with self.assertRaises(RuntimeError):
            radar.hafiza_kontrol({"KARNE": []})
        with tempfile.TemporaryDirectory() as t:
            yol = Path(t)/"hafiza.json"
            calistir.yaz(yol, {"a": 1})
            with self.assertRaises(ValueError):
                calistir.yaz(yol, {"a": float("nan")})
            self.assertEqual(json.loads(yol.read_text()), {"a":1})

    def test_ayni_tarama_iki_grup_tek_esik(self):
        h = {"SAKIN": {"gecmis": [.01]*99, "kayit":[]}}
        tek = strateji.sakin_esigi(h["SAKIN"]["gecmis"])
        f = {"X": 100., "Y": 200.}
        for coin in f:
            calistir.sakin_kaydet(h, [(coin, 5.)], f, AN, lambda s: .02, tek)
        self.assertEqual([k["sakin"] for k in h["SAKIN"]["kayit"]], [True, True])
        self.assertNotEqual(strateji.sakin_esigi(h["SAKIN"]["gecmis"]), tek)

    def test_uydu_gecmise_yazilmaz(self):
        a = gunler(c=120.)
        b = gunler(c=90.)
        k = strateji.sepet_karne(None, {"A": a, "B": b}, ["A"], .2)
        for i in range(1, 4):
            a.append(mum(AN+i*GUN, 120., GUN))
            b.append(mum(AN+i*GUN, 110.+10*i, GUN))
        # İki gün kaçırıldı, üyelik üçüncü günün kapanışından SONRA değişti.
        yeni = strateji.sepet_karne(k, {"A": a, "B": b}, ["B"], .2, secim_ms=(AN+3*GUN+1)*1000)
        self.assertEqual(set(yeni["pay"]), {"A"})
        self.assertAlmostEqual(k["deger"], yeni["deger"])
        for seri in (a, b):
            seri.append(mum(AN+4*GUN, 120., GUN))
        sonuc = strateji.sepet_karne(yeni, {"A": a, "B": b}, ["B"], .2, secim_ms=(AN+3*GUN+1)*1000)
        self.assertEqual(set(sonuc["pay"]), {"B"})

    def test_hatali_json_ve_telegram_gizliligi(self):
        import io
        with tempfile.TemporaryDirectory() as tmp:
            yol = Path(tmp)/"test.json"
            yol.write_text('{"x":NaN}')
            self.assertEqual(calistir.oku(yol, {}), {})
            with self.assertRaises(ValueError):
                calistir.oku(yol, {}, True)
        with patch.dict("os.environ", {"TELEGRAM_TOKEN": "ozel-anahtar", "TELEGRAM_CHAT_ID": "test"}), \
             patch("urllib.request.urlopen", side_effect=OSError("ozel-anahtar")), \
             patch("sys.stderr", new_callable=io.StringIO) as log:
            calistir.telegram(["test"])
            self.assertNotIn("ozel-anahtar", log.getvalue())

    def test_429_ortak_bekleme(self):
        yanit = urllib.error.HTTPError("https://api.binance.com", 429, "limit", {"Retry-After":"20"}, None)
        with patch.dict(ortak._DURAK, {}, clear=True), patch.object(ortak.urllib.request, "urlopen", side_effect=yanit) as al:
            for kaynak in ("https://api.binance.com", "https://data-api.binance.vision"):
                with self.assertRaises(VeriYok):
                    ortak.json_getir(kaynak)
            self.assertEqual(al.call_count, 1)


if __name__ == "__main__":
    unittest.main()
