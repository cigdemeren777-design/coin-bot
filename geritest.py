#!/usr/bin/env python3
"""Geri test: botları geçmişteki gerçek fiyat verisiyle sınar ve hangilerinin gerçekten işe yaradığını ölçer.

Nasıl çalışır?
  1. En hacimli coinlerin son ~7 aylık saatlik ve ~3 yıllık günlük mumları Binance'ten çekilir.
  2. Geçmişte her 4 saatte bir "o an şimdiymiş gibi" tüm botlar çalıştırılır. Botlar yalnızca o ana kadarki
     veriyi görür (geleceği göremez).
  3. Her bot görüşünden (yükseliş/düşüş, uyarı/görüş) sonra fiyatın 24 saatte gerçekten yükselip yükselmediği
     ölçülür. Genel yükselme oranından (taban) anlamlı şekilde farklıysa bot işe yarıyor demektir.
     Anlamlılık testi aynı günün coinlerini tek bir gözlem gibi sayar (piyasa hep birlikte hareket eder).
  4. Ağırlıklı karar kuralı dönemin ilk %70'inde öğrenilir, son %30'unda (hiç görmediği dönemde) eski eşit
     kuralla karşılaştırılır. Yalnızca orada daha iyi çıkarsa canlı kararda kullanılır. Kesin AL için de aynısı.
  5. Sonuç veri/geritest.json'a yazılır; calistir.py ve panel bunu okur.

Emir defteri (51-60), 15 dakikalık mum (9) ve CoinGecko (63-64) botlarının geçmiş verisi olmadığından test
edilemez; ağırlıklı kuralda etkileri sıfırdır.

Ayarlar: GERITEST_COIN (varsayılan 60), GERITEST_SAAT (saatlik mum sayısı, varsayılan 5000).
"""
import bisect
import datetime
import json
import math
import os
import pathlib
import sys
import time

from botlar import tum_botlar, GENEL_BOTLAR, karne, kesin
from botlar.ortak import Genel, Veri, Mum, VeriYok, binance, json_getir, atr_seri, evren

KOK = pathlib.Path(__file__).resolve().parent
VERI = KOK / "veri"
SAAT, GUN = 3_600_000, 86_400_000
VADE = 24             # saat: AL kararının değerlendirildiği süre (karne ile aynı)
KESIN_VADE = 72       # saat: Kesin AL hedef/stop takibi (kesin.py ile aynı)
ADIM = 4              # kaç saatte bir ölçüm yapılır
ISINMA = 500          # ilk ölçümden önce gereken saatlik mum (canlıda botlar 500 mum görür)
EGITIM = 0.7          # dönemin ilk %70'i öğrenme, son %30'u sınama
KUME = 2 * GUN        # anlamlılık testinde aynı kümeye giren süre (aynı günlerin coinleri birlikte hareket eder)
EN_AZ_N = 50          # bir sinyal türünün değerlendirilmesi için en az gözlem
EN_AZ_KUME = 10
Z_ESIK = 2.0          # ağırlık için en az anlamlılık; ağırlık = fark × (1 - (2/z)²) ile küçültülür
KODLAR = "UuDd"   # yönlü görüşler; "!" = yönsüz dikkat uyarısı (ör. "sert hareket gelebilir")
# Kesin AL çıkış seçenekleri (hedef, zarar-durdur) × günlük ATR. İlki varsayılan; ağırlıklı Kesin AL için
# öğrenme döneminde en iyisi seçilir, sınama döneminde doğrulanır.
CIKISLAR = [(1.0, 0.5), (1.0, 1.0), (1.5, 1.0), (0.5, 0.5)]
TEST_EDILEMEZ = set(range(51, 61)) | {9, 63, 64, 70}
# Yön söylemeyen dikkat botlarının iddiası: +1 = "sonrasında fiyat daha çok oynar", -1 = "sakin kalır", 0 = iddia yok
YONSUZ_IDDIA = {33: -1, 34: 1, 40: 1, 47: 1, 48: -1}


# ------------------------------------------------------------------ geçmiş veri

