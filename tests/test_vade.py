"""Vadesi geçmiş ham kayıtlar için aynı saate dönüş ve veri kaybı kontrolleri."""
import copy
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from botlar import vade
from botlar.ortak import VeriYok
from botlar.radar import GUN, net

T = 21000*GUN


def aday(s="AAAUSDT", t=T+630, k="AL"):
    return dict(sembol=s, zaman=t, fiyat=100., karar=k, sonuc=None)


def mum(t, c=101.):
    return [(t-900)*1000, 100, 105, 96, c, 15, t*1000-1, 1499, 12, 9]


class VadeTesti(unittest.TestCase):
    @patch("botlar.ortak.json_getir")
    def test_vade_tam_aralik_ve_hatali_mum(self, ag):
        ag.return_value = [mum(T), mum(T+1800)]
        self.assertEqual(vade.kapanislar("AAAUSDT", T, T+1800), {T:101., T+1800:101.})
        q = parse_qs(urlsplit(ag.call_args.args[0]).query)
        self.assertEqual(q["startTime"], [str((T-900)*1000)])
        self.assertEqual(q["endTime"], [str((T+1800)*1000-1)])
        self.assertEqual(q["limit"], ["3"])
        for hata in ([mum(T+2700)], [mum(T, 110.)], [mum(T, float("nan"))], [mum(T), mum(T)],
                     [mum(T+900), mum(T)], [mum(T-1)], [[1]], None, {"code": 123}):
            ag.return_value = hata
            with self.assertRaises(VeriYok):
                vade.kapanislar("AAAUSDT", T, T+1800)
        ag.return_value = [mum(T)]
        ag.return_value[0][6] += 1
        with self.assertRaises(VeriYok):
            vade.kapanislar("AAAUSDT", T, T+1800)

    def test_sinir_eksik_ve_sonraki_fiyata_atlamama(self):
        k = [aday(), aday(t=T+GUN+21), aday("BBB", T+2*GUN), aday(t=T+3*GUN),
             aday(t=T-29*GUN), aday("CCC", T, "BEKLE")]
        an = T+3*GUN
        istek = []

        def oku(s, ilk, son):
            istek.append((s, ilk, son))
            return {T+GUN: 100.2, T+2*GUN+900: 180.}
        n = vade.eksikleri_tamamla(k, an, oku=oku, sinir=1)
        self.assertEqual(n, 1)
        self.assertEqual(istek, [("AAAUSDT", T+GUN, T+2*GUN)])
        self.assertTrue(k[0]["sonuc"])
        self.assertTrue(k[0]["sonradan"])
        self.assertTrue(all(x["sonuc"] is None for x in k[1:]))
        self.assertEqual(k[0]["olcum_sn"], T+GUN)
        o = vade.ozet(k, an)
        self.assertEqual(o, dict(toplam=3, n=1, yukari=1, eksik=2, bekleyen=1,
                                 tamamlanan=1, karli=0, ort=round(net(100., 100.2), 5)))
        # Olumsuz sonuç veren eksik kayda da aynı kurallar uygulanır.
        self.assertEqual(vade.eksikleri_tamamla([k[1]], an+120, oku=oku), 0)
        self.assertEqual(len(istek), 1)
        self.assertEqual(vade.eksikleri_tamamla([k[1]], an+GUN, oku=lambda *a:{T+2*GUN:87.}), 1)
        self.assertFalse(k[1]["sonuc"])

    def test_onceden_kayitli_guncel_fiyati_degistirmez(self):
        k = aday()
        k.update(sonuc=True, bitis_fiyat=112., degisim=12.)
        eski = copy.deepcopy(k)
        kayitlar = [k]
        self.assertEqual(vade.ozet(kayitlar, T+GUN+1000)["eksik"], 1)
        for an in [T+GUN+1000, T+2*GUN]:
            vade.eksikleri_tamamla(kayitlar, an, oku=lambda *a: {T+GUN: 92.})
            self.assertTrue(all(k[x] == v for x, v in eski.items()))
            self.assertEqual(vade.ozet(kayitlar, an)["yukari"], 0)
            self.assertEqual(vade.ozet(kayitlar, an)["eksik"], 0)
        self.assertEqual(vade.eksikleri_tamamla(kayitlar, T+2*GUN, oku=lambda *a: self.fail()), 0)

    def test_sinirda_kalan_butun_kuyruk_korunur(self):
        k = [aday("A"), aday("B")]
        durum = copy.deepcopy(k)
        with patch("botlar.vade.kapanislar", side_effect=VeriYok("HTTP 429")) as oku:
            self.assertEqual(vade.eksikleri_tamamla(k, T+4*GUN, oku=oku), 0)
            self.assertEqual(oku.call_count, 1)
            self.assertEqual(k, durum)

    def test_tek_istek_en_fazla_bin_mum(self):
        k = [aday(t=T-28*GUN), aday(t=T-16*GUN)]
        for i in range(2):
            self.assertEqual(vade.eksikleri_tamamla(k, T, oku=lambda s,a,b: {a:92.}), 1)
        self.assertEqual(vade.ozet(k,T)["n"], 2)
