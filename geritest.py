#!/usr/bin/env python3
"""Geri test: botları geçmişteki gerçek fiyat verisiyle sınar ve hangilerinin gerçekten işe yaradığını ölçer.

Nasıl çalışır?
  1. En hacimli coinlerin son ~16 aylık saatlik ve ~3 yıllık günlük mumları Binance'ten çekilir (yükselen ve düşen
     piyasaların ikisi de içinde olsun diye uzun bir dönem).
  2. Geçmişte her 4 saatte bir "o an şimdiymiş gibi" tüm botlar çalıştırılır. Botlar yalnızca o ana kadarki
     veriyi görür (geleceği göremez).
  3. Her bot görüşünden (yükseliş/düşüş, uyarı/görüş) sonra fiyatın 24 saatte gerçekten yükselip yükselmediği
     ölçülür. Genel yükselme oranından (taban) anlamlı şekilde farklıysa bot işe yarıyor demektir.
     Anlamlılık testi aynı günlerin coinlerini tek bir gözlem gibi sayar (piyasa hep birlikte hareket eder).
     Ayrıca dönem 4 parçaya bölünüp sinyalin her parçada aynı yönde çalışıp çalışmadığına bakılır (tutarlılık).
  4. Karar kuralları dönem dönem sınanır (walk-forward): ilk %40 yalnızca öğrenmedir; kalan süre 4 parçaya bölünür
     ve her parça, yalnızca ondan önceki veriyle öğrenilmiş kurallarla sınanır. Adaylar:
       eşit      — her bot aynı (uyarı 2, görüş 1 puan)
       ağırlıklı — geçmişte işe yarayan botların ağırlıkları
       rejimli   — BTC boğa / ayı rejimi için ayrı öğrenilmiş ağırlıklar (bir taktik bir rejimde işe yarayıp
                   ötekinde yaramayabilir)
     Bir aday ancak tüm sınama dönemlerinin birleşik sonucunda eşit kuraldan iyiyse (daha isabetli ve getirisi
     standart hata payından fazla düşük değil) VE dönemlerin çoğunda daha isabetliyse canlı kararda kullanılır.
     Kesin AL için ölçü getiridir: birleşik sonuçta kârlı ve eşit kriterlerden iyi olmalı, dönemlerin çoğunda da kârlı
     olmalı. Seçilen Kesin AL kuralı bile kârlı değilse ("yok") canlıda Kesin AL verilmez. Bir coinde açık Kesin AL
     varken (72 saat) yeni sinyal sayılmaz, canlıdaki gibi.
  5. Sonuç veri/geritest.json'a yazılır; calistir.py ve panel bunu okur.

Emir defteri (51-60), 15 dakikalık mum (9) ve CoinGecko (63-64) botlarının geçmiş verisi olmadığından test
edilemez; ağırlıklı kuralda etkileri sıfırdır. Bunları canlı bot karnesi (botlar/bot_karne.py) ölçer.

Ayarlar: GERITEST_COIN (varsayılan 60), GERITEST_SAAT (saatlik mum sayısı, varsayılan 12000 ≈ 16 ay),
GERITEST_ADIM (kaç saatte bir ölçüm, varsayılan 1: her saat; böylece sonuç ölçümlerin hangi saatlere denk
geldiğine bağlı kalmaz — 4 saatte bir ölçümle saat 1 kayınca seçilen kural değişebiliyordu).
"""
import bisect
import datetime
import json
import math
import os
import pathlib
import sys
import time

from botlar import tum_botlar, GENEL_BOTLAR, karne, kesin, bot_karne, icra, portfoy
from botlar.ortak import Genel, Veri, Mum, VeriYok, binance, json_getir, atr_seri, evren

KOK = pathlib.Path(__file__).resolve().parent
VERI = KOK / "veri"
SAAT, GUN = 3_600_000, 86_400_000
VADE = 24             # saat: AL kararının değerlendirildiği süre (karne ile aynı)
KESIN_VADE = 72       # saat: Kesin AL hedef/stop takibi (kesin.py ile aynı)
ADIM = int(os.environ.get("GERITEST_ADIM", 1))  # kaç saatte bir ölçüm (1: her saat — sonuç ölçüm saatine bağlı kalmaz)
ISINMA = 500          # ilk ölçümden önce gereken saatlik mum (canlıda botlar 500 mum görür)
ILK_EGITIM = 0.4      # dönem dönem sınavda ilk %40 yalnızca öğrenme
KAT = 4               # sınama dönemi sayısı (her biri yalnızca kendinden önceki veriyle öğrenilen kuralla sınanır)
ADAYLAR = ("agirlikli", "rejimli")  # eşit kurala karşı yarışan karar kuralları
REJIM_EN_AZ_GUN = 30  # bir BTC rejimi için ayrı ağırlık öğrenmek için gereken en az gün
DONEM_EN_AZ = 30      # tutarlılıkta bir dilimin sayılması için en az sinyal
KUME = 2 * GUN        # anlamlılık testinde aynı kümeye giren süre (aynı günlerin coinleri birlikte hareket eder)
EN_AZ_N = 50          # bir sinyal türünün değerlendirilmesi için en az gözlem
EN_AZ_KUME = 10
Z_ESIK = 2.0          # ağırlık için en az anlamlılık; ağırlık = fark × (1 - (2/z)²) ile küçültülür
KODLAR = "UuDd"   # yönlü görüşler; "!" = yönsüz dikkat uyarısı (ör. "sert hareket gelebilir")
# Kesin AL çıkış seçenekleri (hedef, zarar-durdur) × günlük ATR. İlki varsayılan; ağırlıklı Kesin AL için
# öğrenme döneminde en iyisi seçilir, sınama döneminde doğrulanır.
CIKISLAR = [(1.0, 0.5), (1.0, 1.0), (1.5, 1.0), (0.5, 0.5)]
TEST_EDILEMEZ = set(range(51, 61)) | {9, 61, 62, 63, 64, 70}
YONSUZ_IDDIA = bot_karne.YONSUZ_IDDIA  # yön söylemeyen dikkat botlarının iddiası (canlı karneyle ortak)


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
    return veriler, []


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
    sonuc = _kesin_icra(m, j, fiyat, atr, hedef_atr, stop_atr)
    return sonuc[:2] if sonuc else (None, None)