def mumlar_cek(sembol, aralik, adet):
    adim = SAAT if aralik == "1h" else GUN
    out, bitis = [], None
    while len(out) < adet:
        yol = f"/api/v3/klines?symbol={sembol}&interval={aralik}&limit=1000"
        if bitis:
            yol += f"&endTime={bitis}"
        ham = binance(yol)
        if not ham:
            break
        out = [Mum(x) for x in ham] + out
        if len(ham) < 1000:
            break
        bitis = int(ham[0][0]) - 1
    simdi = time.time() * 1000
    return [m for m in out[-adet:] if m.t + adim <= simdi]  # yalnızca kapanmış mumlar


def korku_cek():
    d = json_getir("https://api.alternative.me/fng/?limit=0")["data"]
    return sorted((int(x["timestamp"]), int(x["value"])) for x in d)


def veri_cek(coin_sayisi, saat_sayisi):
    from concurrent.futures import ThreadPoolExecutor
    g = Genel()
    semboller = evren(g, 5_000_000, coin_sayisi)
    print(f"{len(semboller)} coin için geçmiş veri çekiliyor…", flush=True)

    def cek(s):
        try:
            return s, {"1h": mumlar_cek(s, "1h", saat_sayisi), "1d": mumlar_cek(s, "1d", 1000)}
        except VeriYok as e:
            print(f"  {s}: {e}", file=sys.stderr)
            return s, None
    with ThreadPoolExecutor(6) as ex:
        veriler = {s: d for s, d in ex.map(cek, semboller) if d and len(d["1h"]) > ISINMA + VADE}
    try:
        korku = korku_cek()
    except VeriYok as e:
        print("Korku endeksi geçmişi alınamadı:", e, file=sys.stderr)
        korku = []
    return veriler, korku


# ------------------------------------------------------------------ geçmişteki bir an

class GeriGenel(Genel):
    """Geçmişteki T anında piyasa: botlar yalnızca T'den önce kapanmış mumları görür."""

    def __init__(self, veriler, korku):
        super().__init__()
        self.ham = veriler
        self.zamanlar = {s: {a: [m.t for m in d[a]] for a in ("1h", "1d")} for s, d in veriler.items()}
        self.korku_ham = korku
        self.korku_t = [t for t, _ in korku]
        self.T = 0
        self._goreli = {}

    def an(self, T):
        self.T = T
        self._veriler, self._onbellek = {}, {}

    def veri(self, sembol):
        if sembol not in self._veriler:
            self._veriler[sembol] = GeriVeri(sembol, self)
        return self._veriler[sembol]

    def tum_tickerlar(self):
        raise VeriYok("geri testte toplu ticker yok")

    def korku(self):
        i = bisect.bisect_right(self.korku_t, self.T / 1000 - 3600)  # günün endeksi yayımlandıktan sonra
        if i < 2:
            raise VeriYok("korku endeksi geçmişi yok")
        return [(self.korku_ham[i - 1][1], self.korku_ham[i - 1][0]), (self.korku_ham[i - 2][1], self.korku_ham[i - 2][0])]

    def kuresel(self):
        raise VeriYok("geri testte CoinGecko geçmişi yok")

    def goreli(self):
        if self.T not in self._goreli:
            out = {}
            for s, d in self.ham.items():
                j = bisect.bisect_right(self.zamanlar[s]["1h"], self.T - SAAT)
                if j >= 169:
                    m = d["1h"]
                    out[s] = ((m[j - 1].c / m[j - 169].c - 1) * 100, (m[j - 1].c / m[j - 25].c - 1) * 100)
            self._goreli = {self.T: out}
        return self._goreli[self.T]


