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
       ortak     — tüm botların görüşleri birlikte öğrenilir (aynı şeyi söyleyen botlar iki kez sayılmaz)
     Bir aday ancak tüm sınama dönemlerinin birleşik sonucunda eşit kuraldan iyiyse (daha isabetli ve getirisi
     standart hata payından fazla düşük değil) VE dönemlerin çoğunda daha isabetliyse canlı kararda kullanılır.
     Kesin AL için ölçü getiridir: birleşik sonuçta kârlı ve eşit kriterlerden iyi olmalı, dönemlerin çoğunda da kârlı
     olmalı. Seçilen Kesin AL kuralı bile kârlı değilse ("yok") canlıda Kesin AL verilmez. Bir coinde açık Kesin AL
     varken (72 saat) yeni sinyal sayılmaz, canlıdaki gibi.
  5. Sonuç veri/geritest.json'a yazılır; calistir.py ve panel bunu okur.

Emir defteri (51-60), 15 dakikalık mum (9) ve CoinGecko (63-64) botlarının geçmiş verisi olmadığından test
edilemez; ağırlıklı kuralda etkileri sıfırdır. Bunları canlı bot karnesi (botlar/bot_karne.py) ölçer.

Ayarlar: GERITEST_COIN (varsayılan 150), GERITEST_SAAT (saatlik mum sayısı, varsayılan 17520 ≈ 2 yıl),
GERITEST_ADIM (kaç saatte bir ölçüm, varsayılan 1: her saat; böylece sonuç ölçümlerin hangi saatlere denk
geldiğine bağlı kalmaz — 4 saatte bir ölçümle saat 1 kayınca seçilen kural değişebiliyordu).
"""
import bisect
import datetime
import json
import math
import statistics
import os
import pathlib
import sys
import time
import re
import urllib.parse
import urllib.request
import zipfile
import io

import strateji
from botlar import tum_botlar, GENEL_BOTLAR, karne, kesin, bot_karne
from botlar.islem import hedef_fiyati
from botlar.ortak import (Genel, Veri, Mum, VeriYok, binance, json_getir, atr_seri, evren, fonlama_gecmisi, KAYNAK_DURUMU,
                          hisse_benzeri, STABIL, HISSE_TOKENLARI, hedefe_degdi, stopa_degdi)

KOK = pathlib.Path(__file__).resolve().parent
VERI = KOK / "veri"
SAAT, GUN = 3_600_000, 86_400_000
VADE = 24             # saat: AL kararının değerlendirildiği süre (karne ile aynı)
KESIN_VADE = 72       # saat: Kesin AL hedef/stop takibi (kesin.py ile aynı)
ISLEM_VADELER = (24, 72)  # saat: işlem simülasyonunda denenen en fazla tutma süreleri
ADIM = int(os.environ.get("GERITEST_ADIM", 1))  # kaç saatte bir ölçüm (1: her saat — sonuç ölçüm saatine bağlı kalmaz)
ISINMA = 500          # ilk ölçümden önce gereken saatlik mum (canlıda botlar 500 mum görür)
ILK_EGITIM = 0.4      # dönem dönem sınavda ilk %40 yalnızca öğrenme
KAT = int(os.environ.get("GERITEST_KAT", 6))  # sınama dönemi sayısı (her biri yalnızca kendinden önceki veriyle öğrenilen kuralla sınanır)
ADAYLAR = ("agirlikli", "rejimli", "ortak")  # eşit kurala karşı yarışan karar kuralları (basitten karmaşığa)
ORTAK_SEYREK = 4      # ortak model her 4 saatte bir ölçümle öğrenilir (ardışık saatler neredeyse aynı bilgiyi taşır)
ORTAK_LAMBDA = (30, 100, 300, 1000, 3000, 10000, 30000)  # denenen düzenlileştirme güçleri
REJIM_EN_AZ_GUN = 30  # bir BTC rejimi için ayrı ağırlık öğrenmek için gereken en az gün
DONEM_EN_AZ = 30      # tutarlılıkta bir dilimin sayılması için en az sinyal
KUME = 2 * GUN        # anlamlılık testinde aynı kümeye giren süre (aynı günlerin coinleri birlikte hareket eder)
EN_AZ_N = 50          # bir sinyal türünün değerlendirilmesi için en az gözlem
EN_AZ_KUME = 10
Z_ESIK = 2.0          # ağırlık için en az anlamlılık; ağırlık = fark × (1 - (2/z)²) ile küçültülür
KODLAR = "UuDd"   # yönlü görüşler; "!" = yönsüz dikkat uyarısı (ör. "sert hareket gelebilir")
# Kesin AL çıkış seçenekleri (hedef, zarar-durdur) × günlük ATR. İlki varsayılan; ağırlıklı Kesin AL için
# öğrenme döneminde en iyisi seçilir, sınama döneminde doğrulanır.
# Kesin AL çıkışları: (hedef ATR, zarar-durdur ATR, en fazla süre saat). Hedef 0 = hedef yok, izleyen stop
# (zarar-durdur, görülen en yüksek fiyatın 'stop ATR' altında yukarı taşınır: kâr koşarken bırakılır).
CIKISLAR = [(1.0, 0.5, 72), (1.0, 1.0, 72), (1.5, 1.0, 72), (0.5, 0.5, 72), (1.0, 1.0, 24), (0.5, 0.5, 24),
            (0, 1.0, 72), (5.0, 3.0, 24)]  # son: AL gibi 24 saat tut, yalnızca 3 ATR acil zarar-durdur
BTC_FILTRELER = (None, -2.0)  # Kesin AL yalnızca BTC son 24 saatte bu yüzdeden fazla düşmediyse (None = filtre yok)
TEST_EDILEMEZ = set(range(51, 61)) | {9, 63, 64, 70}  # 78 artık Binance'in günlük açık pozisyon arşiviyle sınanır
YONSUZ_IDDIA = bot_karne.YONSUZ_IDDIA  # yön söylemeyen dikkat botlarının iddiası (canlı karneyle ortak)


# ------------------------------------------------------------------ geçmiş veri

def mumlar_cek(sembol, aralik, adet, kesim_ms=None):
    adim = SAAT if aralik == "1h" else GUN
    simdi = time.time() * 1000 if kesim_ms is None else kesim_ms
    out, bitis = [], int(simdi // adim) * adim - 1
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
    sonuc = [m for m in out if m.t + adim <= simdi][-adet:]
    if not sonuc or any(b.t <= a.t for a, b in zip(sonuc, sonuc[1:])):
        raise VeriYok(f"{sembol} {aralik} verisi boş veya sırası hatalı")
    return sonuc


def korku_cek():
    d = json_getir("https://api.alternative.me/fng/?limit=0")["data"]
    return sorted((int(x["timestamp"]), int(x["value"])) for x in d)


ARSIV = "https://data.binance.vision/data/futures/um/monthly/fundingRate"


def _arsiv_ay(sembol, yil, ay):
    """Binance'in herkese açık aylık fonlama arşivi (zip içinde CSV): [(t_ms, 8 saatlik eşdeğer %)]."""
    out = []
    for satir in _zip_csv(f"{ARSIV}/{sembol}/{sembol}-fundingRate-{yil}-{ay:02d}.zip"):
        p = satir.split(",")
        if len(p) >= 3 and p[0].strip().isdigit():
            saat = float(p[1] or 8) or 8.0
            out.append((int(p[0]), float(p[2]) * 100 * 8 / saat))
    return out


def fonlama_arsivden(sembol, bas_ms):
    """Geri test için fonlama geçmişi: önce Binance aylık arşivi (hızlı, istek sınırı yok), arşivde henüz olmayan
    son günler Hyperliquid'den. Arşivde coin yoksa tamamen Hyperliquid."""
    simdi = datetime.datetime.now(datetime.timezone.utc)
    t = datetime.datetime.fromtimestamp(bas_ms / 1000, datetime.timezone.utc).replace(day=1)
    out = []
    while (t.year, t.month) < (simdi.year, simdi.month):
        for ad in (sembol, "1000" + sembol):
            try:
                out += _arsiv_ay(ad, t.year, t.month)
                break
            except VeriYok:
                continue
        t = (t + datetime.timedelta(days=32)).replace(day=1)
    out = sorted(x for x in out if x[0] >= bas_ms)
    kalan = out[-1][0] + 1 if out else bas_ms
    try:
        out += [x for x in fonlama_gecmisi(sembol, kalan) if x[0] >= kalan]
    except VeriYok:
        if not out:
            raise
    return out


OI_ARSIV = "https://data.binance.vision/data/futures/um/daily/metrics"


def _zip_csv(url, deneme=3):
    """Arşivden bir zip indirip içindeki CSV satırlarını döndürür (404 → VeriYok)."""
    son = None
    for i in range(deneme):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "coin-bot"}), timeout=30) as r:
                z = zipfile.ZipFile(io.BytesIO(r.read()))
            return z.read(z.namelist()[0]).decode().splitlines()
        except Exception as e:
            son = e
            if "404" in str(e):
                raise VeriYok("arşivde yok")
            time.sleep(2 * (i + 1))
    raise VeriYok(f"{url}: {son}")


def _oi_gun(ad, gun):
    """Binance vadeli günlük 'metrics' arşivi (5 dakikada bir açık pozisyon): saat başı kayıtlar [(t_ms, $)]."""
    out = []
    for satir in _zip_csv(f"{OI_ARSIV}/{ad}/{ad}-metrics-{gun}.zip"):
        p = satir.split(",")
        if len(p) < 4:
            continue
        z = p[0].strip()
        try:
            t = int(z) if z.isdigit() else int(datetime.datetime.strptime(z, "%Y-%m-%d %H:%M:%S").replace(
                tzinfo=datetime.timezone.utc).timestamp() * 1000)
            deger = float(p[3])
        except ValueError:
            continue  # başlık satırı
        if t % SAAT == 0 and deger > 0:
            out.append((t, deger))
    return out


def oi_arsivden(sembol, bas_ms, havuz):
    """Geri test için saatlik açık pozisyon geçmişi ($). Canlıda bot 78 aynı ölçüyü Hyperliquid'den biriktirir."""
    simdi = datetime.datetime.now(datetime.timezone.utc)
    son_gun = (simdi - datetime.timedelta(days=2)).strftime("%Y-%m-%d")
    ad = None
    for aday in (sembol, "1000" + sembol):
        try:
            _oi_gun(aday, son_gun)
            ad = aday
            break
        except VeriYok:
            continue
    if not ad:
        raise VeriYok("vadeli işlem arşivinde yok")
    gun = datetime.datetime.fromtimestamp(bas_ms / 1000, datetime.timezone.utc).date()
    gunler = []
    while gun <= simdi.date():
        gunler.append(gun.strftime("%Y-%m-%d"))
        gun += datetime.timedelta(days=1)

    def cek(g):
        try:
            return _oi_gun(ad, g)
        except VeriYok:
            return []
    return sorted(x for parca in havuz.map(cek, gunler) for x in parca)