def _kesin_icra(m, j, fiyat, atr, hedef, stop):
    bas = m[j].t + SAAT
    sonuc = icra.cikis(m[j + 1:j + 1 + KESIN_VADE], bas, bas + KESIN_VADE * SAAT,
                       fiyat + hedef * atr, fiyat - stop * atr)
    return (sonuc[0], (sonuc[1] / fiyat - 1) * 100, sonuc[2], sonuc[1]) if sonuc else None


def karar_gorusleri(v, botlar):
    """Pure, closed-candle inputs available in both live and historical runs."""
    sonuc = {}
    for no, _, _, f in botlar:
        if no not in TEST_EDILEMEZ:
            try:
                sonuc[no] = f(v, {})
            except Exception:
                # Display/diagnostics run separately, including live-only bots.
                pass
    return sonuc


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
        gelecek = m[j + 1:j + 1 + VADE]
        if gelecek[-1].t != T + (VADE - 1) * SAAT or any(
                b.t - a.t != SAAT for a, b in zip(m[j:j+1] + gelecek, gelecek)):
            continue
        genel.an(T)
        v = genel.veri(sembol)
        gorusler = karar_gorusleri(v, botlar)
        kodlar = [bot_karne.kodla(gorusler.get(no)) for no, _, _, _ in botlar]
        fiyat = m[j].c
        try:
            atr = atr_seri(v.mumlar("1d"))[-1] or 0.0
        except VeriYok:
            atr = 0.0
        kc = [(_kesin_icra(m, j, fiyat, atr, h, s) if atr else None) or (None, None)
              for h, s in CIKISLAR]
        aralik, rv = bot_karne.volatilite(gelecek, fiyat)
        out.append({"s": sembol, "T": T, "k": "".join(kodlar),
                    "r": (m[j + VADE].c / fiyat - 1) * 100,
                    "kc": kc, "fiyat": fiyat, "aralik": aralik, "rv": rv,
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
    z = bot_karne.z_degeri(fark, var, len(kumeler))
    getiri = sum(max(-30.0, min(30.0, x["r"])) for x in secilen) / n
    return {"n": n, "kume": len(kumeler), "isabet": oran, "fark": fark, "z": z, "getiri": getiri}


def _agirlik(s):
    """Anlamlı farka verilen ağırlık (yüzde puan), anlamlılığa göre küçültülmüş; anlamsızsa 0."""
    if s["n"] >= EN_AZ_N and s["kume"] >= EN_AZ_KUME and abs(s["z"]) > Z_ESIK:
        return s["fark"] * 100 * (1 - (Z_ESIK / s["z"]) ** 2)
    return 0.0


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
    z = bot_karne.z_degeri(ort - taban_hareket, var, len(kumeler))
    return {"n": n, "kume": len(kumeler), "oran": ort / taban_hareket if taban_hareket else 1.0, "z": z,
            "agirlik": 0.0}


def agirlik_hesapla(noktalar, nolar):
    """Her bot ve görüş türü için istatistik ve ağırlık (yükseliş olasılığına katkı, yüzde puan).
    Ağırlık yalnızca fark tesadüften anlamlı şekilde ayrışıyorsa verilir ve anlamlılığa göre küçültülür."""
    taban = sum(map(_yukseldi, noktalar)) / len(noktalar)
    hareketli = [x for x in noktalar if x["atr"]]
    taban_hareket = sum(map(_hareket, hareketli)) / max(1, len(hareketli))
    taban_vol = {a: _ort([x for x in noktalar if a in x], lambda x: x[a])
                 for a in ("aralik", "rv")}
    ist, agirlik = {}, {}
    sirali = [(i, no) for i, no in enumerate(nolar) if no not in TEST_EDILEMEZ]
    gruplar = {no: {k: [] for k in KODLAR + "!"} for _, no in sirali}
    for x in noktalar:
        k = x["k"]
        for i, no in sirali:
            g = gruplar[no].get(k[i])
            if g is not None:
                g.append(x)
    for _, no in sirali:
        ist[no] = {}
        for k in KODLAR:
            s = _istatistik(gruplar[no][k], taban)
            w = _agirlik(s) if s["n"] else 0.0
            s["agirlik"] = round(w, 3)
            ist[no][k] = s
            if w:
                agirlik.setdefault(str(no), {})[k] = round(w, 3)
        if gruplar[no]["!"]:
            ist[no]["!"] = _hareket_istatistigi(gruplar[no]["!"], taban_hareket)
            for a, taban_deger in taban_vol.items():
                degerler = [x[a] for x in gruplar[no]["!"] if a in x]
                ort = sum(degerler) / len(degerler) if degerler else None
                ist[no]["!"][a] = {"n": len(degerler), "ortalama": ort, "taban": taban_deger,
                                    "oran": ort / taban_deger if ort is not None and taban_deger else None}
    return taban, ist, agirlik


# ------------------------------------------------------------------ piyasa rejimi (BTC boğa / ayı)

def _rejim_indeksi(nolar):
    return nolar.index(karne.REJIM_BOTU) if karne.REJIM_BOTU in nolar else None


def nokta_rejimi(x, i73):
    """Ölçüm anındaki BTC rejimi, canlı karardaki gibi 73 numaralı botun görüşünden."""
    c = x["k"][i73] if i73 is not None else "x"
    return "yukari" if c in "Uu" else "asagi" if c in "Dd" else "yok"


def model_ogren(noktalar, nolar):
    """Bir öğrenme döneminden ağırlıklar: tüm dönem için ve her BTC rejimi için ayrı.
    Rejim ağırlıkları rejimin kendi taban oranına göredir; rejimin kendi etkisi (ör. boğada her şey daha çok
    yükseliyor) 'taban' olarak ayrıca, aynı anlamlılık şartıyla eklenir."""
    taban, ist, agirlik = agirlik_hesapla(noktalar, nolar)
    i73 = _rejim_indeksi(nolar)
    gruplar = {}
    for x in noktalar:
        gruplar.setdefault(nokta_rejimi(x, i73), []).append(x)
    r_agirlik, r_taban, bilgi = {}, {}, {}
    for r, g in sorted(gruplar.items()):
        s = _istatistik(g, taban)
        gun = len({x["T"] // GUN for x in g})
        bilgi[r] = {"nokta": len(g), "gun": gun, "taban": round(s["isabet"] * 100, 2)}
        if gun < REJIM_EN_AZ_GUN:
            continue  # bu rejim için yeterli geçmiş yok: canlıda genel ağırlıklar kullanılır
        r_taban[r] = round(_agirlik(s), 3)
        r_agirlik[r] = agirlik_hesapla(g, nolar)[2]
    return {"taban": taban, "ist": ist, "agirlik": agirlik,
            "rejim": {"agirlik": r_agirlik, "taban": r_taban}, "rejim_bilgi": bilgi}


# ------------------------------------------------------------------ karar kuralları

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


def _skorlayici(nolar, agirlik):
    """agirlikli_skor'un hızlı hâli: yalnızca ağırlığı olan botlara bakar."""
    liste = [(i, agirlik[str(no)]) for i, no in enumerate(nolar) if str(no) in agirlik]
    return lambda k: sum(w.get(k[i], 0.0) for i, w in liste)


def kodlar_sozlugu(x, nolar):
    """Kesin AL kriterleri için coin botlarının yönlü görüşleri {no: kod} (canlıdaki gibi)."""
    return {no: c for no, c in zip(nolar, x["k"]) if c in KODLAR and no not in GENEL_BOTLAR}


def _yuzdelik(degerler, oran):
    """Değerlerin üst 'oran' kısmının alt sınırı."""
    if not degerler:
        return math.inf
    d = sorted(degerler)
    i = min(len(d) - 1, max(0, int(math.ceil(len(d) * (1 - oran))) - 1))
    return d[i]


def _hazirla(noktalar, nolar, model):
    """Her ölçüm için eşit kural puanı (y, a), ağırlıklı skor (sk) ve rejime göre skor (skr).
    Skorlar canlı karardaki (karne.karar) gibi 2 ondalığa yuvarlanır; eşikler de bu değerlerden seçilir."""
    i73 = _rejim_indeksi(nolar)
    genel = _skorlayici(nolar, model["agirlik"])
    rj = model["rejim"]
    rejimler = {r: (rj["taban"].get(r, 0.0), _skorlayici(nolar, a)) for r, a in rj["agirlik"].items()}
    for x in noktalar:
        x["y"], x["a"] = esit_puani(x["k"], nolar)
        x["sk"] = round(genel(x["k"]), 2)
        r = rejimler.get(nokta_rejimi(x, i73))
        x["skr"] = round(r[0] + r[1](x["k"]), 2) if r else x["sk"]


def _anahtar(kural):
    """AL kuralının kullandığı skor: rejimli → skr, diğerleri → sk (canlıda karne.karar'ın 4. değeri)."""
    return "skr" if kural["al"]["secilen"] == "rejimli" else "sk"


def _al_karari(x, kural):
    al = kural["al"]
    if al["secilen"] == "esit" or (al["secilen"] == "agirlikli" and not kural.get("agirlik")):
        return karne.esit_al(x["y"], x["a"])
    return x[_anahtar(kural)] >= al["esik"]


def _kesin_mi(x, kural, nolar):
    if not _al_karari(x, kural) or x["h"] < kesin.EN_AZ_HACIM_USD or not kesin.EN_AZ_ATR_ORANI <= x["atr"] <= kesin.EN_FAZLA_ATR_ORANI:
        return False  # hızlı eleme; asıl karar aşağıda canlıdaki fonksiyonla verilir
    k = ("AL", x["y"], x["a"], x[_anahtar(kural)])
    return not kesin.kosullar(kodlar_sozlugu(x, nolar), k, x["h"], x["atr"], kural)


def kurallari_ogren(noktalar, nolar, model, al_secilen="agirlikli", kesin_secilen="agirlikli", hazirla=True):
    """Skor eşiklerini, eşit kuralın ürettiği sinyal sıklığına eşit olacak şekilde seçer
    (böylece karşılaştırma adil olur: aynı sayıda sinyalden hangisi daha isabetli?)."""
    if hazirla:
        _hazirla(noktalar, nolar, model)
    esit = {"al": {"secilen": "esit"}, "kesin": {"secilen": "esit"}}
    kural = {"agirlik": model["agirlik"], "rejim": model["rejim"], "al": {"secilen": al_secilen},
             "kesin": {"secilen": "esit"}}
    anahtar = _anahtar(kural)
    al_sikligi = sum(1 for x in noktalar if karne.esit_al(x["y"], x["a"])) / len(noktalar)
    al_esik = max(0.5, _yuzdelik([x[anahtar] for x in noktalar], max(al_sikligi, 0.02)))
    kural["al"]["esik"] = round(al_esik, 2)
    kesin_sikligi = sum(1 for x in noktalar if _kesin_mi(x, esit, nolar)) / len(noktalar)
    i23 = nolar.index(23) if 23 in nolar else None
    uygun = [x[anahtar] for x in noktalar if _al_karari(x, kural) and (i23 is None or x["k"][i23] != "D")
             and x["h"] >= kesin.EN_AZ_HACIM_USD and kesin.EN_AZ_ATR_ORANI <= x["atr"] <= kesin.EN_FAZLA_ATR_ORANI]
    kesin_esik = max(al_esik, _yuzdelik(uygun, max(kesin_sikligi, 0.005) * len(noktalar) / max(1, len(uygun))))
    kesin_esik = min(kesin_esik, 1e6)  # uygun ölçüm yoksa sonsuz olmasın (JSON'a yazılamaz)
    kural["kesin"] = {"secilen": kesin_secilen, "esik": round(kesin_esik, 2),
                      "hedef_atr": kesin.HEDEF_ATR, "stop_atr": kesin.STOP_ATR}
    return kural


def _cikis(kural):
    kk = kural["kesin"]
    c = (kk.get("hedef_atr", kesin.HEDEF_ATR), kk.get("stop_atr", kesin.STOP_ATR))
    return CIKISLAR.index(c) if c in CIKISLAR else 0


def _cikis_sec(noktalar, kural, nolar, maliyet=icra.Kosullar()):
    """Ağırlıklı Kesin AL sinyalleri için ortalama getirisi en yüksek çıkış (hedef/stop) seçeneği."""
    ks = [x for x in noktalar if _kesin_mi(x, kural, nolar)]
    en_iyi, en_iyi_ort = 0, -math.inf
    for i in range(len(CIKISLAR)):
        g = [r[1] for r in _kesin_sonuclari(ks, {**kural, "kesin": {
            **kural["kesin"], "hedef_atr": CIKISLAR[i][0], "stop_atr": CIKISLAR[i][1]}},
            nolar, maliyet)]
        if len(g) >= 20 and sum(g) / len(g) > en_iyi_ort:
            en_iyi, en_iyi_ort = i, sum(g) / len(g)
    return en_iyi


def _ort(liste, f):
    return round(sum(f(x) for x in liste) / len(liste), 3) if liste else None


def _getiri(x):
    return max(-30.0, min(30.0, x["r"]))


def _standart_hata(liste, f):
    """Ortalamanın kümelenmiş standart hatası (aynı 2 günün ölçümleri birlikte hareket ettiği için küme küme)."""
    n = len(liste)
    if n < 2:
        return None
    ort = sum(map(f, liste)) / n
    kumeler = {}
    for x in liste:
        kumeler[x["T"] // KUME] = kumeler.get(x["T"] // KUME, 0.0) + f(x) - ort
    return round(math.sqrt(sum(v * v for v in kumeler.values())) / n, 3)


def _al_ozeti(al, toplam, taban):
    """AL sinyallerinin sonucu: adet, sıklık, isabet (%), taban (%), ortalama 24 saatlik getiri ve standart hatası."""
    return {"adet": len(al), "siklik": round(len(al) / toplam * 100, 2) if toplam else 0,
            "isabet": _ort(al, lambda x: _yukseldi(x) * 100), "taban": round(taban * 100, 2),
            "ort_getiri": _ort(al, _getiri), "ss": _standart_hata(al, _getiri)}


def _kesin_ozeti(sonuclar):
    """sonuclar: [(HEDEF/STOP/SURE, getiri %, zaman)]. isabet = önce hedefe değenlerin hedef+stop'a oranı;
    kazanan = kârla kapananların oranı (süre dolunca kapananlar dahil); gun = sinyal çıkan farklı gün sayısı
    (sinyaller sert düşüş günlerinde birçok coinde birden çıktığı için bağımsız örnek sayısına daha yakındır)."""
    h = sum(1 for x in sonuclar if x[0] == "HEDEF")
    st = sum(1 for x in sonuclar if x[0] == "STOP")
    return {"adet": len(sonuclar), "hedef": h, "stop": st, "sure": len(sonuclar) - h - st,
            "isabet": round(h / (h + st) * 100, 1) if h + st else None,
            "kazanan": round(sum(1 for x in sonuclar if x[1] > 0) / len(sonuclar) * 100, 1) if sonuclar else None,
            "gun": len({x[2] // GUN for x in sonuclar if len(x) > 2}),
            "ort_getiri": _ort(sonuclar, lambda x: x[1])}


def _kesin_sonuclari(noktalar, kural, nolar, maliyet=icra.Kosullar()):
    """Kesin AL sinyallerinin sonuçları. Canlıdaki gibi bir coinde açık sinyal varken (72 saat) yenisi sayılmaz;
    yoksa her saat aynı coin için tekrar tekrar sayılan, sonuçları neredeyse aynı sinyaller güveni şişirirdi."""
    c, son, out = _cikis(kural), {}, []
    for x in noktalar:  # zaman sırasıyla
        if x["kc"][c][0] and x["T"] >= son.get(x["s"], -math.inf) and _kesin_mi(x, kural, nolar):
            sonuc = x["kc"][c]
            out.append((sonuc[0], maliyet.net(1, 1 + sonuc[1] / 100), x["T"]))
            son[x["s"]] = sonuc[2] if len(sonuc) > 2 else x["T"] + KESIN_VADE * SAAT
    return out


def basarim(noktalar, kural, nolar):
    """Bir kuralın AL ve Kesin AL sinyallerinin sonuçları (ölçümler _hazirla ile hazırlanmış olmalı)."""
    taban = sum(map(_yukseldi, noktalar)) / len(noktalar) if noktalar else 0
    c = _cikis(kural)
    return {"al": _al_ozeti([x for x in noktalar if _al_karari(x, kural)], len(noktalar), taban),
            "kesin": {**_kesin_ozeti(_kesin_sonuclari(noktalar, kural, nolar)),
                      "hedef_atr": CIKISLAR[c][0], "stop_atr": CIKISLAR[c][1]}}


def _daha_iyi_al(a, e, en_az=30):
    """a kuralının AL sinyalleri e kuralınınkinden daha iyi mi? Daha isabetli ve getirisi anlamlı şekilde düşük değil:
    fark, iki ortalamanın birleşik standart hatasından büyük bir kayıp değilse. (Yalnızca "getiri ≥" aransaydı
    yüzde 0,01'lik gürültü farkı seçimi tersine çevirebiliyordu.)"""
    if a["adet"] < en_az or a["isabet"] is None:
        return False
    if e["adet"] < en_az or e["isabet"] is None:
        return a["isabet"] > a["taban"]
    pay = math.hypot(a.get("ss") or 0.0, e.get("ss") or 0.0)
    return a["isabet"] > e["isabet"] and (a["ort_getiri"] or 0) >= (e["ort_getiri"] or 0) - pay


def _donemde_daha_isabetli(a, e, en_az=10):
    """Tek bir sınama döneminde aday AL kuralı eşit oydan daha isabetli mi? Getiri burada aranmaz: ~2,5 aylık bir
    dönemde ortalama getiri birkaç büyük hareketle belirlenir ve çok gürültülüdür; getiri şartı birleşik sonuçta aranır."""
    if a["adet"] < en_az or a["isabet"] is None:
        return False
    if e["adet"] < en_az or e["isabet"] is None:
        return a["isabet"] > a["taban"]
    return a["isabet"] > e["isabet"]


def _daha_iyi_kesin(a, e, en_az=20):
    if a["adet"] < en_az or a["ort_getiri"] is None or a["ort_getiri"] <= 0:
        return False
    return e["adet"] < en_az // 2 or e["ort_getiri"] is None or a["ort_getiri"] > e["ort_getiri"]


def _kesin_karli(toplam, donemler, en_az=20):
    """Kesin AL kuralı canlıda kullanılabilir mi: toplamda en az 20 sinyal ve ortalama kâr, dönemlerin çoğunda kâr."""
    if toplam["adet"] < en_az or not toplam["ort_getiri"] or toplam["ort_getiri"] <= 0:
        return False
    karli = sum(1 for d in donemler if d["adet"] >= 5 and (d["ort_getiri"] or 0) > 0)
    return karli * 2 > len(donemler)


def bot_karari(ist_bot, no=None):
    """Botun geçmiş performansına göre kısa hüküm (canlı karne de aynı mantığı kullanır)."""
    return bot_karne.hukum(ist_bot, no, EN_AZ_N, EN_AZ_KUME, Z_ESIK)


# ------------------------------------------------------------------ dönem dönem sınav (walk-forward)

def donemler(noktalar):
    """Sınama dönemleri: ilk %40 yalnızca öğrenme; kalan süre KAT eşit parçaya bölünür. [(başlangıç, bitiş)]"""
    zamanlar = sorted({x["T"] for x in noktalar})
    n = len(zamanlar)
    sinir = [zamanlar[min(n - 1, int(n * (ILK_EGITIM + (1 - ILK_EGITIM) * f / KAT)))] for f in range(KAT)]
    sinir.append(zamanlar[-1] + 1)
    return [(sinir[f], sinir[f + 1]) for f in range(KAT) if sinir[f] < sinir[f + 1]]


def ileri_dogrulama(noktalar, nolar, maliyet=icra.Kosullar()):
    """Her dönem için: yalnızca o döneme kadarki veriyle öğren, hiç görmediği o dönemde sına.
    Adayların (eşit, ağırlıklı, rejimli) tüm sınama dönemlerindeki sinyalleri birleştirilip karşılaştırılır;
    bir aday ancak birleşik sonuçta eşit kuraldan daha iyiyse (daha isabetli ve en az onun kadar getirili) VE
    dönemlerin çoğunda daha isabetliyse seçilir."""
    katlar, hazirlik = [], []
    havuz = {c: [] for c in ("esit",) + ADAYLAR}
    sinama_toplam = sinama_yukselen = 0
    for bas, bit in donemler(noktalar):
        egitim = [x for x in noktalar if x["T"] + VADE * SAAT <= bas]  # sonucu sınamaya taşan ölçüm öğrenilmez
        sinama = [x for x in noktalar if bas <= x["T"] and x["T"] + VADE * SAAT <= bit and x["T"] < bit]
        if len(egitim) < 200 or not sinama:
            continue
        model = model_ogren(egitim, nolar)
        _hazirla(egitim, nolar, model)
        kurallar = {"esit": {"al": {"secilen": "esit"}, "kesin": {"secilen": "esit"}}}
        for c in ADAYLAR:
            kurallar[c] = kurallari_ogren(egitim, nolar, model, c, "esit", hazirla=False)
        _hazirla(sinama, nolar, model)
        yukselen = sum(map(_yukseldi, sinama))
        sinama_toplam += len(sinama)
        sinama_yukselen += yukselen
        kat = {"bas": bas, "bit": bit, "egitim": len(egitim), "nokta": len(sinama),
               "taban": round(yukselen / len(sinama) * 100, 2), "al": {}}
        for c, kural in kurallar.items():
            al = [x for x in sinama if _al_karari(x, kural)]
            havuz[c] += al
            kat["al"][c] = _al_ozeti(al, len(sinama), yukselen / len(sinama))
        if "fiyat" in sinama[0]:
            portfoy_noktalari = [x for x in noktalar if bas <= x["T"] <= bit]
            _hazirla(portfoy_noktalari, nolar, model)
            kat["al_portfoy"] = {ad: portfoy.simulasyon(
                portfoy_noktalari, lambda x: _al_karari(x, kural), VADE, maliyet, bas, bit)
                for ad, kural in kurallar.items()}
        katlar.append(kat)
        hazirlik.append((egitim, sinama, model))
    if not katlar:
        raise SystemExit("Dönem dönem sınav için yeterli geçmiş yok")
    taban = sinama_yukselen / sinama_toplam
    al = {c: _al_ozeti(liste, sinama_toplam, taban) for c, liste in havuz.items()}
    kazanma = {c: sum(1 for k in katlar if _donemde_daha_isabetli(k["al"][c], k["al"]["esit"])) for c in ADAYLAR}
    uygun = [c for c in ADAYLAR if _daha_iyi_al(al[c], al["esit"]) and kazanma[c] * 2 > len(katlar)]
    if "rejimli" in uygun and ("agirlikli" not in uygun or _daha_iyi_al(al["rejimli"], al["agirlikli"])):
        al_secilen = "rejimli"  # daha karmaşık kural, ancak ağırlıklıyı da geçerse
    else:
        al_secilen = "agirlikli" if "agirlikli" in uygun else "esit"

    # Kesin AL: seçilen AL kuralı üzerinde (Kesin AL için önce karar AL olmalı) eşit kriterler mi, skor eşiği mi?
    havuz_k = {"esit": [], "agirlikli": []}
    for kat, (egitim, sinama, model) in zip(katlar, hazirlik):
        _hazirla(egitim, nolar, model)
        k_agir = kurallari_ogren(egitim, nolar, model, al_secilen, "agirlikli", hazirla=False)
        k_esit = {**k_agir, "kesin": {**k_agir["kesin"], "secilen": "esit"}}
        kesin_egitim = olgun(egitim, kat["bas"], KESIN_VADE)
        kat["kesin_egitim"] = len(kesin_egitim)
        cikis = CIKISLAR[_cikis_sec(kesin_egitim, k_agir, nolar, maliyet)]  # çıkış (hedef/stop) öğrenme döneminde seçilir
        k_agir["kesin"].update(hedef_atr=cikis[0], stop_atr=cikis[1])
        _hazirla(sinama, nolar, model)
        kat["kesin"] = {}
        for ad, kural in (("esit", k_esit), ("agirlikli", k_agir)):
            liste = _kesin_sonuclari(olgun(sinama, kat["bit"], KESIN_VADE), kural, nolar, maliyet)
            havuz_k[ad] += liste
            c = _cikis(kural)
            ozet = {**_kesin_ozeti(liste), "hedef_atr": CIKISLAR[c][0], "stop_atr": CIKISLAR[c][1]}
            if "fiyat" in sinama[0]:
                ozet["portfoy"] = portfoy.simulasyon(sinama, lambda x: _kesin_mi(x, kural, nolar),
                                                      KESIN_VADE, maliyet, kat["bas"], kat["bit"], c)
            kat["kesin"][ad] = ozet
    kesin_ist = {ad: _kesin_ozeti(liste) for ad, liste in havuz_k.items()}
    kesin_ist["agirlikli"]["cikislar"] = [[k["kesin"]["agirlikli"]["hedef_atr"], k["kesin"]["agirlikli"]["stop_atr"]]
                                          for k in katlar]
    k_kazanma = sum(1 for k in katlar if _daha_iyi_kesin(k["kesin"]["agirlikli"], k["kesin"]["esit"], en_az=5))
    uygun_k = [ad for ad in havuz_k if _kesin_karli(
        kesin_ist[ad], [k["kesin"][ad] for k in katlar])
        and sum(1 for k in katlar if k["kesin"][ad].get("portfoy", {}).get(
            "net_getiri", k["kesin"][ad]["ort_getiri"] or 0) > 0) * 2 > len(katlar)]
    kesin_secilen = max(uygun_k, key=lambda ad: kesin_ist[ad]["ort_getiri"], default="yok")
    return {
        "katlar": katlar, "sinama_nokta": sinama_toplam,
        "al": {**al, "secilen": al_secilen, "kazanma": kazanma},
        "kesin": {**kesin_ist, "secilen": kesin_secilen, "kazanma": k_kazanma},
    }


def donem_tutarliligi(noktalar, nolar, parca=KAT):
    """Her bot ve görüş türü için dönemi 'parca' eşit zaman dilimine bölüp her dilimde tabandan farkı (yüzde puan)
    hesaplar. Bir sinyal gerçekten işe yarıyorsa farkın işareti dilimlerin çoğunda aynı olmalı."""
    zamanlar = sorted({x["T"] for x in noktalar})
    sinir = [zamanlar[int(len(zamanlar) * f / parca)] for f in range(1, parca)]
    sayac = [[{} for _ in nolar] for _ in range(parca)]
    taban = [[0, 0] for _ in range(parca)]
    for x in noktalar:
        d = bisect.bisect_right(sinir, x["T"])
        u = 1 if x["r"] > 0 else 0
        taban[d][0] += 1
        taban[d][1] += u
        satir = sayac[d]
        for i, c in enumerate(x["k"]):
            if c in KODLAR:
                s = satir[i].get(c)
                if s is None:
                    satir[i][c] = [1, u]
                else:
                    s[0] += 1
                    s[1] += u
    out = {}
    for i, no in enumerate(nolar):
        for k in KODLAR:
            dilim = []
            for d in range(parca):
                n, u = sayac[d][i].get(k, (0, 0))
                dilim.append(round((u / n - taban[d][1] / taban[d][0]) * 100, 1)
                             if n >= DONEM_EN_AZ and taban[d][0] else None)
            if any(v is not None for v in dilim):
                out.setdefault(no, {})[k] = dilim
    return out


def olgun(noktalar, sinir, vade):
    return [x for x in noktalar if x["T"] + vade * SAAT <= sinir]


def bagimsiz_sinir(noktalar):
    zamanlar = sorted({x["T"] for x in noktalar})
    return zamanlar[int(len(zamanlar) * .8)]


def portfoy_test(noktalar, nolar, kural, maliyet, bas, bit):
    _hazirla(noktalar, nolar, kural)
    return {
        "al": portfoy.simulasyon(noktalar, lambda x: _al_karari(x, kural), VADE, maliyet, bas, bit),
        "kesin": portfoy.simulasyon(noktalar, lambda x: _kesin_mi(x, kural, nolar),
                                   KESIN_VADE, maliyet, bas, bit, _cikis(kural)),
    }


def analiz(noktalar, nolar, maliyet=icra.Kosullar()):
    """First 80% for selection, last 20% frozen and for evaluation only."""
    sinir = bagimsiz_sinir(noktalar)
    gelistirme = olgun(noktalar, sinir, VADE)
    dogrulama = ileri_dogrulama(gelistirme, nolar, maliyet)
    al_secilen, kesin_secilen = dogrulama["al"]["secilen"], dogrulama["kesin"]["secilen"]
    model = model_ogren(gelistirme, nolar)
    adaylar = {}
    for ad in ("esit", "agirlikli"):
        aday = kurallari_ogren(gelistirme, nolar, model, al_secilen, ad)
        if ad == "agirlikli":
            cikis = CIKISLAR[_cikis_sec(olgun(gelistirme, sinir, KESIN_VADE), aday, nolar, maliyet)]
            aday["kesin"].update(hedef_atr=cikis[0], stop_atr=cikis[1])
        adaylar[ad] = aday
    kural = {**adaylar.get(kesin_secilen, adaylar["esit"])}
    kural["kesin"] = {**kural["kesin"], "secilen": kesin_secilen}
    kural.update(model_surumu=karne.MODEL_SURUMU, maliyet=vars_maliyet(maliyet),
                 egitim_bit_ms=sinir)
    oos = [x for x in noktalar if x["T"] >= sinir]
    bagimsiz = portfoy_test(oos, nolar, kural, maliyet, sinir, noktalar[-1]["T"])
    oos_adaylar = {ad: {**portfoy_test(oos, nolar, aday, maliyet, sinir, noktalar[-1]["T"])["kesin"],
                        "hedef_atr": aday["kesin"]["hedef_atr"], "stop_atr": aday["kesin"]["stop_atr"]}
                   for ad, aday in adaylar.items()}
    secim = kesin_secilen
    kabul = secim != "yok" and bagimsiz["kesin"]["islem"] >= 20 and bagimsiz["kesin"]["net_getiri"] > 0
    if not kabul:
        kural["kesin"]["secilen"] = "yok"
    kural.update(karne.kimlik(kural))
    return {"taban": model["taban"], "ist": model["ist"], "kural": kural, "rejim": model["rejim_bilgi"],
            "dogrulama": dogrulama, "tutarlilik": donem_tutarliligi(gelistirme, nolar), "oos_bas": sinir,
            "bagimsiz": {"bas": sinir, "bit": noktalar[-1]["T"], "aday": secim,
                        "kesin_kabul": kabul, "adaylar": oos_adaylar, **bagimsiz}}


def vars_maliyet(maliyet):
    from dataclasses import asdict
    return asdict(maliyet)


def _ana_kod(kodlar):
    """Botun en önemli yönlü sinyali: ağırlığı olan, yoksa en anlamlı (panel ve denetçi de aynı sırayı kullanır)."""
    yonlu = [(k, s) for k, s in kodlar.items() if k != "!"]
    if not yonlu:
        return None
    return max(yonlu, key=lambda x: (abs(x[1].get("agirlik", 0)) > 0, abs(x[1]["z"])))[0]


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
                kodlar[k] = {**s, "oran": round(s["oran"], 2), "z": round(s["z"], 2)}
            elif s.get("n"):
                kodlar[k] = {"n": s["n"], "isabet": round(s["isabet"] * 100, 1), "fark": round(s["fark"] * 100, 1),
                             "z": round(s["z"], 2), "getiri": round(s["getiri"], 2), "agirlik": s["agirlik"]}
                d = sonuc["tutarlilik"].get(no, {}).get(k)
                if d:
                    kodlar[k]["donem"] = d
        b = {"test": True, "olcum": len(gecerli),
             "uyari_orani": round(uyari / len(gecerli) * 100, 1) if gecerli else None,
             "gorus_orani": round(gorus / len(gecerli) * 100, 1) if gecerli else None,
             "kodlar": kodlar, "hukum": bot_karari(sonuc["ist"][no], no)}
        ana = _ana_kod(kodlar)
        if ana and kodlar[ana].get("donem"):
            gecerli_d = [v for v in kodlar[ana]["donem"] if v is not None]
            b["tutarlilik"] = [sum(1 for v in gecerli_d if (v > 0) == (kodlar[ana]["fark"] > 0)), len(gecerli_d)]
        botlar[str(no)] = b
    d = sonuc["dogrulama"]
    katlar = [{**k, "bas": iso(k["bas"]), "bit": iso(min(k["bit"], noktalar[-1]["T"]))} for k in d["katlar"]]
    return {
        "guncelleme": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "sure_sn": round(sure),
        "donem": {"bas": iso(noktalar[0]["T"]), "bit": iso(noktalar[-1]["T"]), "coin": coin_sayisi,
                  "nokta": len(noktalar), "adim_saat": ADIM, "vade_saat": VADE,
                  "gun": round((noktalar[-1]["T"] - noktalar[0]["T"]) / GUN),
                  "ilk_egitim_bit": katlar[0]["bas"], "kat": len(katlar), "sinama_nokta": d["sinama_nokta"]},
        "taban": round(sonuc["taban"] * 100, 2),
        "rejim": sonuc["rejim"],
        "botlar": botlar,
        "kural": sonuc["kural"],
        "karsilastirma": {"al": d["al"], "kesin": {**d["kesin"], "secilen": sonuc["kural"]["kesin"]["secilen"]}},
        "katlar": katlar,
        "test_edilemeyen": sorted(TEST_EDILEMEZ - {70}),
        "bagimsiz": sonuc["bagimsiz"],
    }


def ozet_yaz(r, adlar):
    k = r["karsilastirma"]
    print(f"Dönem {r['donem']['bas']} → {r['donem']['bit']} ({r['donem']['gun']} gün), {r['donem']['coin']} coin, "
          f"{r['donem']['nokta']} ölçüm, taban yükselme oranı %{r['taban']}")
    print("BTC rejimleri:", r["rejim"])
    print(f"Dönem dönem sınav ({r['donem']['kat']} dönem, ilk öğrenme {r['donem']['ilk_egitim_bit']}'e kadar):")
    for kat in r["katlar"]:
        print(f"  {kat['bas'][:10]} → {kat['bit'][:10]}  taban %{kat['taban']}  " + "  ".join(
            f"{c}: {x['adet']} AL %{x['isabet']} {x['ort_getiri']}" for c, x in kat["al"].items()) +
            "  | kesin " + "  ".join(f"{c}: {x['adet']} %{x['isabet']} {x['ort_getiri']}" for c, x in kat["kesin"].items()))
    for ad, adaylar in (("al", ("esit",) + ADAYLAR), ("kesin", ("esit", "agirlikli"))):
        for kural in adaylar:
            print(f"  {ad.upper():<5} {kural:<9} {k[ad][kural]}")
        print(f"  {ad.upper()} kazanma: {k[ad]['kazanma']} → seçilen kural: {k[ad]['secilen']}")
    print("Bot  hüküm        uyarı%  görüş%  sinyaller (n, isabet, fark, z, ağırlık, dönemler)")
    for no, b in sorted(r["botlar"].items(), key=lambda x: int(x[0])):
        if not b["test"]:
            continue
        parca = "  ".join(f"{kd}:{s['n']},x{s['oran']},{s['z']:+}" if kd == "!" else
                          f"{kd}:{s['n']},{s['isabet']}%,{s['fark']:+},{s['z']:+},{s['agirlik']:+},{s.get('donem')}"
                          for kd, s in b["kodlar"].items())
        print(f"#{no:<3} {b['hukum']:<12} {b['uyari_orani']!s:>6} {b['gorus_orani']!s:>7}  {adlar[int(no)][:24]:<24} "
              f"{b.get('tutarlilik')} {parca}")


def calistir(veriler=None, korku=None, cikti=None, adim=ADIM, is_parcacigi=None, hazir=None, maliyet=None):
    """hazir: önceden hesaplanmış (noktalar, nolar) — testlerde aynı hesabı iki kez yapmamak için."""
    bas = time.time()
    if veriler is None:
        veriler, korku = veri_cek(int(os.environ.get("GERITEST_COIN", 60)),
                                  int(os.environ.get("GERITEST_SAAT", 12000)))
    print(f"{len(veriler)} coinin verisi hazır ({time.time() - bas:.0f} sn). Botlar geçmişte çalıştırılıyor…", flush=True)
    noktalar, nolar = hazir or noktalari_hesapla(veriler, korku or [], adim, is_parcacigi)
    if len(noktalar) < 200:
        raise SystemExit(f"Geri test için yeterli ölçüm yok ({len(noktalar)})")
    print(f"{len(noktalar)} ölçüm ({time.time() - bas:.0f} sn). Analiz ediliyor…", flush=True)
    adlar = {no: ad for no, ad, _, _ in tum_botlar()}
    if maliyet is None:
        varsayilan = vars_maliyet(icra.Kosullar())
        maliyet = icra.Kosullar(**{k: type(v)(os.environ.get("GERITEST_" + k.upper(), v))
                                   for k, v in varsayilan.items()})
    sonuc = analiz(noktalar, nolar, maliyet)
    r = rapor(sonuc, noktalar, nolar, adlar, time.time() - bas, len(veriler))
    yol = cikti or VERI / "geritest.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    ozet_yaz(r, adlar)
    print(f"Bitti: {time.time() - bas:.0f} sn")
    return r


if __name__ == "__main__":
    calistir()