class GeriVeri(Veri):
    def zaman(self):
        return self.genel.T / 1000

    def mumlar(self, aralik):
        def uret():
            if aralik == "15m":
                raise VeriYok("geri testte 15 dakikalık mum yok")
            d = self.genel.ham.get(self.sembol)
            if not d:
                raise VeriYok("bu coinin geçmiş verisi yok")
            adim = SAAT if aralik == "1h" else GUN
            j = bisect.bisect_right(self.genel.zamanlar[self.sembol][aralik], self.genel.T - adim)
            parca = d[aralik][max(0, j - self.ARALIK_LIMIT[aralik]):j]
            if len(parca) < self.EN_AZ_MUM[aralik]:
                raise VeriYok(f"geçmiş kısa: {len(parca)} adet {aralik} mum")
            return parca
        return self._al(("mum", aralik), uret)

    def ticker(self):
        def uret():
            m = self.mumlar("1h")[-24:]
            return {"lastPrice": str(m[-1].c), "priceChangePercent": str((m[-1].c / m[0].o - 1) * 100),
                    "quoteVolume": str(sum(x.qv for x in m)), "closeTime": self.genel.T - 1}
        return self._al("ticker", uret)

    def defter(self):
        raise VeriYok("geri testte emir defteri geçmişi yok")

    def islemler(self):
        raise VeriYok("geri testte işlem geçmişi yok")


# ------------------------------------------------------------------ botları geçmişte çalıştır

_G = {}  # iş parçacıklarına (fork) aktarılan veri


def _kesin_sonuc(m, j, fiyat, atr, hedef_atr=kesin.HEDEF_ATR, stop_atr=kesin.STOP_ATR):
    """j. mumun kapanışında girilen Kesin AL'ın 72 saatlik sonucu: (sonuç, getiri %) ya da (None, None)."""
    hedef, stop = fiyat + hedef_atr * atr, fiyat - stop_atr * atr
    for x in m[j + 1:j + 1 + KESIN_VADE]:
        if x.l <= stop:  # aynı mumda ikisi de olduysa temkinli: stop
            return "STOP", (stop / fiyat - 1) * 100
        if x.h >= hedef:
            return "HEDEF", (hedef / fiyat - 1) * 100
    if j + KESIN_VADE < len(m):
        return "SURE", (m[j + KESIN_VADE].c / fiyat - 1) * 100
    return None, None


def coin_noktalari(sembol):
    """Bir coin için tüm ölçüm anlarında bot görüşleri ve sonrasında olanlar."""
    genel, botlar, anlar = _G["genel"], _G["botlar"], _G["anlar"]
    m = genel.ham[sembol]["1h"]
    tz = genel.zamanlar[sembol]["1h"]
    out = []
    for T in anlar:
        j = bisect.bisect_right(tz, T - SAAT) - 1  # T anında kapanmış son mum
        if j < ISINMA - 1 or j + VADE >= len(m) or m[j].t != T - SAAT:
            continue
        genel.an(T)
        v = genel.veri(sembol)
        kodlar = []
        for no, _, _, f in botlar:
            if no in TEST_EDILEMEZ:
                kodlar.append("x")
                continue
            try:
                sn = f(v, {})
                kodlar.append(karne.kod(sn) or ("!" if sn.uyari else "."))
            except VeriYok:
                kodlar.append("x")
            except Exception:  # bot hatası testi bozmasın; denetçi canlıda zaten yakalar
                kodlar.append("x")
        fiyat = m[j].c
        try:
            atr = atr_seri(v.mumlar("1d"))[-1] or 0.0
        except VeriYok:
            atr = 0.0
        kc = [_kesin_sonuc(m, j, fiyat, atr, h, s) if atr else (None, None) for h, s in CIKISLAR]
        out.append({"s": sembol, "T": T, "k": "".join(kodlar),
                    "r": (m[j + VADE].c / fiyat - 1) * 100,
                    "ks": kc[0][0], "kg": kc[0][1], "kc": kc,
                    "h": sum(x.qv for x in m[j - 23:j + 1]), "atr": atr / fiyat if fiyat else 0.0})
    return out