# ------------------------------------------------------------------ hayatta kalma yanlılığı düzeltmesi
# Coin evreni bugünkü hacme göre seçilince geçmişte batan / borsadan çıkarılan coinler dışarıda kalır ve sonuçlar
# iyimser olur. Binance'in herkese açık arşivi (data.binance.vision) delist edilmiş coinlerin mumlarını da saklar:
# ölçüm döneminde yeterli hacimle işlem görmüş ama bugün listede olmayan USDT coinleri arşivden eklenir.
SPOT_ARSIV = "https://data.binance.vision/data/spot/monthly/klines"
S3_LISTE = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
DELIST_EN_AZ_GUN = 60  # dönem içinde en az bu kadar gün işlem görmüş olmalı
DELIST = []            # son veri_cek'te eklenen delist coinleri (rapora yazılır)


def _s3_liste(onek):
    """Arşiv klasörünün alt klasörleri ve dosyaları (S3 listesi, sayfalı)."""
    import xml.etree.ElementTree as ET
    klasor, dosya, isaret = [], [], ""
    for _ in range(50):
        q = {"delimiter": "/", "prefix": onek}
        if isaret:
            q["marker"] = isaret
        with urllib.request.urlopen(urllib.request.Request(f"{S3_LISTE}?{urllib.parse.urlencode(q)}",
                                                           headers={"User-Agent": "coin-bot"}), timeout=30) as r:
            kok = ET.fromstring(r.read())
        ns = kok.tag[:kok.tag.index("}") + 1] if kok.tag.startswith("{") else ""
        yeni_k = [e.findtext(f"{ns}Prefix") for e in kok.iter(f"{ns}CommonPrefixes")]
        yeni_d = [e.text for e in kok.iter(f"{ns}Key")]
        klasor += yeni_k
        dosya += yeni_d
        if (kok.findtext(f"{ns}IsTruncated") or "").lower() != "true" or not (yeni_k or yeni_d):
            break
        isaret = kok.findtext(f"{ns}NextMarker") or max(yeni_k + yeni_d)
    return klasor, dosya


def _arsiv_aylari(sembol, aralik):
    """Arşivde bulunan aylar: ["2024-03", ...]."""
    _, dosya = _s3_liste(f"data/spot/monthly/klines/{sembol}/{aralik}/")
    return sorted({m.group(1) for d in dosya if (m := re.search(r"-(\d{4}-\d{2})\.zip$", d))})


def arsiv_satiri(satir):
    """Arşiv CSV satırı → Mum ya da None (başlık). 2025'ten itibaren spot arşivinde zaman mikrosaniyedir."""
    p = satir.split(",")
    if len(p) < 10 or not p[0].strip().isdigit():
        return None
    t = int(p[0])
    if t > 10 ** 14:
        t //= 1000
    return Mum([t, *p[1:6], p[6], p[7], p[8], p[9]])


def arsiv_mumlari(sembol, aralik, bas_ms, aylar):
    """Spot aylık arşivinden bas_ms ve sonrasındaki mumlar (delist edilmiş coinler dahil), zamana göre sıralı."""
    tum = {}
    for ay in aylar:
        try:
            satirlar = _zip_csv(f"{SPOT_ARSIV}/{sembol}/{aralik}/{sembol}-{aralik}-{ay}.zip")
        except VeriYok:
            continue
        for x in satirlar:
            m = arsiv_satiri(x)
            if m and m.t >= bas_ms:
                tum[m.t] = m
    return [tum[t] for t in sorted(tum)]


def _ay(ms):
    return datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc).strftime("%Y-%m")


def uygun_taban(taban):
    return not (taban in STABIL or taban in HISSE_TOKENLARI or taban.endswith(("UP", "DOWN", "BULL", "BEAR", "USD")))


def delist_coinleri(genel, bas_ms, en_az_hacim, en_fazla, isinma_gun=0, havuz=None):
    """Bugün Binance'te işlem görmeyen ama bas_ms'den sonra ortalama günlük hacmi en az en_az_hacim $ olan USDT coinleri.
    Dönüş: [(sembol, ortalama günlük hacim $, günlük mumlar (isinma_gun öncesinden itibaren))], hacme göre sıralı."""
    simdi = time.time() * 1000
    aktif = {t["symbol"] for t in genel.tum_tickerlar() if simdi - int(t.get("closeTime", 0)) < 2 * GUN}
    klasor, _ = _s3_liste("data/spot/monthly/klines/")
    adaylar = [k.rstrip("/").rsplit("/", 1)[-1] for k in klasor]
    adaylar = [x for x in adaylar if x.endswith("USDT") and x not in aktif and uygun_taban(x[:-4])]
    bas_ay, isinma_ms = _ay(bas_ms), bas_ms - isinma_gun * GUN

    def incele(x):
        try:
            aylar = _arsiv_aylari(x, "1d")
            if not aylar or aylar[-1] < bas_ay:
                return None
            gunluk = arsiv_mumlari(x, "1d", isinma_ms, [a for a in aylar if a >= _ay(isinma_ms)])
        except Exception as e:  # arşive erişilemezse bu coin atlanır
            print(f"  delist {x}: {str(e)[:80]}", file=sys.stderr)
            return None
        donem = [m for m in gunluk if m.t >= bas_ms]
        if len(donem) < DELIST_EN_AZ_GUN:
            return None
        hacim = sum(m.qv for m in donem) / len(donem)
        return (x, hacim, gunluk) if hacim >= en_az_hacim else None
    if havuz is None:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(16) as h:
            sonuc = [r for r in h.map(incele, adaylar) if r]
    else:
        sonuc = [r for r in havuz.map(incele, adaylar) if r]
    sonuc.sort(key=lambda r: -r[1])
    print(f"Delist edilmiş coin: {len(adaylar)} aday incelendi, {len(sonuc)} tanesi dönemde yeterli hacimliydi"
          + (f" (en hacimli {en_fazla} alındı)" if len(sonuc) > en_fazla else ""), flush=True)
    return sonuc[:en_fazla]