def noktalari_hesapla(veriler, korku, adim=ADIM, is_parcacigi=None):
    """Tüm coinler için geçmiş ölçümler. Dönüş: (nokta listesi, bot no listesi)."""
    botlar = tum_botlar()
    genel = GeriGenel(veriler, korku)
    referans = max(veriler, key=lambda s: len(veriler[s]["1h"]))
    tz = [m.t for m in veriler[referans]["1h"]]
    anlar = [t + SAAT for t in tz[ISINMA - 1:len(tz) - VADE:adim]]
    _G.update(genel=genel, botlar=botlar, anlar=anlar)
    semboller = sorted(veriler)
    is_parcacigi = is_parcacigi or os.cpu_count() or 1
    if is_parcacigi > 1 and len(semboller) > 1:
        import multiprocessing
        with multiprocessing.get_context("fork").Pool(is_parcacigi) as havuz:
            parcalar = havuz.map(coin_noktalari, semboller, chunksize=1)
    else:
        parcalar = [coin_noktalari(s) for s in semboller]
    noktalar = [x for p in parcalar for x in p]
    noktalar.sort(key=lambda x: (x["T"], x["s"]))
    return noktalar, [b[0] for b in botlar]


# ------------------------------------------------------------------ istatistik

def _yukseldi(x):
    return 1.0 if x["r"] > 0 else 0.0


def _istatistik(secilen, taban):
    """Bir sinyal türü için: adet, yükselme oranı, tabandan fark ve kümelenmiş z değeri."""
    n = len(secilen)
    if not n:
        return {"n": 0, "kume": 0, "agirlik": 0.0}
    oran = sum(map(_yukseldi, secilen)) / n
    kumeler = {}
    for x in secilen:
        kumeler.setdefault(x["T"] // KUME, []).append(_yukseldi(x) - oran)
    var = sum(sum(e) ** 2 for e in kumeler.values()) / n ** 2
    fark = oran - taban
    z = fark / math.sqrt(var) if var > 0 else 0.0
    getiri = sum(max(-30.0, min(30.0, x["r"])) for x in secilen) / n
    return {"n": n, "kume": len(kumeler), "isabet": oran, "fark": fark, "z": z, "getiri": getiri}


def _hareket(x):
    """24 saatlik mutlak hareket, coinin kendi günlük oynaklığına (ATR) göre."""
    return min(abs(x["r"]) / max(x["atr"] * 100, 0.1), 10.0)


def _hareket_istatistigi(secilen, taban_hareket):
    """Yönsüz uyarıdan sonra fiyat normalden daha fazla mı oynadı? (oran > 1: evet)"""
    secilen = [x for x in secilen if x["atr"]]
    n = len(secilen)
    if not n:
        return {"n": 0, "kume": 0, "agirlik": 0.0}
    ort = sum(map(_hareket, secilen)) / n
    kumeler = {}
    for x in secilen:
        kumeler.setdefault(x["T"] // KUME, []).append(_hareket(x) - ort)
    var = sum(sum(e) ** 2 for e in kumeler.values()) / n ** 2
    z = (ort - taban_hareket) / math.sqrt(var) if var > 0 else 0.0
    return {"n": n, "kume": len(kumeler), "oran": ort / taban_hareket if taban_hareket else 1.0, "z": z,
            "agirlik": 0.0}


def agirlik_hesapla(noktalar, nolar):
    """Her bot ve görüş türü için istatistik ve ağırlık (yükseliş olasılığına katkı, yüzde puan).
    Ağırlık yalnızca fark tesadüften anlamlı şekilde ayrışıyorsa verilir ve anlamlılığa göre küçültülür."""
    taban = sum(map(_yukseldi, noktalar)) / len(noktalar)
    hareketli = [x for x in noktalar if x["atr"]]
    taban_hareket = sum(map(_hareket, hareketli)) / max(1, len(hareketli))
    ist, agirlik = {}, {}
    for i, no in enumerate(nolar):
        if no in TEST_EDILEMEZ:
            continue
        gruplar = {k: [] for k in KODLAR + "!"}
        for x in noktalar:
            c = x["k"][i]
            if c in gruplar:
                gruplar[c].append(x)
        ist[no] = {}
        for k in KODLAR:
            s = _istatistik(gruplar[k], taban)
            w = 0.0
            if s["n"] >= EN_AZ_N and s["kume"] >= EN_AZ_KUME and abs(s["z"]) > Z_ESIK:
                w = s["fark"] * 100 * (1 - (Z_ESIK / s["z"]) ** 2)
            s["agirlik"] = round(w, 3)
            ist[no][k] = s
            if w:
                agirlik.setdefault(str(no), {})[k] = round(w, 3)
        if gruplar["!"]:
            ist[no]["!"] = _hareket_istatistigi(gruplar["!"], taban_hareket)
    return taban, ist, agirlik


def esit_puani(kodstr, nolar):
    y = a = 0
    for no, c in zip(nolar, kodstr):
        if no in GENEL_BOTLAR or no == 70:
            continue
        if c == "U":
            y += 2
        elif c == "u":
            y += 1
        elif c == "D":
            a += 2
        elif c == "d":
            a += 1
    return y, a


def agirlikli_skor(kodstr, nolar, agirlik):
    t = 0.0
    for no, c in zip(nolar, kodstr):
        if c in KODLAR:
            t += agirlik.get(str(no), {}).get(c, 0.0)
    return t


def _yuzdelik(degerler, oran):
    """Değerlerin üst 'oran' kısmının alt sınırı."""
    if not degerler:
        return math.inf
    d = sorted(degerler)
    i = min(len(d) - 1, max(0, int(math.ceil(len(d) * (1 - oran))) - 1))
    return d[i]


def _hazirla(noktalar, nolar, agirlik):
    for x in noktalar:
        x["y"], x["a"] = esit_puani(x["k"], nolar)
        x["sk"] = agirlikli_skor(x["k"], nolar, agirlik) if agirlik else 0.0
        x["kd"] = {no: c for no, c in zip(nolar, x["k"]) if c in KODLAR and no not in GENEL_BOTLAR}


def _al_karari(x, kural):
    al = kural["al"]
    if al["secilen"] == "agirlikli":
        return x["sk"] >= al["esik"]
    return karne.esit_al(x["y"], x["a"])


def _kesin_mi(x, kural):
    k = ("AL" if _al_karari(x, kural) else "BEKLE", x["y"], x["a"], x["sk"])
    return not kesin.kosullar(x["kd"], k, x["h"], x["atr"], kural)


def kurallari_ogren(noktalar, nolar, agirlik, al_secilen="agirlikli", kesin_secilen="agirlikli"):
    """Ağırlıklı kuralın eşiklerini, eşit kuralın ürettiği sinyal sıklığına eşit olacak şekilde seçer
    (böylece karşılaştırma adil olur: aynı sayıda sinyalden hangisi daha isabetli?)."""
    _hazirla(noktalar, nolar, agirlik)
    esit = {"agirlik": agirlik, "al": {"secilen": "esit"}, "kesin": {"secilen": "esit"}}
    al_sikligi = sum(1 for x in noktalar if karne.esit_al(x["y"], x["a"])) / len(noktalar)
    al_esik = max(0.5, _yuzdelik([x["sk"] for x in noktalar], max(al_sikligi, 0.02)))
    kural = {"agirlik": agirlik, "al": {"secilen": al_secilen, "esik": round(al_esik, 3)},
             "kesin": {"secilen": "esit"}}
    kesin_sikligi = sum(1 for x in noktalar if _kesin_mi(x, esit)) / len(noktalar)
    uygun = [x["sk"] for x in noktalar if _al_karari(x, kural) and x["kd"].get(23) != "D"
             and x["h"] >= kesin.EN_AZ_HACIM_USD and x["atr"] >= kesin.EN_AZ_ATR_ORANI]
    kesin_esik = max(al_esik, _yuzdelik(uygun, max(kesin_sikligi, 0.005) * len(noktalar) / max(1, len(uygun))))
    kural["kesin"] = {"secilen": kesin_secilen, "esik": round(kesin_esik, 3),
                      "hedef_atr": kesin.HEDEF_ATR, "stop_atr": kesin.STOP_ATR}
    return kural


def _cikis(kural):
    kk = kural["kesin"]
    c = (kk.get("hedef_atr", kesin.HEDEF_ATR), kk.get("stop_atr", kesin.STOP_ATR))
    return CIKISLAR.index(c) if c in CIKISLAR else 0


def _cikis_sec(noktalar, kural):
    """Ağırlıklı Kesin AL sinyalleri için ortalama getirisi en yüksek çıkış (hedef/stop) seçeneği."""
    ks = [x for x in noktalar if _kesin_mi(x, kural)]
    en_iyi, en_iyi_ort = 0, -math.inf
    for i in range(len(CIKISLAR)):
        g = [x["kc"][i][1] for x in ks if x["kc"][i][0]]
        if len(g) >= 20 and sum(g) / len(g) > en_iyi_ort:
            en_iyi, en_iyi_ort = i, sum(g) / len(g)
    return en_iyi


def basarim(noktalar, kural):
    """Bir kuralın AL ve Kesin AL sinyallerinin sonuçları."""
    al = [x for x in noktalar if _al_karari(x, kural)]
    c = _cikis(kural)
    ks = [x for x in noktalar if x["kc"][c][0] and _kesin_mi(x, kural)]
    taban = sum(map(_yukseldi, noktalar)) / len(noktalar) if noktalar else 0
    h = sum(1 for x in ks if x["kc"][c][0] == "HEDEF")
    s = sum(1 for x in ks if x["kc"][c][0] == "STOP")

    def ort(liste, f):
        return round(sum(f(x) for x in liste) / len(liste), 3) if liste else None
    return {
        "al": {"adet": len(al), "siklik": round(len(al) / len(noktalar) * 100, 2) if noktalar else 0,
               "isabet": ort(al, lambda x: _yukseldi(x) * 100), "taban": round(taban * 100, 2),
               "ort_getiri": ort(al, lambda x: max(-30.0, min(30.0, x["r"])))},
        "kesin": {"adet": len(ks), "hedef": h, "stop": s, "sure": len(ks) - h - s,
                  "isabet": round(h / (h + s) * 100, 1) if h + s else None,
                  "ort_getiri": ort(ks, lambda x: x["kc"][c][1]),
                  "hedef_atr": CIKISLAR[c][0], "stop_atr": CIKISLAR[c][1]},
    }


def _daha_iyi_al(a, e):
    """Ağırlıklı AL kuralı sınama döneminde eşit kuraldan daha iyi mi?"""
    if a["adet"] < 30 or a["isabet"] is None:
        return False
    if e["adet"] < 30 or e["isabet"] is None:
        return a["isabet"] > a["taban"]
    return a["isabet"] > e["isabet"] and (a["ort_getiri"] or 0) >= (e["ort_getiri"] or 0)


def _daha_iyi_kesin(a, e):
    if a["adet"] < 20 or a["ort_getiri"] is None or a["ort_getiri"] <= 0:
        return False
    return e["adet"] < 10 or e["ort_getiri"] is None or a["ort_getiri"] > e["ort_getiri"]


def bot_karari(ist_bot, no=None):
    """Botun geçmiş performansına göre kısa hüküm."""
    uyan = ters = 0
    toplam = sum(s.get("n", 0) for k, s in ist_bot.items() if k != "!")
    y = ist_bot.get("!")
    if y and y["n"] > toplam:  # yönsüz dikkat botu: uyarıdan sonra fiyat gerçekten daha çok oynuyor mu?
        if y["n"] < EN_AZ_N or y["kume"] < EN_AZ_KUME:
            return "az_veri"
        if abs(y["z"]) <= Z_ESIK:
            return "etkisiz"
        iddia = YONSUZ_IDDIA.get(no, 0)
        if iddia == 0:
            return "ise_yariyor"  # bir iddiası yok ama uyarısı sonrası hareketi gerçekten değiştiriyor: bilgi taşıyor
        return "ise_yariyor" if (y["z"] > 0) == (iddia > 0) else "ters"
    for k, s in ist_bot.items():
        if s.get("agirlik"):
            if (s["agirlik"] > 0) == (k in "Uu"):
                uyan += 1
            else:
                ters += 1
    if uyan and not ters:
        return "ise_yariyor"
    if ters and not uyan:
        return "ters"
    if uyan and ters:
        return "karisik"
    return "etkisiz" if toplam >= 4 * EN_AZ_N else "az_veri"


def analiz(noktalar, nolar):
    """Öğren (ilk %70) → sına (son %30) → seç → tüm veriyle yeniden öğren."""
    zamanlar = sorted({x["T"] for x in noktalar})
    sinir = zamanlar[int(len(zamanlar) * EGITIM)]
    # Eğitim noktalarının 24 saatlik sonucu sınama dönemine taşmasın
    egitim = [x for x in noktalar if x["T"] + VADE * SAAT <= sinir]
    sinama = [x for x in noktalar if x["T"] >= sinir]

    _, _, agirlik_e = agirlik_hesapla(egitim, nolar)
    kural_e = kurallari_ogren(egitim, nolar, agirlik_e)
    esit_kural = {"agirlik": agirlik_e, "al": {"secilen": "esit"}, "kesin": {"secilen": "esit"}}
    _hazirla(sinama, nolar, agirlik_e)
    b_esit, b_agirlikli = basarim(sinama, esit_kural), basarim(sinama, kural_e)
    al_secilen = "agirlikli" if _daha_iyi_al(b_agirlikli["al"], b_esit["al"]) else "esit"
    # Kesin AL karşılaştırması seçilen AL kuralı üzerinde yapılır (Kesin AL için önce karar AL olmalı)
    k_agir = kurallari_ogren(egitim, nolar, agirlik_e, al_secilen, "agirlikli")
    k_esit = {**k_agir, "kesin": {**k_agir["kesin"], "secilen": "esit"}}
    cikis = CIKISLAR[_cikis_sec(egitim, k_agir)]  # çıkış öğrenme döneminde seçilir
    k_agir["kesin"].update(hedef_atr=cikis[0], stop_atr=cikis[1])
    _hazirla(sinama, nolar, agirlik_e)
    bk_esit, bk_agir = basarim(sinama, k_esit)["kesin"], basarim(sinama, k_agir)["kesin"]
    kesin_secilen = "agirlikli" if _daha_iyi_kesin(bk_agir, bk_esit) else "esit"

    # Canlı kullanım için tüm veriyle yeniden öğren
    taban, ist, agirlik = agirlik_hesapla(noktalar, nolar)
    kural = kurallari_ogren(noktalar, nolar, agirlik, al_secilen, kesin_secilen)
    if kesin_secilen == "agirlikli":  # sınamada doğrulanan çıkış kullanılır
        kural["kesin"].update(hedef_atr=cikis[0], stop_atr=cikis[1])
    return {
        "taban": taban, "ist": ist, "kural": kural,
        "egitim": {"adet": len(egitim), "bitis": sinir},
        "sinama": {"adet": len(sinama), "bas": sinir},
        "karsilastirma": {
            "al": {"esit": b_esit["al"], "agirlikli": b_agirlikli["al"], "secilen": al_secilen},
            "kesin": {"esit": bk_esit, "agirlikli": bk_agir, "secilen": kesin_secilen},
        },
    }


def rapor(sonuc, noktalar, nolar, adlar, sure, coin_sayisi):
    iso = lambda t: datetime.datetime.fromtimestamp(t / 1000, datetime.timezone.utc).isoformat(timespec="minutes")
    botlar = {}
    for i, no in enumerate(nolar):
        if no in TEST_EDILEMEZ:
            botlar[str(no)] = {"test": False}
            continue
        gecerli = [x for x in noktalar if x["k"][i] != "x"]
        uyari = sum(1 for x in gecerli if x["k"][i] in "UD!")
        gorus = sum(1 for x in gecerli if x["k"][i] in KODLAR)
        kodlar = {}
        for k, s in sonuc["ist"][no].items():
            if k == "!" and s.get("n"):
                kodlar[k] = {"n": s["n"], "oran": round(s["oran"], 2), "z": round(s["z"], 2), "agirlik": 0.0}
            elif s.get("n"):
                kodlar[k] = {"n": s["n"], "isabet": round(s["isabet"] * 100, 1), "fark": round(s["fark"] * 100, 1),
                             "z": round(s["z"], 2), "getiri": round(s["getiri"], 2), "agirlik": s["agirlik"]}
        botlar[str(no)] = {"test": True, "olcum": len(gecerli),
                           "uyari_orani": round(uyari / len(gecerli) * 100, 1) if gecerli else None,
                           "gorus_orani": round(gorus / len(gecerli) * 100, 1) if gecerli else None,
                           "kodlar": kodlar, "hukum": bot_karari(sonuc["ist"][no], no)}
    return {
        "guncelleme": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "sure_sn": round(sure),
        "donem": {"bas": iso(noktalar[0]["T"]), "bit": iso(noktalar[-1]["T"]), "coin": coin_sayisi,
                  "nokta": len(noktalar), "adim_saat": ADIM, "vade_saat": VADE,
                  "egitim_bit": iso(sonuc["egitim"]["bitis"]), "egitim_nokta": sonuc["egitim"]["adet"],
                  "sinama_nokta": sonuc["sinama"]["adet"]},
        "taban": round(sonuc["taban"] * 100, 2),
        "botlar": botlar,
        "kural": sonuc["kural"],
        "karsilastirma": sonuc["karsilastirma"],
        "test_edilemeyen": sorted(TEST_EDILEMEZ - {70}),
    }


def ozet_yaz(r, adlar):
    k = r["karsilastirma"]
    print(f"Dönem {r['donem']['bas']} → {r['donem']['bit']}, {r['donem']['coin']} coin, {r['donem']['nokta']} ölçüm, "
          f"taban yükselme oranı %{r['taban']}")
    for ad in ("al", "kesin"):
        for kural in ("esit", "agirlikli"):
            print(f"  {ad.upper():<5} {kural:<9} {k[ad][kural]}")
        print(f"  {ad.upper()} için seçilen kural: {k[ad]['secilen']}")
    print("Bot  hüküm        uyarı%  görüş%  sinyaller (n, isabet, fark, z, ağırlık)")
    for no, b in sorted(r["botlar"].items(), key=lambda x: int(x[0])):
        if not b["test"]:
            continue
        parca = "  ".join(f"{kd}:{s['n']},x{s['oran']},{s['z']:+}" if kd == "!" else
                          f"{kd}:{s['n']},{s['isabet']}%,{s['fark']:+},{s['z']:+},{s['agirlik']:+}"
                          for kd, s in b["kodlar"].items())
        print(f"#{no:<3} {b['hukum']:<12} {b['uyari_orani']!s:>6} {b['gorus_orani']!s:>7}  {adlar[int(no)][:24]:<24} {parca}")


def calistir(veriler=None, korku=None, cikti=None, adim=ADIM, is_parcacigi=None, hazir=None):
    """hazir: önceden hesaplanmış (noktalar, nolar) — testlerde aynı hesabı iki kez yapmamak için."""
    bas = time.time()
    if veriler is None:
        veriler, korku = veri_cek(int(os.environ.get("GERITEST_COIN", 60)), int(os.environ.get("GERITEST_SAAT", 5000)))
    print(f"{len(veriler)} coinin verisi hazır ({time.time() - bas:.0f} sn). Botlar geçmişte çalıştırılıyor…", flush=True)
    noktalar, nolar = hazir or noktalari_hesapla(veriler, korku or [], adim, is_parcacigi)
    if len(noktalar) < 200:
        raise SystemExit(f"Geri test için yeterli ölçüm yok ({len(noktalar)})")
    print(f"{len(noktalar)} ölçüm ({time.time() - bas:.0f} sn). Analiz ediliyor…", flush=True)
    adlar = {no: ad for no, ad, _, _ in tum_botlar()}
    sonuc = analiz(noktalar, nolar)
    r = rapor(sonuc, noktalar, nolar, adlar, time.time() - bas, len(veriler))
    yol = cikti or VERI / "geritest.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    ozet_yaz(r, adlar)
    print(f"Bitti: {time.time() - bas:.0f} sn")
    return r


if __name__ == "__main__":
    calistir()