def veri_cek(coin_sayisi, saat_sayisi):
    from concurrent.futures import ThreadPoolExecutor
    g = Genel()
    en_az_hacim = float(os.environ.get("GERITEST_HACIM", 5_000_000))
    semboller = evren(g, en_az_hacim, coin_sayisi)
    print(f"{len(semboller)} coin için geçmiş veri çekiliyor (günlük hacim ≥ {en_az_hacim:,.0f} $)…", flush=True)

    def cek(s):
        try:
            d = {"1h": mumlar_cek(s, "1h", saat_sayisi, g.kesit_ms),
                 "1d": mumlar_cek(s, "1d", max(1000, math.ceil(saat_sayisi/24) + 400), g.kesit_ms)}
        except VeriYok as e:
            print(f"  {s}: {e}", file=sys.stderr)
            return s, None
        try:  # vadeli işlem fonlama geçmişi (yoksa fonlama botları bu coinde test edilmez)
            d["fonlama"] = fonlama_arsivden(s, d["1h"][0].t)
        except VeriYok as e:
            print(f"  {s}: fonlama yok ({str(e)[:120]})", file=sys.stderr)
            d["fonlama"] = []
        return s, d
    with ThreadPoolExecutor(6) as ex:
        veriler = {s: d for s, d in ex.map(cek, semboller) if d and len(d["1h"]) >= ISINMA}
    DELIST.clear()
    en_fazla_delist = int(os.environ.get("GERITEST_DELIST", 0))
    if en_fazla_delist:  # hayatta kalma yanlılığı: dönemde işlem görüp bugün listede olmayan coinler
        bas_ms = (int(time.time() * 1000) // SAAT - saat_sayisi) * SAAT
        try:
            liste = delist_coinleri(g, bas_ms, en_az_hacim, en_fazla_delist, isinma_gun=400)
        except Exception as e:
            print("Delist listesi alınamadı:", str(e)[:200], file=sys.stderr)
            liste = []

        def cek_delist(r):
            s, _, gunluk = r
            try:
                aylar = [a for a in _arsiv_aylari(s, "1h") if a >= _ay(bas_ms)]
                saatlik = arsiv_mumlari(s, "1h", bas_ms, aylar)
            except Exception as e:
                print(f"  delist {s}: {str(e)[:80]}", file=sys.stderr)
                return s, None
            return s, {"1h": saatlik, "1d": gunluk}
        with ThreadPoolExecutor(8) as ex:
            for s, d in ex.map(cek_delist, liste):
                if d and len(d["1h"]) >= ISINMA:
                    try:
                        d["fonlama"] = fonlama_arsivden(s, d["1h"][0].t)
                    except VeriYok:
                        d["fonlama"] = []
                    veriler[s] = d
                    DELIST.append(s)
        print(f"Delist edilmiş {len(DELIST)} coin eklendi: {', '.join(DELIST[:40])}", flush=True)
    hisse = [s for s, d in veriler.items() if s != "BTCUSDT" and s not in DELIST and hisse_benzeri(d["1h"][-500:], s)]
    for s in hisse:  # listede olmayan hisse / fon tokenları (canlıdaki gibi son 500 saatin hafta sonu davranışı)
        del veriler[s]
    if hisse:
        print("Hisse benzeri tokenlar çıkarıldı:", ", ".join(hisse), flush=True)
    fon = sum(1 for d in veriler.values() if d.get("fonlama"))
    print(f"Fonlama geçmişi: {fon}/{len(veriler)} coin (kaynak: {KAYNAK_DURUMU})", flush=True)
    with ThreadPoolExecutor(24) as havuz:  # açık pozisyon: coin başına ~700 günlük dosya
        for s, d in veriler.items():
            try:
                d["oi"] = oi_arsivden(s, d["1h"][0].t, havuz)
            except VeriYok as e:
                print(f"  {s}: açık pozisyon yok ({str(e)[:80]})", file=sys.stderr)
                d["oi"] = []
    oi = sum(1 for d in veriler.values() if d.get("oi"))
    print(f"Açık pozisyon geçmişi: {oi}/{len(veriler)} coin", flush=True)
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
        self.fon_t = {s: [t for t, _ in d.get("fonlama") or []] for s, d in veriler.items()}
        self.oi_t = {s: [t for t, _ in d.get("oi") or []] for s, d in veriler.items()}
        self.semboller = sorted(veriler)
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
                if j >= 169 and self.zamanlar[s]["1h"][j - 1] >= self.T - 3 * SAAT:  # o an işlem gören coinler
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
            if parca[-1].t < self.genel.T - 3 * adim:  # delist edilmiş / işlemi durmuş coin: eski veri gösterilmez
                raise VeriYok("bu anda işlem görmüyor")
            return parca
        return self._al(("mum", aralik), uret)

    def ticker(self):
        def uret():
            m = self.mumlar("1h")[-24:]
            return {"lastPrice": str(m[-1].c), "priceChangePercent": str((m[-1].c / m[0].o - 1) * 100),
                    "quoteVolume": str(sum(x.qv for x in m)), "closeTime": self.genel.T - 1}
        return self._al("ticker", uret)

    def fonlama(self):
        """T anına kadar ödenmiş son 4 günün fonlama oranları (canlıdaki gibi)."""
        def uret():
            fon = (self.genel.ham.get(self.sembol) or {}).get("fonlama")
            if not fon:
                raise VeriYok("bu coinin fonlama geçmişi yok")
            t = self.genel.fon_t[self.sembol]
            j = bisect.bisect_left(t, self.genel.T)
            i = bisect.bisect_left(t, self.genel.T - 4 * GUN)
            if j - i < 2:
                raise VeriYok("bu anda fonlama geçmişi yok")
            return fon[i:j]
        return self._al("fonlama", uret)

    def acik_pozisyon(self):
        """T anından önceki son 30 saatlik açık pozisyon [(t_ms, $)] (canlıda Binance'in saatlik geçmişi gibi)."""
        def uret():
            oi = (self.genel.ham.get(self.sembol) or {}).get("oi")
            if not oi:
                raise VeriYok("bu coinin açık pozisyon geçmişi yok")
            j = bisect.bisect_left(self.genel.oi_t[self.sembol], self.genel.T)
            if j < 25 or oi[j - 1][0] < self.genel.T - 2 * SAAT:
                raise VeriYok("bu anda açık pozisyon geçmişi yok")
            return oi[max(0, j - 30):j]
        return self._al("acik_pozisyon", uret)

    def defter(self):
        raise VeriYok("geri testte emir defteri geçmişi yok")

    def islemler(self):
        raise VeriYok("geri testte işlem geçmişi yok")


# ------------------------------------------------------------------ botları geçmişte çalıştır

_G = {}  # iş parçacıklarına (fork) aktarılan veri


def _kesin_sonuc(m, j, fiyat, atr, hedef_atr=kesin.HEDEF_ATR, stop_atr=kesin.STOP_ATR, vade=KESIN_VADE):
    """j. mumun kapanışında girilen Kesin AL'ın sonucu: (sonuç, getiri %) ya da (None, None).
    hedef_atr 0 ise izleyen stop: stop, o ana kadarki en yüksek fiyatın stop_atr ATR altındadır (canlıdaki gibi)."""
    if fiyat <= 0 or vade <= 0:
        return None, None
    tepe = fiyat
    hedef = fiyat + hedef_atr * atr if hedef_atr else math.inf
    # Boşluktan önceki stop veya hedefi silme. Daha sonra görüleni önceki saate taşıma.
    for i in range(j + 1, j + 1 + vade):
        if i >= len(m) or m[i].t != m[i-1].t + SAAT:
            return None, None
        x = m[i]
        stop = tepe - stop_atr * atr
        if stopa_degdi(x.l, stop):  # aynı mumda ikisi de olduysa stop
            return "STOP", (min(x.o, stop) / fiyat - 1) * 100
        if hedefe_degdi(x.h, hedef):
            return "HEDEF", (hedef / fiyat - 1) * 100
        if not hedef_atr:
            tepe = max(tepe, x.h)
    return "SURE", (m[j + vade].c / fiyat - 1) * 100


def coin_noktalari(sembol):
    """Bir coin için tüm ölçüm anlarında bot görüşleri ve sonrasında olanlar."""
    genel, botlar, anlar = _G["genel"], _G["botlar"], _G["anlar"]
    m = genel.ham[sembol]["1h"]
    tz = genel.zamanlar[sembol]["1h"]
    out = []
    for T in anlar:
        j = bisect.bisect_right(tz, T - SAAT) - 1  # T anında kapanmış son mum
        # Bu anın kararı, sonraki gün parite hâlâ işlemde olmasa da üretilir.
        if (j < ISINMA - 1 or m[j].t != T - SAAT or m[j].c <= 0
                or m[j-24].t != m[j].t - 24*SAAT):
            continue
        genel.an(T)
        v = genel.veri(sembol)
        kodlar = []
        for no, _, _, f in botlar:
            if no in TEST_EDILEMEZ:
                kodlar.append("x")
                continue
            try:
                kodlar.append(bot_karne.kodla(f(v, {})))
            except VeriYok:
                kodlar.append("x")
            except Exception:  # bot hatası testi bozmasın; denetçi canlıda zaten yakalar
                kodlar.append("x")
        fiyat = m[j].c
        try:
            atr = atr_seri(v.mumlar("1d"))[-1] or 0.0
        except VeriYok:
            atr = 0.0
        kc = [_kesin_sonuc(m, j, fiyat, atr, *c) if atr else (None, None) for c in CIKISLAR]
        btc = genel.goreli().get("BTCUSDT")
        trend = []
        for d in (genel.veri("BTCUSDT"), v):  # BTC'nin ve coinin günlük kapanışı 50 günlük ortalamanın üstünde mi
            try:
                t = strateji.btc_trend_durumu(d.mumlar("1d"))
                trend.append(t["ici"] if t else None)
            except VeriYok:
                trend.append(None)
        ileri = {}  # işlem simülasyonu için: n saat sonraki getiri ve o süredeki en derin düşüş (%)
        for n in ISLEM_VADELER:
            if j + n < len(m) and m[j+n].t == m[j].t + n*SAAT:
                if n != VADE:
                    ileri[f"r{n}"] = (m[j + n].c / fiyat - 1) * 100
                ileri[f"dd{n}"] = (min(x.l for x in m[j + 1:j + n + 1]) / fiyat - 1) * 100
        dip = min(x.l for x in m[j - 23:j + 1])
        vade_var = j+VADE < len(m) and m[j+VADE].t == m[j].t + VADE*SAAT and m[j+VADE].c > 0
        out.append({"s": sembol, "T": T, "k": "".join(kodlar),
                    "r": (m[j + VADE].c / fiyat - 1) * 100 if vade_var else None,
                    "kc": kc, "b": btc[1] if btc else None,
                    "c": fiyat, "o": m[j].o, "l": m[j].l, "dip": (fiyat / dip - 1) * 100 if dip else 0.0, "p24": (fiyat / m[j - 24].c - 1) * 100,
                    "h": sum(x.qv for x in m[j - 23:j + 1]), "atr": atr / fiyat if fiyat else 0.0,
                    "hi": m[j].h, "v": m[j].qv, "bt": trend[0], "ct": trend[1], **ileri})
    return out


def noktalari_hesapla(veriler, korku, adim=ADIM, is_parcacigi=None):
    """Tüm coinler için geçmiş ölçümler. Dönüş: (nokta listesi, bot no listesi)."""
    botlar = tum_botlar()
    genel = GeriGenel(veriler, korku)
    # Son 24 saat herkes için aynı takvimden kesilir. Paritenin kendi sonunu
    # kullanmak, listeden kalkıştan önceki kararları geriye dönük siler.
    hazir = [d["1h"] for d in veriler.values() if len(d["1h"]) >= ISINMA]
    if not hazir:
        return [], [b[0] for b in botlar]
    ilk = min(m[ISINMA-1].t + SAAT for m in hazir)
    son = max(m[-1].t + SAAT for m in hazir) - VADE*SAAT
    anlar = range(ilk, son+1, adim*SAAT)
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
    return taban, ist, agirlik


# ------------------------------------------------------------------ piyasa rejimi (BTC boğa / ayı)

def _rejim_indeksi(nolar):
    return nolar.index(karne.REJIM_BOTU) if karne.REJIM_BOTU in nolar else None


def nokta_rejimi(x, i73):
    """Ölçüm anındaki BTC rejimi, canlı karardaki gibi 73 numaralı botun görüşünden."""
    c = x["k"][i73] if i73 is not None else "x"
    return "yukari" if c in "Uu" else "asagi" if c in "Dd" else "yok"


# ------------------------------------------------------------------ ortak model (tüm botlar birlikte)
#
# Ağırlıklı kural her botu ayrı ölçüp puanları toplar: aynı şeyi söyleyen botlar (ör. "48 saatte sert düştü" ve
# "24 saatte %8 düştü") iki kez sayılır. Ortak model tüm görüşleri aynı anda öğrenir (düzenlileştirilmiş doğrusal
# olasılık modeli, ridge): her görüşün ağırlığı, ötekiler hesaba katıldıktan sonra kalan katkısıdır. Birimi aynıdır
# (yükseliş olasılığına katkı, yüzde puan), canlıda aynı şekilde toplanır. Düzenlileştirme gücü öğrenme verisinin
# son çeyreğinde seçilir (sınama dönemine bakılmaz).

def _ortak_ozellikler(noktalar, nolar):
    """Yeterince sık görülen görüşler (bot, kod) → sütun numarası. Dönüş: (her bot için {kod: sütun} ya da None, sütunlar)."""
    sayac, kume = {}, {}
    for x in noktalar:
        c = x["T"] // KUME
        for i, k in enumerate(x["k"]):
            if k in KODLAR:
                sayac[(i, k)] = sayac.get((i, k), 0) + 1
                kume.setdefault((i, k), set()).add(c)
    sutunlar = sorted(key for key, n in sayac.items() if n >= EN_AZ_N and len(kume[key]) >= EN_AZ_KUME
                      and nolar[key[0]] not in TEST_EDILEMEZ and nolar[key[0]] != 70)
    haritalar = [None] * len(nolar)
    for j, (i, k) in enumerate(sutunlar):
        if haritalar[i] is None:
            haritalar[i] = {}
        haritalar[i][k] = j
    return haritalar, sutunlar


def _ortak_topla(noktalar, haritalar, F, taban):
    """Yeterli istatistikler: XᵀX (eş görülme sayıları, son sütun sabit terim), Xᵀy, yᵀy, n. y = 100·(yükseldi) − taban."""
    D = F + 1
    M, v, yy = [0.0] * (D * D), [0.0] * D, 0.0
    for x in noktalar:
        idx = sorted(h[c] for h, c in zip(haritalar, x["k"]) if h is not None and c in h)
        idx.append(F)
        y = 100.0 * _yukseldi(x) - taban
        yy += y * y
        for p, a in enumerate(idx):
            v[a] += y
            b0 = a * D
            for b in idx[p:]:
                M[b0 + b] += 1.0
    for a in range(D):
        for b in range(a + 1, D):
            M[b * D + a] = M[a * D + b]
    return M, v, yy, len(noktalar)


def _coz(M, v, D, lam):
    """(M + λI) w = v (sabit terim düzenlileştirilmez), kısmi pivotlu Gauss eleme."""
    A = [M[r * D:(r + 1) * D] + [v[r]] for r in range(D)]
    for r in range(D - 1):
        A[r][r] += lam
    for c in range(D):
        p = max(range(c, D), key=lambda r: abs(A[r][c]))
        A[c], A[p] = A[p], A[c]
        piv = A[c][c]
        if abs(piv) < 1e-12:
            continue
        satir = A[c]
        for r in range(c + 1, D):
            f = A[r][c] / piv
            if f:
                ar = A[r]
                for k in range(c, D + 1):
                    ar[k] -= f * satir[k]
    w = [0.0] * D
    for r in range(D - 1, -1, -1):
        if abs(A[r][r]) < 1e-12:
            continue
        w[r] = (A[r][D] - sum(A[r][k] * w[k] for k in range(r + 1, D))) / A[r][r]
    return w


def _hata(w, ist, D):
    """Ağırlıklar w ile bir veri parçasındaki toplam kare hata (yalnızca yeterli istatistiklerden)."""
    M, v, yy, _ = ist
    q = sum(w[a] * sum(M[a * D + b] * w[b] for b in range(D)) for a in range(D))
    return yy - 2 * sum(a * b for a, b in zip(w, v)) + q


def ortak_model(noktalar, nolar, taban=None):
    """Tüm görüşleri birlikte öğrenen model. Dönüş: {"agirlik": {no: {kod: w}}, "taban": sabit terim, "lambda"}."""
    ornek = [x for x in noktalar if (x["T"] // SAAT) % ORTAK_SEYREK == 0] or noktalar
    if len(ornek) < 200:
        return {"agirlik": {}, "taban": 0.0, "lambda": None}
    taban = 100.0 * (sum(map(_yukseldi, ornek)) / len(ornek) if taban is None else taban)
    haritalar, sutunlar = _ortak_ozellikler(ornek, nolar)
    F, D = len(sutunlar), len(sutunlar) + 1
    sirali = sorted(ornek, key=lambda x: x["T"])
    kes = sirali[int(len(sirali) * 0.75)]["T"]
    A = _ortak_topla([x for x in sirali if x["T"] + VADE * SAAT <= kes], haritalar, F, taban)
    B = _ortak_topla([x for x in sirali if x["T"] >= kes], haritalar, F, taban)
    en_iyi = min(ORTAK_LAMBDA, key=lambda lam: _hata(_coz(A[0], A[1], D, lam), B, D)) if A[3] and B[3] else 1000
    tum = _ortak_topla(sirali, haritalar, F, taban)
    w = _coz(tum[0], tum[1], D, en_iyi)
    agirlik = {}
    for (i, k), wi in zip(sutunlar, w):
        if abs(wi) >= 0.01:
            agirlik.setdefault(str(nolar[i]), {})[k] = round(wi, 3)
    return {"agirlik": agirlik, "taban": round(w[F], 3), "lambda": en_iyi}


def model_ogren(noktalar, nolar):
    """Bir öğrenme döneminden ağırlıklar: tüm dönem için ve her BTC rejimi için ayrı.
    Rejim ağırlıkları rejimin kendi taban oranına göredir; rejimin kendi etkisi (ör. boğada her şey daha çok
    yükseliyor) 'taban' olarak ayrıca, aynı anlamlılık şartıyla eklenir."""
    noktalar = [x for x in noktalar if x.get("r") is not None]
    if not noktalar:
        raise ValueError("Eğitim için sonucu bilinen kayıt yok.")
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
            "rejim": {"agirlik": r_agirlik, "taban": r_taban}, "rejim_bilgi": bilgi,
            "ortak": ortak_model(noktalar, nolar)}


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
    return math.fsum(agirlik.get(str(no), {}).get(c, 0.0) for no, c in zip(nolar, kodstr) if c in KODLAR)


def _skorlayici(nolar, agirlik):
    """agirlikli_skor'un hızlı hâli: yalnızca ağırlığı olan botlara bakar."""
    liste = [(i, agirlik[str(no)]) for i, no in enumerate(nolar) if str(no) in agirlik]
    return lambda k: math.fsum(w.get(k[i], 0.0) for i, w in liste)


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
    om = model.get("ortak") or {"agirlik": {}, "taban": 0.0}
    ortak = (om["taban"], _skorlayici(nolar, om["agirlik"]))
    for x in noktalar:
        x["y"], x["a"] = esit_puani(x["k"], nolar)
        x["sk"] = round(genel(x["k"]), 2)
        r = rejimler.get(nokta_rejimi(x, i73))
        x["skr"] = round(r[0] + r[1](x["k"]), 2) if r else x["sk"]
        x["sko"] = round(ortak[0] + ortak[1](x["k"]), 2)


def _anahtar(kural):
    """AL kuralının kullandığı skor: rejimli → skr, ortak → sko, diğerleri → sk (canlıda karne.karar'ın 4. değeri)."""
    return {"rejimli": "skr", "ortak": "sko"}.get(kural["al"]["secilen"], "sk")


def _al_karari(x, kural):
    al = kural["al"]
    if al["secilen"] == "esit":
        return karne.esit_al(x["y"], x["a"])
    return x[_anahtar(kural)] >= al["esik"]


def _kesin_mi(x, kural, nolar):
    if not _al_karari(x, kural) or x["h"] < kesin.EN_AZ_HACIM_USD or not kesin.EN_AZ_ATR_ORANI <= x["atr"] <= kesin.EN_FAZLA_ATR_ORANI:
        return False  # hızlı eleme; asıl karar aşağıda canlıdaki fonksiyonla verilir
    k = ("AL", x["y"], x["a"], x[_anahtar(kural)])
    return not kesin.kosullar(kodlar_sozlugu(x, nolar), k, x["h"], x["atr"], kural, x.get("b"), x.get("dip"))


def kurallari_ogren(noktalar, nolar, model, al_secilen="agirlikli", kesin_secilen="agirlikli", hazirla=True):
    """Skor eşiklerini, eşit kuralın ürettiği sinyal sıklığına eşit olacak şekilde seçer
    (böylece karşılaştırma adil olur: aynı sayıda sinyalden hangisi daha isabetli?)."""
    if hazirla:
        _hazirla(noktalar, nolar, model)
    esit = {"al": {"secilen": "esit"}, "kesin": {"secilen": "esit"}}
    kural = {"agirlik": model["agirlik"], "rejim": model["rejim"], "al": {"secilen": al_secilen},
             "ortak": {k: model["ortak"][k] for k in ("agirlik", "taban")} if model.get("ortak") else None,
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
    c = (kk.get("hedef_atr", kesin.HEDEF_ATR), kk.get("stop_atr", kesin.STOP_ATR), kk.get("vade_saat", KESIN_VADE))
    return CIKISLAR.index(c) if c in CIKISLAR else 0


def _cikis_bilgi(i):
    h, s, v = CIKISLAR[i]
    return {"hedef_atr": h, "stop_atr": s, "vade_saat": v}


def _ortalama_getiri(noktalar, kural, nolar, i):
    g = [x["kc"][i][1] for x in noktalar if x["kc"][i][0] and _kesin_mi(x, kural, nolar)]
    return sum(g) / len(g) if len(g) >= 20 else -math.inf


def _cikis_sec(noktalar, kural, nolar):
    """Kesin AL çıkışını ve BTC filtresini öğrenme döneminde seçer: önce ortalama getirisi en yüksek çıkış
    (hedef / stop / süre), sonra BTC filtresi (yalnızca ortalamayı yükseltiyorsa). kural['kesin'] güncellenir."""
    kk = kural["kesin"]
    kk["btc_min"] = None
    ks = [x for x in noktalar if _kesin_mi(x, kural, nolar)]
    en_iyi, en_iyi_ort = 0, -math.inf
    for i in range(len(CIKISLAR)):
        g = [x["kc"][i][1] for x in ks if x["kc"][i][0]]
        if len(g) >= 20 and sum(g) / len(g) > en_iyi_ort:
            en_iyi, en_iyi_ort = i, sum(g) / len(g)
    kk.update(_cikis_bilgi(en_iyi))
    for b in BTC_FILTRELER[1:]:
        kk["btc_min"] = b
        ort = _ortalama_getiri(ks, kural, nolar, en_iyi)
        if ort > en_iyi_ort:
            en_iyi_ort = ort
        else:
            kk["btc_min"] = None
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
    bilinen = [x for x in al if x.get("r") is not None]
    eksik = len(al)-len(bilinen)
    # Kayıp kaydı kazanç sayma. Neticeler bilinmediği için tam kayıp yalnız stres ölçüsüdür.
    return {"adet": len(al), "siklik": round(len(al) / toplam * 100, 2) if toplam else 0,
            "eksik": eksik, "olculen": len(bilinen), "taban": round(taban * 100, 2),
            "isabet": round(100*sum(map(_yukseldi, bilinen))/len(al), 3) if al else None,
            "ort_getiri": _ort(bilinen, _getiri), "ss": _standart_hata(bilinen, _getiri),
            "tam_kayip": round((sum(min(x["r"], 30.) for x in bilinen)-100*eksik)/len(al), 3) if al else None}


def _kesin_ozeti(sonuclar, eksik=0):
    """sonuclar: [(HEDEF/STOP/SURE, getiri %, zaman)]. isabet = önce hedefe değenlerin hedef+stop'a oranı;
    kazanan = kârla kapananların oranı (süre dolunca kapananlar dahil); gun = sinyal çıkan farklı gün sayısı
    (sinyaller sert düşüş günlerinde birçok coinde birden çıktığı için bağımsız örnek sayısına daha yakındır)."""
    h = sum(1 for x in sonuclar if x[0] == "HEDEF")
    st = sum(1 for x in sonuclar if x[0] == "STOP")
    oran = (1-KOMISYON/200)/(1+KOMISYON/200)
    netler = [((1+r/100)*oran-1)*100 for _, r, *_ in sonuclar]
    n = len(sonuclar) + eksik
    return {"adet": len(sonuclar), "eksik": eksik, "hedef": h, "stop": st, "sure": len(sonuclar) - h - st,
            "ort_net": round(sum(netler)/len(netler), 3) if netler else None,
            "tam_kayip_net": round((sum(netler)-100*eksik)/n, 3) if n else None,
            "isabet": round(h / (h + st) * 100, 1) if h + st else None,
            "kazanan": round(sum(1 for x in sonuclar if x[1] > 0) / len(sonuclar) * 100, 1) if sonuclar else None,
            "gun": len({x[2] // GUN for x in sonuclar if len(x) > 2}),
            "ort_getiri": _ort(sonuclar, lambda x: x[1])}


def _kesin_sonuclari(noktalar, kural, nolar, son_giris=None, eksikler=None):
    """Kesin AL sinyallerinin sonuçları. Canlıdaki gibi bir coinde açık sinyal varken (72 saat) yenisi sayılmaz;
    yoksa her saat aynı coin için tekrar tekrar sayılan, sonuçları neredeyse aynı sinyaller güveni şişirirdi."""
    c, son, out = _cikis(kural), {}, []
    for x in noktalar:  # zaman sırasıyla
        if son_giris is not None and x["T"] >= son_giris:
            continue
        if x["T"] >= son.get(x["s"], -math.inf) and _kesin_mi(x, kural, nolar):
            son[x["s"]] = x["T"] + CIKISLAR[c][2] * SAAT
            if x["kc"][c][0]:
                out.append((*x["kc"][c], x["T"]))
            elif eksikler is not None:
                eksikler.append((x["s"], x["T"]))
    return out


def basarim(noktalar, kural, nolar):
    """Bir kuralın AL ve Kesin AL sinyallerinin sonuçları (ölçümler _hazirla ile hazırlanmış olmalı)."""
    taban = sum(_yukseldi(x) for x in noktalar if x.get("r") is not None) / len(noktalar) if noktalar else 0
    c = _cikis(kural)
    return {"al": _al_ozeti([x for x in noktalar if _al_karari(x, kural)], len(noktalar), taban),
            "kesin": {**_kesin_ozeti(_kesin_sonuclari(noktalar, kural, nolar)), **_cikis_bilgi(c)}}


def _daha_iyi_al(a, e, en_az=30):
    """a kuralının AL sinyalleri e kuralınınkinden daha iyi mi? Daha isabetli ve getirisi anlamlı şekilde düşük değil:
    fark, iki ortalamanın birleşik standart hatasından büyük bir kayıp değilse. (Yalnızca "getiri ≥" aransaydı
    yüzde 0,01'lik gürültü farkı seçimi tersine çevirebiliyordu.)"""
    if a["adet"] < en_az or a["isabet"] is None:
        return False
    if e["adet"] < en_az or e["isabet"] is None:
        return a["isabet"] > a["taban"]
    pay = math.hypot(a.get("ss") or 0.0, e.get("ss") or 0.0)
    return (a["isabet"] > e["isabet"] and (a["ort_getiri"] or 0) >= (e["ort_getiri"] or 0) - pay
            and (a.get("tam_kayip", a["ort_getiri"]) or 0) >= (e.get("tam_kayip", e["ort_getiri"]) or 0) - pay)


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
    if toplam["adet"] < en_az or (toplam.get("tam_kayip_net", toplam["ort_getiri"]) or 0) <= 0:
        return False
    karli = sum(1 for d in donemler if d["adet"] >= 5 and (d.get("tam_kayip_net", d["ort_getiri"]) or 0) > 0)
    return karli * 2 > len(donemler)


def bot_karari(ist_bot, no=None):
    """Botun geçmiş performansına göre kısa hüküm (canlı karne de aynı mantığı kullanır)."""
    return bot_karne.hukum(ist_bot, no, EN_AZ_N, EN_AZ_KUME, Z_ESIK)


KOMISYON = 0.2  # %: alış + satış toplam (Binance spot %0,1 + %0,1)


ISLEM_STOP_ATR = 3.0
ISLEM_EN_FAZLA_STOP = 10.0  # % (canlıdaki islem.EN_FAZLA_STOP ile aynı)  # acil zarar-durdur: giriş − 3 × günlük ATR (sabit; geri testte ayarlanmaz, aşırı uyum olmasın)


def islem_simulasyonu(noktalar, kural, giris_esigi=None, stop_atr=ISLEM_STOP_ATR, cikis="al", vade=VADE, filtre=None,
                      hedef=None, son_giris=None, eksikler=None):
    """Gerçek işlem gibi: AL çıkınca al (giris_esigi verilirse yalnızca skor en az o kadarsa; filtre verilirse
    yalnızca ölçümde o alanlar doğruysa, ör. 'bt+ct': BTC ve coin 50 günlük ortalamanın üstünde). Satış:
      cikis 'al'    AL biterse, fiyat acil zarar-durdura inerse ya da 'vade' saat dolarsa
      cikis 'sure'  AL bitse de tutulur: zarar-durdur ya da 'vade' saat dolunca
      hedef         (yalnızca 'sure') ör. 'y8': fiyat girişin %8 üstüne çıkınca, 'a3': 3 günlük ATR üstüne çıkınca
                    erken sat. Aynı saatte hem stop hem hedef görülürse stop sayılır (temkinli).
    Bir coinde aynı anda tek işlem. Dönüş: [(brüt getiri %, giriş zamanı, tutma saati)]."""
    anahtar, coinler, out = _anahtar(kural), {}, []
    r_alan = "r" if vade == VADE else f"r{vade}"
    # Tüm coinlerde aynı takvim. Delist, boşluk, sonradan öğrenilen r72 ya da
    # dd72 alanı, daha önce gerçekleşmiş giriş/stop/çıkışı iptal edemez.
    if son_giris is None and cikis == "sure" and noktalar:
        son_giris = max(x["T"] for x in noktalar) - vade * SAAT + 1

    def giris(x):
        return ((son_giris is None or x["T"] < son_giris) and _al_karari(x, kural) and (giris_esigi is None or x[anahtar] >= giris_esigi)
                and (not filtre or all(x.get(f) for f in filtre.split("+"))))
    for x in noktalar:
        coinler.setdefault(x["s"], []).append(x)
    for liste in coinler.values():
        liste.sort(key=lambda x: x["T"])
        i, n = 0, len(liste)
        while i < n:
            x = liste[i]
            if not giris(x):
                i += 1
                continue
            stop = x["c"] * (1 - min(stop_atr * x.get("atr", 0), ISLEM_EN_FAZLA_STOP / 100)) if stop_atr and x.get("atr") else None
            bitis = x["T"] + vade * SAAT
            # Vadenin son saatini de kontrol et. Aradaki boşluğu ileri fiyatla doldurma.
            hf = hedef_fiyati(x["c"], x.get("atr"), hedef) if hedef and cikis == "sure" else None
            j, getiri = i + 1, None
            while j < n and liste[j]["T"] <= bitis and liste[j]["T"] == liste[j-1]["T"] + SAAT:
                an = liste[j]
                if stop and stopa_degdi(an.get("l", math.inf), stop):
                    getiri = (min(an.get("o") or stop, stop) / x["c"] - 1) * 100
                elif hf and hedefe_degdi(an.get("hi", -math.inf), hf):
                    getiri = (hf / x["c"] - 1) * 100
                elif an["T"] == bitis:
                    getiri = x.get(r_alan)
                    if getiri is None and an.get("c"):
                        getiri = (an["c"] / x["c"] - 1) * 100
                elif cikis == "al" and not _al_karari(an, kural):
                    getiri = (an["c"] / x["c"] - 1) * 100
                if getiri is not None:
                    break
                j += 1
            if getiri is None:
                # Zaman çizgisi yarım kaldı. Bu belirsiz işlemle çakışan yeni giriş de sayılmaz.
                if eksikler is not None:
                    eksikler.append((x["s"], x["T"]))
                while i < n and liste[i]["T"] <= bitis:
                    i += 1
                continue
            out.append((getiri, x["T"], (liste[j]["T"] - x["T"]) / SAAT))
            i = j + 1
    return out


BILDIRIM_PAY = 0.10    # Telegram güçlü AL bildirimi: AL skorlarının en güçlü %10'u (araştırma: ARASTIRMA.md bölüm 3)
BILDIRIM_HEDEF = 10.0  # %: "fiyat zarar-durdurdan önce bu kadar yükseldi mi?"
BILDIRIM_VADE = 72     # saat
EN_UZUN_VADE = max(VADE, KESIN_VADE, BILDIRIM_VADE, *ISLEM_VADELER, *(c[2] for c in CIKISLAR))


def hedef_olasiligi(noktalar, kural, esik, hedef=BILDIRIM_HEDEF, vade=BILDIRIM_VADE, stop_atr=ISLEM_STOP_ATR, tek=True, son_giris=None):
    """Bildirimdeki olasılık satırı için: karar AL ve skor en az 'esik' olan sinyalden sonra 'vade' saat içinde fiyat
    önce +hedef %'ye mi (hedef), önce zarar-durdura mı (stop, canlıdaki gibi en fazla %10) ulaştı, yoksa hiçbirine mi?
    Saat saat yürür; aynı saatte ikisi de görülürse stop sayılır (temkinli). tek: bir coinde sinyalin sonucu belli
    olana kadar yeni sinyal sayılmaz (bildirim gibi); tek=False: her saat ayrı sayılır (kıyas: rastgele coin, rastgele
    saat). Yol kopmadan gerçekleşen stop veya hedef geçerlidir. Belirsiz yollar ayrıca sayılır. Eksik varsa eksik sayısı da döner."""
    out = {"adet": 0, "hedef": 0, "stop": 0}
    for _, sonuc in hedef_sonuclari(noktalar, kural, esik, hedef, vade, stop_atr, tek, son_giris):
        if sonuc == "eksik":
            out["eksik"] = out.get("eksik", 0) + 1
        else:
            out["adet"] += 1
            if sonuc:
                out[sonuc] += 1
    return out


def hedef_sonuclari(noktalar, kural, esik, hedef=BILDIRIM_HEDEF, vade=BILDIRIM_VADE,
                    stop_atr=ISLEM_STOP_ATR, tek=True, son_giris=None):
    """Hem araştırmanın olay listesi hem bildirim sayımı aynı zaman kurallarını kullanır."""
    anahtar, coinler = _anahtar(kural), {}
    if son_giris is None and noktalar:
        son_giris = max(x["T"] for x in noktalar) - vade * SAAT + 1
    for x in noktalar:
        coinler.setdefault(x["s"], []).append(x)
    for liste in coinler.values():
        liste.sort(key=lambda x: x["T"])
        i, n = 0, len(liste)
        while i < n:
            x = liste[i]
            sk = x.get(anahtar)
            if ((son_giris is not None and x["T"] >= son_giris) or esik is None or sk is None or sk < esik
                    or not _al_karari(x, kural) or not x.get("c")):
                i += 1
                continue
            oran = min(stop_atr * x["atr"], ISLEM_EN_FAZLA_STOP / 100) if x.get("atr") else ISLEM_EN_FAZLA_STOP / 100
            stop, hf, bitis = x["c"] * (1 - oran), x["c"] + x["c"] * hedef / 100, x["T"] + vade * SAAT
            j, sonuc = i + 1, None
            while j < n and liste[j]["T"] <= bitis and liste[j]["T"] - liste[j - 1]["T"] == SAAT:
                if stopa_degdi(liste[j].get("l", math.inf), stop):
                    sonuc = "stop"
                elif hedefe_degdi(liste[j].get("hi", -math.inf), hf):
                    sonuc = "hedef"
                if sonuc:
                    break
                j += 1
            if not sonuc and liste[j - 1]["T"] < bitis:  # veri boşluğu: yol tamamlanmadı, sonuç bilinmiyor
                sonuc = "eksik"
            yield x, sonuc
            if not tek:
                i += 1
                continue
            son = liste[j]["T"] if sonuc in ("stop", "hedef") else bitis
            while i < n and liste[i]["T"] <= son:
                i += 1


def _olasilik_orani(say):
    n = say.get("adet") or 0
    oranlar = {"adet": n, "hedef_oran": round(say["hedef"] / n * 100, 1) if n else None,
               "stop_oran": round(say["stop"] / n * 100, 1) if n else None}
    if say.get("eksik"):
        oranlar["eksik"] = say["eksik"]
        oranlar["hedef_alt"] = round(100*say["hedef"]/(n+say["eksik"]), 1)
    return oranlar


def _islem_ozeti(islemler, eksik=0):
    if not islemler:
        return {"adet": 0, "eksik": eksik, "tam_kayip_net": -100. if eksik else None, "kazanan": None, "ort_brut": None, "ort_net": None, "ss": None, "ort_saat": None}
    g = [x[0] for x in islemler]
    kume = {}
    ort = sum(g) / len(g)
    for x in islemler:
        kume[x[1] // KUME] = kume.get(x[1] // KUME, 0.0) + x[0] - ort
    k = KOMISYON / 200
    net = [((1 + v/100) * (1-k)/(1+k) - 1)*100 for v in g]
    kaz = [v for v, r in zip(g, net) if r > 0]
    return {"adet": len(g), "eksik": eksik, "tam_kayip_net": round((sum(net)-100*eksik)/(len(g)+eksik), 3),
            "kazanan": round(len(kaz) / len(g) * 100, 1),
            "kazanan_ortanca": round(statistics.median(kaz), 2) if kaz else None,
            "ort_brut": round(ort, 3), "ort_net": round(sum(net) / len(g), 3), "ortanca_net": round(statistics.median(net), 3),
            "ss": round(math.sqrt(sum(v * v for v in kume.values())) / len(g) * (1-k)/(1+k), 3),
            "ort_saat": round(sum(x[2] for x in islemler) / len(g), 1), "gun": len({x[1] // GUN for x in islemler})}


# İşlem kuralı adayları: giriş eşiği (None: her AL, 'ust': AL'ların en güçlü %30'u), satış ('al': AL bitince,
# 'sure': AL bitse de süre dolana kadar tut), en fazla süre (saat) ve filtre ('bt': BTC, 'ct': coinin kendisi günlük
# kapanışta 50 günlük ortalamanın üstünde; 'bt+ct' ikisi birden). Hepsinde acil zarar-durdur: giriş − 3 × günlük ATR
# (en fazla %10). Adaylar hiç görülmemiş dönemlerde yarışır. Seçim (Aralık 2026 araştırması, 36 coin, 4 dönem): AL
# bitince satmak her dönemde kaybettirdi (sinyal birkaç saatte sönüyor, komisyon kazancı yiyor); 72 saat tutmak ve
# trend filtreleri daha iyi ama tutarlı değildi — adaylar her hafta yeniden sınanır, şartı sağlayan olursa seçilir.
ISLEM_ADAYLARI = {
    "al": {"esik": None, "cikis": "al", "vade": 24, "filtre": None},
    "guclu": {"esik": "ust", "cikis": "al", "vade": 24, "filtre": None},
    "tut72": {"esik": "ust", "cikis": "sure", "vade": 72, "filtre": None},
    "trend72": {"esik": "ust", "cikis": "sure", "vade": 72, "filtre": "bt"},
    "cift_trend72": {"esik": "ust", "cikis": "sure", "vade": 72, "filtre": "bt+ct"},
    "her_al_cift_trend72": {"esik": None, "cikis": "sure", "vade": 72, "filtre": "bt+ct"},
    # Aralık 2026 genişletmesi: aynı fikirlerin kısa tutma ve tek filtreli biçimleri
    "trend24": {"esik": "ust", "cikis": "sure", "vade": 24, "filtre": "bt"},
    "guclu_trend_al": {"esik": "ust", "cikis": "al", "vade": 24, "filtre": "bt"},
    "her_al_trend72": {"esik": None, "cikis": "sure", "vade": 72, "filtre": "bt"},
    "her_al_coin_trend72": {"esik": None, "cikis": "sure", "vade": 72, "filtre": "ct"},
    # Aralık 2026: skor dilimlerinde en güçlü %10 belirgin iyiydi (24 saatte ort. +%1,46, isabet %62); tek aday
    # olarak eklendi (çok aday denemek tesadüfen iyi çıkanı seçme riskini artırır)
    "ust10_24": {"esik": "ust10", "cikis": "sure", "vade": 24, "filtre": None},
    # Aralık 2026: hedef fiyatlı biçimler (72 saat tut, ama hedefe değerse erken sat). Hedefsiz tut72'yi geçerse seçilir.
    "tut72_h8": {"esik": "ust", "cikis": "sure", "vade": 72, "filtre": None, "hedef": "y8"},
    "tut72_h3atr": {"esik": "ust", "cikis": "sure", "vade": 72, "filtre": None, "hedef": "a3"},
    "tut72_h15": {"esik": "ust", "cikis": "sure", "vade": 72, "filtre": None, "hedef": "y15"},  # kullanıcı önerisi: +%15'te sat
    "tut72_h12": {"esik": "ust", "cikis": "sure", "vade": 72, "filtre": None, "hedef": "y12"},  # kullanıcı önerisi: +%12'de sat
    "tut72_h10": {"esik": "ust", "cikis": "sure", "vade": 72, "filtre": None, "hedef": "y10"},  # kullanıcı önerisi: +%10'da sat
    # daha az ama daha güçlü işlem: en güçlü %10 sinyal + testi geçen 72 saat tutma
    "ust10_72": {"esik": "ust10", "cikis": "sure", "vade": 72, "filtre": None},
}
# Kıyas (seçime girmez): sinyale bakmadan her coinde her an al, 72 saat tut (aynı zarar-durdur, aynı komisyon).
# Bir kural bundan iyiyse coin seçmede gerçekten bir şey biliyor demektir; piyasa düşerken bu bile zarar edebilir.
RASTGELE = {"al": {"secilen": "agirlikli", "esik": -math.inf}}
ESIK_PAYLARI = {"ust": 0.30, "ust10": 0.10}  # giriş eşiği: öğrenme dönemindeki AL skorlarının en güçlü bu kadarı
ISLEM_EN_AZ = 100       # bir işlem kuralının seçilebilmesi için hiç görülmemiş dönemlerde en az işlem
ISLEM_DONEM_EN_AZ = 20  # bir dönemin kârlı sayılması için en az işlem

KESIN_ADAYLARI = ("esit", "agirlikli", "teyitli", "genis", "ust")
UST_PAY = 0.30  # "ust": AL kararlarının skoru en yüksek %30'u
TUT = (5.0, 3.0, 24)
DILIM = 10


def kesin_adaylari(egitim, nolar, model, al_secilen):
    """Öğrenme verisiyle tüm Kesin AL adaylarının kurallarını kurar (ölçümler _hazirla ile hazırlanmış olmalı)."""
    k_agir = kurallari_ogren(egitim, nolar, model, al_secilen, "agirlikli", hazirla=False)
    out = {"esit": {**k_agir, "kesin": {**k_agir["kesin"], "secilen": "esit"}}, "agirlikli": k_agir,
           "teyitli": {**k_agir, "kesin": {**k_agir["kesin"], "teyit": True}},
           "genis": {**k_agir, "kesin": {**k_agir["kesin"], "teyit": True, "esik": k_agir["al"]["esik"]}}}
    anahtar = _anahtar(k_agir)
    al_sk = sorted(x[anahtar] for x in egitim if _al_karari(x, k_agir))
    ust_esik = al_sk[int(len(al_sk) * (1 - UST_PAY))] if al_sk else k_agir["kesin"]["esik"]
    out["ust"] = {**k_agir, "kesin": {**k_agir["kesin"], "esik": round(max(ust_esik, k_agir["al"]["esik"]), 2)}}
    for ad in KESIN_ADAYLARI[1:]:
        out[ad]["kesin"]["aday"] = ad
        if ad == "ust":  # AL ile aynı ölçü: 24 saat tut (çıkış öğrenilmez, seçim yanlılığı olmasın)
            out[ad]["kesin"].update(_cikis_bilgi(CIKISLAR.index(TUT)), btc_min=None)
            continue
        _cikis_sec(egitim, out[ad], nolar)  # çıkış (hedef/stop/süre) ve BTC filtresi öğrenme döneminde seçilir
    return out


def _pay_esigi(noktalar, kural, pay):
    """AL kararlarının skoru en yüksek 'pay' kadarının alt sınırı (en az AL eşiği). AL yoksa sonsuz: işlem açılmaz."""
    anahtar = _anahtar(kural)
    al_sk = sorted(x[anahtar] for x in noktalar if _al_karari(x, kural))
    if not al_sk:
        return math.inf
    return round(max(al_sk[min(len(al_sk) - 1, int(len(al_sk) * (1 - pay)))], kural["al"]["esik"]), 2)


def skor_dilimleri(al, anahtar):
    """AL kararlarını skora göre 10 eşit dilime böler (hiç görülmemiş dönemlerden): her dilimde 24 saatlik isabet ve
    ortalama getiri, 24 saatlik 1/1 ATR Kesin çıkışının ortalaması. Skor yükseldikçe sonuç gerçekten iyileşiyor mu?"""
    if len(al) < DILIM * 20:
        return []
    al = sorted(al, key=lambda x: x[anahtar])
    i24 = CIKISLAR.index((1.0, 1.0, 24))
    out = []
    for d in range(DILIM):
        p = al[len(al) * d // DILIM:len(al) * (d + 1) // DILIM]
        bilinen = [x for x in p if x.get("r") is not None]
        kc = [x["kc"][i24][1] for x in p if x["kc"][i24][0]]
        out.append({"skor_alt": p[0][anahtar], "skor_ust": p[-1][anahtar], "adet": len(p),
                    "eksik": len(p)-len(bilinen), "isabet": round(100*sum(map(_yukseldi,bilinen))/len(p), 3),
                    "ort_getiri": _ort(bilinen, _getiri),
                    "kesin24": round(sum(kc) / len(kc), 3) if kc else None,
                    "dususte": round(sum(1 for x in p if (x.get("p24") or 0) <= -5) / len(p) * 100, 1)})
    return out


# ------------------------------------------------------------------ dönem dönem sınav (walk-forward)

def donemler(noktalar):
    """Sınama dönemleri: ilk %40 yalnızca öğrenme; kalan süre KAT eşit parçaya bölünür. [(başlangıç, bitiş)]"""
    zamanlar = sorted({x["T"] for x in noktalar})
    n = len(zamanlar)
    sinir = [zamanlar[min(n - 1, int(n * (ILK_EGITIM + (1 - ILK_EGITIM) * f / KAT)))] for f in range(KAT)]
    sinir.append(zamanlar[-1] + 1)
    return [(sinir[f], sinir[f + 1]) for f in range(KAT) if sinir[f] < sinir[f + 1]]


def ileri_dogrulama(noktalar, nolar):
    """Her dönem için: yalnızca o döneme kadarki veriyle öğren, hiç görmediği o dönemde sına.
    Adayların (eşit, ağırlıklı, rejimli) tüm sınama dönemlerindeki sinyalleri birleştirilip karşılaştırılır;
    bir aday ancak birleşik sonuçta eşit kuraldan daha iyiyse (daha isabetli ve en az onun kadar getirili) VE
    dönemlerin çoğunda daha isabetliyse seçilir."""
    katlar, hazirlik = [], []
    havuz = {c: [] for c in ("esit",) + ADAYLAR}
    sinama_toplam = sinama_yukselen = 0
    for bas, bit in donemler(noktalar):
        egitim = [x for x in noktalar if x.get("r") is not None and x["T"] + EN_UZUN_VADE * SAAT < bas]  # sonucu (72 saatlik çıkışlar dahil) sınamaya taşan ölçüm öğrenilmez
        sinama = [x for x in noktalar if bas <= x["T"] < bit]
        if len(egitim) < 200 or not sinama:
            continue
        model = model_ogren(egitim, nolar)
        _hazirla(egitim, nolar, model)
        kurallar = {"esit": {"al": {"secilen": "esit"}, "kesin": {"secilen": "esit"}}}
        for c in ADAYLAR:
            kurallar[c] = kurallari_ogren(egitim, nolar, model, c, "esit", hazirla=False)
        _hazirla(sinama, nolar, model)
        yukselen = sum(_yukseldi(x) for x in sinama if x.get("r") is not None)
        sinama_toplam += len(sinama)
        sinama_yukselen += yukselen
        kat = {"bas": bas, "bit": bit, "egitim": len(egitim), "nokta": len(sinama),
               "eksik": sum(x.get("r") is None for x in sinama),
               "taban": round(yukselen / len(sinama) * 100, 2), "al": {}}
        for c, kural in kurallar.items():
            al = [x for x in sinama if _al_karari(x, kural)]
            havuz[c] += al
            kat["al"][c] = _al_ozeti(al, len(sinama), yukselen / len(sinama))
        katlar.append(kat)
        hazirlik.append((egitim, sinama, model))
    if not katlar:
        raise SystemExit("Dönem dönem sınav için yeterli geçmiş yok")
    taban = sinama_yukselen / sinama_toplam
    al = {c: _al_ozeti(liste, sinama_toplam, taban) for c, liste in havuz.items()}
    kazanma = {c: sum(1 for k in katlar if _donemde_daha_isabetli(k["al"][c], k["al"]["esit"])) for c in ADAYLAR}
    uygun = [c for c in ADAYLAR if _daha_iyi_al(al[c], al["esit"]) and kazanma[c] * 2 > len(katlar)]
    al_secilen = "esit"
    for c in ADAYLAR:  # basitten karmaşığa: daha karmaşık kural ancak önce seçileni de geçerse seçilir
        if c in uygun and (al_secilen == "esit" or _daha_iyi_al(al[c], al[al_secilen])):
            al_secilen = c

    # İkinci incelemenin ailesi sabit. Tüm dilimlerde kazanan AL kuralıyla aynı yılları yeniden puanlama.
    # Aşağıdaki tüm işlem, bildirim ve eski Kesin AL karşılaştırmaları ağırlıklı AL üzerinde yapılır.
    #   esit      eşit kriterler (yalnızca AL kuralı eşitken sinyal verebilir)
    #   agirlikli skor eşiği (skorun en yüksek küçük bir kısmı)
    #   teyitli   skor eşiği + teyit: fiyat 24 saatin dibinden dönmüş, trend / hacim botları da yükseliş diyor
    #   genis     her AL kararı + teyit (çok daha fazla sinyal)
    # Her adayın çıkışı ve BTC filtresi öğrenme döneminde seçilir; adaylar hiç görmediği dönemlerde karşılaştırılır.
    havuz_k = {ad: [] for ad in KESIN_ADAYLARI}
    eksik_k = dict.fromkeys(KESIN_ADAYLARI, 0)
    dilim_havuz, islem_havuz, taban_havuz = [], {ad: [] for ad in ISLEM_ADAYLARI}, []
    kayip = dict.fromkeys((*ISLEM_ADAYLARI, "rastgele72"), 0)
    bildirim_say = {"sinyal": {"adet": 0, "hedef": 0, "stop": 0}, "rastgele": {"adet": 0, "hedef": 0, "stop": 0}}
    for kat, (egitim, sinama, model) in zip(katlar, hazirlik):
        _hazirla(egitim, nolar, model)
        kurallar_k = kesin_adaylari(egitim, nolar, model, "agirlikli")
        kat["islem_al"] = "agirlikli"
        esikler = {"ust": kurallar_k["ust"]["kesin"]["esik"],  # öğrenme dönemindeki AL skorlarının en güçlü %30'u
                   "ust10": _pay_esigi(egitim, kurallar_k["agirlikli"], ESIK_PAYLARI["ust10"])}
        bil_esik = _pay_esigi(egitim, kurallar_k["agirlikli"], BILDIRIM_PAY)
        _hazirla(sinama, nolar, model)
        # Sonraki katın _hazirla çağrısı aynı sözlükleri değiştirir. Bu katın puanlarını sabitle.
        dilim_havuz += [{a: x.get(a) for a in ("sk", "kc", "r", "p24")}
                         for x in sinama if _al_karari(x, kurallar_k["agirlikli"])]
        kat["islem"] = {}
        for ad, a in ISLEM_ADAYLARI.items():
            eksikler = []
            isl = islem_simulasyonu(sinama, kurallar_k["agirlikli"], esikler.get(a["esik"]),
                                    cikis=a["cikis"], vade=a["vade"], filtre=a["filtre"], hedef=a.get("hedef"),
                                    son_giris=kat["bit"] - a["vade"] * SAAT, eksikler=eksikler)
            islem_havuz[ad] += isl
            kayip[ad] += len(eksikler)
            kat["islem"][ad] = _islem_ozeti(isl, len(eksikler))
        eksikler = []
        isl = islem_simulasyonu(sinama, RASTGELE, cikis="sure", vade=72, son_giris=kat["bit"] - 72*SAAT, eksikler=eksikler)
        taban_havuz += isl
        kayip["rastgele72"] += len(eksikler)
        kat["islem"]["rastgele72"] = _islem_ozeti(isl, len(eksikler))
        # Telegram güçlü AL bildirimindeki olasılık: öğrenme dönemindeki en güçlü %10 eşiği, hiç görülmemiş dönemde
        kat["bildirim"] = {"esik": bil_esik if math.isfinite(bil_esik) else None}
        for ad, (kr, es) in {"sinyal": (kurallar_k["agirlikli"], bil_esik), "rastgele": (RASTGELE, -math.inf)}.items():
            say = hedef_olasiligi(sinama, kr, es, tek=ad == "sinyal",
                                    son_giris=kat["bit"] - BILDIRIM_VADE*SAAT)
            for a in say:
                bildirim_say[ad][a] = bildirim_say[ad].get(a, 0) + say[a]
            kat["bildirim"][ad] = _olasilik_orani(say)
        anahtar = _anahtar(kurallar_k["agirlikli"])
        kat["kesin"] = {}
        for ad, kural in kurallar_k.items():
            c = _cikis(kural)
            eksikler = []
            liste = _kesin_sonuclari(sinama, kural, nolar, kat["bit"] - CIKISLAR[c][2]*SAAT, eksikler)
            havuz_k[ad] += liste
            eksik_k[ad] += len(eksikler)
            kat["kesin"][ad] = {**_kesin_ozeti(liste, len(eksikler)), **_cikis_bilgi(c), "btc_min": kural["kesin"].get("btc_min"),
                                "esik": kural["kesin"].get("esik")}
    kesin_ist = {ad: _kesin_ozeti(liste, eksik_k[ad]) for ad, liste in havuz_k.items()}
    for ad in KESIN_ADAYLARI[1:]:
        kesin_ist[ad]["cikislar"] = [[k["kesin"][ad]["hedef_atr"], k["kesin"][ad]["stop_atr"], k["kesin"][ad]["vade_saat"],
                                      k["kesin"][ad]["btc_min"]] for k in katlar]
    karli_donem = {ad: sum(1 for k in katlar if k["kesin"][ad]["adet"] >= 5 and (k["kesin"][ad]["tam_kayip_net"] or 0) > 0)
                   for ad in KESIN_ADAYLARI}
    uygun = [ad for ad in KESIN_ADAYLARI if _kesin_karli(kesin_ist[ad], [k["kesin"][ad] for k in katlar])]
    # kârlı adaylardan sinyal başına ortalama getirisi en yüksek olan; hiçbiri kârlı değilse Kesin AL verilmez
    kesin_secilen = max(uygun, key=lambda ad: kesin_ist[ad]["tam_kayip_net"]) if uygun else "yok"
    k_kazanma = karli_donem.get(kesin_secilen, max(karli_donem.values()))
    islem_ist = {ad: _islem_ozeti(v, kayip[ad]) for ad, v in islem_havuz.items()}
    islem_karli = {ad: sum(1 for k in katlar if (k["islem"][ad]["adet"] or 0) >= ISLEM_DONEM_EN_AZ
                           and (k["islem"][ad]["tam_kayip_net"] or 0) > 0) for ad in ISLEM_ADAYLARI}
    # Belirsiz girişlerin hepsi tam kayıp olsa bile iki koşul da geçilmeli.
    uygun = [ad for ad, x in islem_ist.items() if x["adet"] >= ISLEM_EN_AZ and x["tam_kayip_net"] - x["ss"] > 0
             and islem_karli[ad] * 2 > len(katlar)]
    islem_secilen = max(uygun, key=lambda ad: islem_ist[ad]["tam_kayip_net"]) if uygun else "yok"
    if al_secilen != "agirlikli":  # Başka modelin eşik ve sonuçlarını bu modele taşımayız.
        islem_secilen = kesin_secilen = "yok"
    return {
        "katlar": katlar, "sinama_nokta": sinama_toplam,
        "al": {**al, "secilen": al_secilen, "kazanma": kazanma},
        "kesin": {**kesin_ist, "secilen": kesin_secilen, "kazanma": k_kazanma, "karli_donem": karli_donem},
        "skor_dilimleri": skor_dilimleri(dilim_havuz, anahtar),
        "islem": {"al_ailesi": "agirlikli", "deney": True, **islem_ist, "rastgele72": _islem_ozeti(taban_havuz, kayip["rastgele72"]), "secilen": islem_secilen, "karli_donem": islem_karli,
                  "adaylar": {ad: dict(a) for ad, a in ISLEM_ADAYLARI.items()}},
        "bildirim": {ad: _olasilik_orani(say) for ad, say in bildirim_say.items()},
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


def analiz(noktalar, nolar):
    """Dönem dönem sına → kuralı seç → tüm veriyle yeniden öğren."""
    dogrulama = ileri_dogrulama(noktalar, nolar)
    # Sonuç bilinmiyorsa eğitim etiketi verme. Sınavda eksik sayılarını yukarıda sakladık.
    noktalar = [x for x in noktalar if x.get("r") is not None]
    al_secilen, kesin_secilen = dogrulama["al"]["secilen"], dogrulama["kesin"]["secilen"]
    # Canlı kullanım için tüm veriyle yeniden öğren (sınanan yöntemin aynısı)
    model = model_ogren(noktalar, nolar)
    if kesin_secilen in ("yok", "esit"):
        kural = kurallari_ogren(noktalar, nolar, model, al_secilen, kesin_secilen)
    else:  # canlıda Kesin AL skor eşiğiyle çalışır; aday ayrıntıları (teyit, eşik, çıkış) kural['kesin']'de
        _hazirla(noktalar, nolar, model)
        kural = kesin_adaylari(noktalar, nolar, model, al_secilen)[kesin_secilen]
    _hazirla(noktalar, nolar, model)
    sabit = kurallari_ogren(noktalar, nolar, model, "agirlikli", "esit", hazirla=False)
    h0 = _pay_esigi(noktalar, sabit, BILDIRIM_PAY)
    kural["radar"] = {"al": sabit["al"]["esik"], "esik": h0 if math.isfinite(h0) else None}
    anahtar = _anahtar(kural)
    al_sk = sorted(x[anahtar] for x in noktalar if _al_karari(x, kural))
    secilen = dogrulama["islem"]["secilen"]
    a = ISLEM_ADAYLARI.get(secilen, ISLEM_ADAYLARI["guclu"])  # kârlı kural yoksa canlıda yeni işlem açılmaz
    pay = ESIK_PAYLARI.get(a["esik"])
    ust = round(max(al_sk[int(len(al_sk) * (1 - pay))], kural["al"]["esik"]), 2) \
        if pay and al_sk and kural["al"]["secilen"] != "esit" else None
    kural["islem"] = {"secilen": secilen, "acik": secilen != "yok" and (not pay or ust is not None),
                      "deney": True, "giris_esigi": ust if pay else kural["al"]["esik"],
                      "cikis": a["cikis"], "filtre": a["filtre"], "stop_atr": ISLEM_STOP_ATR, "vade_saat": a["vade"],
                      "komisyon": KOMISYON, "hedef": a.get("hedef"),
                      # bilgi amaçlı hedef: seçilen kuralla kârla kapanan işlemlerin ortanca (brüt) kazancı
                      "referans_hedef_yuzde": (dogrulama["islem"].get(secilen) or {}).get("kazanan_ortanca")}
    # Telegram güçlü AL bildirimi: AL skorlarının en güçlü %10'u (tüm veriyle) ve hiç görülmemiş dönemlerde ölçülen
    # olasılık (vade saat içinde zarar-durdurdan önce +hedef %; aynı ölçü rastgele girişte)
    bil = dogrulama.get("bildirim") or {}
    kural["bildirim"] = {"esik": kural["radar"]["esik"] if al_secilen == "agirlikli" else None,
                         "pay": BILDIRIM_PAY, "hedef_yuzde": BILDIRIM_HEDEF, "vade_saat": BILDIRIM_VADE,
                         "en_fazla_stop": ISLEM_EN_FAZLA_STOP, "sinyal": bil.get("sinyal"), "rastgele": bil.get("rastgele")}
    return {"taban": model["taban"], "ist": model["ist"], "kural": kural, "rejim": model["rejim_bilgi"],
            "dogrulama": dogrulama, "tutarlilik": donem_tutarliligi(noktalar, nolar)}


def _ana_kod(kodlar):
    """Botun en önemli yönlü sinyali: ağırlığı olan, yoksa en anlamlı (panel ve denetçi de aynı sırayı kullanır)."""
    yonlu = [(k, s) for k, s in kodlar.items() if k != "!"]
    if not yonlu:
        return None
    return max(yonlu, key=lambda x: (abs(x[1].get("agirlik", 0)) > 0, abs(x[1]["z"])))[0]


def rapor(sonuc, noktalar, nolar, adlar, sure, coin_sayisi):
    eksik = sum(x.get("r") is None for x in noktalar)
    nokta_sayisi = len(noktalar)
    baslangic, bitis = noktalar[0]["T"], noktalar[-1]["T"]
    noktalar = [x for x in noktalar if x.get("r") is not None]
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
    katlar = [{**k, "bas": iso(k["bas"]), "bit": iso(min(k["bit"], bitis))} for k in d["katlar"]]
    return {
        "guncelleme": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "sure_sn": round(sure),
        "donem": {"bas": iso(baslangic), "bit": iso(bitis), "coin": coin_sayisi,
                  "nokta": nokta_sayisi, "etiket_eksik": eksik, "olculen": len(noktalar), "adim_saat": ADIM, "vade_saat": VADE,
                  "gun": round((bitis - baslangic) / GUN),
                  "ilk_egitim_bit": katlar[0]["bas"], "kat": len(katlar), "sinama_nokta": d["sinama_nokta"],
                  "delist": len(DELIST), "delist_coinler": DELIST[:60]},
        "taban": round(sonuc["taban"] * 100, 2),
        "rejim": sonuc["rejim"],
        "botlar": botlar,
        "kural": sonuc["kural"],
        "karsilastirma": {"al": d["al"], "kesin": d["kesin"], "skor_dilimleri": d.get("skor_dilimleri", []),
                          "islem": {**d.get("islem", {}), "komisyon": KOMISYON}, "bildirim": d.get("bildirim")},
        "katlar": katlar,
        "test_edilemeyen": sorted(TEST_EDILEMEZ - {70}),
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
    for ad, adaylar in (("al", ("esit",) + ADAYLAR), ("kesin", KESIN_ADAYLARI)):
        for kural in adaylar:
            print(f"  {ad.upper():<5} {kural:<9} {k[ad][kural]}")
        print(f"  {ad.upper()} kazanma: {k[ad]['kazanma']} → seçilen kural: {k[ad]['secilen']}")
    for ad, x in (k.get("islem") or {}).items():
        print(f"  İŞLEM {ad}: {x}")
    for i, x in enumerate(k.get("skor_dilimleri") or []):
        print(f"  dilim {i + 1}: skor {x['skor_alt']}–{x['skor_ust']} n={x['adet']} isabet %{x['isabet']} "
              f"24s {x['ort_getiri']} kesin24 {x['kesin24']} düşüşte %{x['dususte']}")
    print("Bot  hüküm        uyarı%  görüş%  sinyaller (n, isabet, fark, z, ağırlık, dönemler)")
    for no, b in sorted(r["botlar"].items(), key=lambda x: int(x[0])):
        if not b["test"]:
            continue
        parca = "  ".join(f"{kd}:{s['n']},x{s['oran']},{s['z']:+}" if kd == "!" else
                          f"{kd}:{s['n']},{s['isabet']}%,{s['fark']:+},{s['z']:+},{s['agirlik']:+},{s.get('donem')}"
                          for kd, s in b["kodlar"].items())
        print(f"#{no:<3} {b['hukum']:<12} {b['uyari_orani']!s:>6} {b['gorus_orani']!s:>7}  {adlar[int(no)][:24]:<24} "
              f"{b.get('tutarlilik')} {parca}")


DOKUM_ALAN = ("s", "T", "k", "r", "c", "l", "hi", "v", "atr", "b", "p24", "dip", "h", "bt", "ct", "r72", "dd24", "dd72", "o")


def _dokum_ac(yol, kip):
    """.xz uzantılıysa lzma, değilse gzip (eski dökümler) ile açar."""
    import gzip
    import lzma
    yol = pathlib.Path(yol)
    return (lzma.open if yol.suffix == ".xz" else gzip.open)(yol, kip, encoding="utf-8")


def dokum_yaz(noktalar, nolar, veriler, yol):
    """Araştırma için tüm ölçümleri sıkıştırılmış tek dosyaya yazar (yeni kurallar botları yeniden çalıştırmadan
    denenebilsin diye; canlı karar kullanmaz). T saat cinsinden, s sembol sırası. Sütun düzeni + xz: satır düzeni +
    gzip'e göre ~%40 küçük (3 yıllık 114 coinlik döküm GitHub'ın 100 MB dosya sınırını aşıyordu)."""
    semboller = sorted({x["s"] for x in noktalar})
    si = {s: i for i, s in enumerate(semboller)}
    noktalar = sorted(noktalar, key=lambda x: (si[x["s"]], x["T"]))  # aynı coinin ardışık saatleri: daha iyi sıkışır

    def y(v, n):
        return None if v is None else round(v, n)
    yuvarla = {"r": 4, "v": 0, "atr": 6, "b": 3, "p24": 3, "dip": 3, "h": 0, "r72": 4, "dd24": 4, "dd72": 4}
    sutunlar = {"s": [si[x["s"]] for x in noktalar], "T": [x["T"] // SAAT for x in noktalar]}
    for alan in DOKUM_ALAN[2:]:
        n = yuvarla.get(alan)
        sutunlar[alan] = [y(x.get(alan), n) if n is not None else x.get(alan) for x in noktalar]
    gunluk = {s: [[m.t // SAAT, m.o, m.h, m.l, m.c, round(m.qv)] for m in d["1d"]] for s, d in (veriler or {}).items()}
    with _dokum_ac(yol, "wt") as f:
        json.dump({"surum": 2, "etiket_eksik": sum(x.get("r") is None for x in noktalar),
                   "nolar": nolar, "semboller": semboller, "alanlar": DOKUM_ALAN, "sutunlar": sutunlar,
                   "gunluk": gunluk, "oi_kayit": {s: len(d.get("oi") or []) for s, d in (veriler or {}).items()}},
                  f, separators=(",", ":"))


def dokum_oku(yol):
    """dokum_yaz'ın yazdığını ölçüm listesine geri çevirir (kc boş: Kesin çıkışları araştırmada yeniden hesaplanır).
    Eski satır düzenli .gz dökümleri de okunur. Dosya yoksa parçaları (yol.00, yol.01, …) birleştirilir."""
    yol = pathlib.Path(yol)
    if not yol.exists():
        parcalar = sorted(yol.parent.glob(yol.name + ".[0-9][0-9]"))
        if not parcalar:
            raise FileNotFoundError(yol)
        with open(yol, "wb") as f:
            for p in parcalar:
                f.write(p.read_bytes())
    with _dokum_ac(yol, "rt") as f:
        d = json.load(f)
    bos = [(None, None)] * len(CIKISLAR)
    if "sutunlar" in d:
        satirlar = zip(*(d["sutunlar"][a] for a in d["alanlar"]))
    else:
        satirlar = d["noktalar"]
    noktalar = []
    for p in satirlar:
        x = dict(zip(d["alanlar"], p))
        x["s"], x["T"], x["kc"] = d["semboller"][x["s"]], x["T"] * SAAT, bos
        noktalar.append(x)
    return noktalar, d["nolar"], d


def calistir(veriler=None, korku=None, cikti=None, adim=ADIM, is_parcacigi=None, hazir=None):
    """hazir: önceden hesaplanmış (noktalar, nolar) — testlerde aynı hesabı iki kez yapmamak için."""
    bas = time.time()
    if veriler is None:
        veriler, korku = veri_cek(int(os.environ.get("GERITEST_COIN", 150)),
                                  int(os.environ.get("GERITEST_SAAT", 17520)))
    print(f"{len(veriler)} coinin verisi hazır ({time.time() - bas:.0f} sn). Botlar geçmişte çalıştırılıyor…", flush=True)
    noktalar, nolar = hazir or noktalari_hesapla(veriler, korku or [], adim, is_parcacigi)
    if sum(x.get("r") is not None for x in noktalar) < 200:
        raise SystemExit(f"Geri test için yeterli ölçüm yok ({len(noktalar)})")
    print(f"{len(noktalar)} ölçüm ({time.time() - bas:.0f} sn). Analiz ediliyor…", flush=True)
    if os.environ.get("GERITEST_DOKUM"):
        dokum = (cikti or VERI / "geritest.json").parent / "noktalar.json.xz"
        dokum.parent.mkdir(parents=True, exist_ok=True)
        dokum_yaz(noktalar, nolar, veriler, dokum)
        print(f"Araştırma dökümü: {dokum} ({dokum.stat().st_size / 1e6:.1f} MB)", flush=True)
    adlar = {no: ad for no, ad, _, _ in tum_botlar()}
    sonuc = analiz(noktalar, nolar)
    r = rapor(sonuc, noktalar, nolar, adlar, time.time() - bas, len(veriler))
    yol = cikti or VERI / "geritest.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    ozet_yaz(r, adlar)
    print(f"Bitti: {time.time() - bas:.0f} sn")
    return r


if __name__ == "__main__":
    calistir()
