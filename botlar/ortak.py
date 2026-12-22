"""Tüm botların ortak çatısı: veri çekme, göstergeler, bot kaydı.

Yalnızca izleme yapar. API anahtarı yok, emir yok. Sadece Python standart kütüphanesi.
"""
import http.client
import json
import math
import threading
import urllib.error
import urllib.parse
import statistics
import time
import urllib.request

# Binance ABD IP'lerini (GitHub sunucuları) 451 ile engelliyor; bu adres herkese açık veri aynasıdır.
BINANCE_ADRESLERI = ("https://data-api.binance.vision", "https://api.binance.com")
KULLANICI = {"User-Agent": "CoinIzlemeBotu/1.0"}

KAYIT = []  # (no, ad, aciklama, fonksiyon)


def bot(no, ad, aciklama):
    """Bir fonksiyonu numaralı bot olarak kaydeder."""
    def sar(f):
        KAYIT.append((no, ad, aciklama, f))
        return f
    return sar


class VeriYok(Exception):
    """Botun ihtiyaç duyduğu veri alınamadı."""


class KisaGecmis(VeriYok):
    """Biçimi ve kapanışı doğrulanmış seri grafik için yeterli olabilir."""

    def __init__(self, mumlar, aralik, alt_sinir):
        super().__init__(f"geçmiş kısa: {len(mumlar)} adet {aralik} mum (en az {alt_sinir})")
        self.mumlar = mumlar


class Sonuc:
    def __init__(self, uyari, mesaj, yon=None, egilim=None):
        self.uyari = bool(uyari)
        self.mesaj = mesaj
        self.yon = yon  # uyarının yönü: "yukari" / "asagi" / None
        self.egilim = egilim  # uyarı olmasa da botun görüşü (sohbette kullanılır)

    @property
    def gorus(self):
        return self.yon if self.uyari else self.egilim


def uyari(mesaj, yon=None):
    return Sonuc(True, mesaj, yon)


def normal(mesaj, egilim=None):
    return Sonuc(False, mesaj, egilim=egilim)


def yon_of(kosul):
    """True -> 'yukari', False -> 'asagi'."""
    return "yukari" if kosul else "asagi"


# ---------------------------------------------------------------- veri

_DURAK = {}
_KILIT = threading.Lock()


def json_getir(url, deneme=3):
    """Sınırlama gelince aynı kaynağa diğer işçiler de yeni istek yollamaz."""
    host = urllib.parse.urlsplit(url).hostname or ""
    kaynak = "binance" if host.endswith((".binance.com", ".binance.vision")) else host
    son_hata = None
    for i in range(deneme):
        with _KILIT:
            kalan = _DURAK.get(kaynak, 0) - time.monotonic()
        if kalan > 0:
            raise VeriYok(f"{host} istek sınırı, {math.ceil(kalan)} sn bekleniyor")
        try:
            req = urllib.request.Request(url, headers=KULLANICI)
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code in (418, 429):
                try:
                    ara = max(1, int((e.headers or {}).get("Retry-After", 60)))
                except (ValueError, TypeError):
                    ara = 60
                with _KILIT:
                    _DURAK[kaynak] = max(_DURAK.get(kaynak, 0), time.monotonic() + ara)
                raise VeriYok(f"{host} HTTP {e.code}, {ara} sn bekleniyor") from e
            if 400 <= e.code < 500:
                raise VeriYok(f"{host} HTTP {e.code}") from e
            son_hata = e
        except (ValueError, OSError, http.client.HTTPException) as e:
            son_hata = e
        if i+1 < deneme:
            time.sleep(1.5 * (i + 1))
    raise VeriYok(f"{host} {type(son_hata).__name__}")


def json_gonder(url, govde, deneme=3):
    """JSON gövdeli POST isteği (Hyperliquid gibi POST ile veri veren herkese açık API'ler için)."""
    son_hata = None
    veri = json.dumps(govde).encode()
    for i in range(deneme):
        try:
            req = urllib.request.Request(url, data=veri, headers={**KULLANICI, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.load(resp)
        except Exception as e:
            son_hata = e
            time.sleep((10 if "429" in str(e) else 1.5) * (i + 1))  # 429: istek sınırı, daha uzun bekle
    raise VeriYok(f"{url}: {son_hata}")


# ---------------------------------------------------------------- vadeli işlem verisi (yalnızca okuma)
# Önce Binance vadeli işlemler; bulunduğu bölgeden erişilemezse herkese açık Hyperliquid API'si. Fonlama oranları
# kaynaktan bağımsız olarak "8 saatlik eşdeğer, yüzde" birimine çevrilir (Binance 8 saatte bir, Hyperliquid saatte bir öder).
FAPI = "https://fapi.binance.com"
HL = "https://api.hyperliquid.xyz/info"
KAYNAK_DURUMU = {}  # hangi vadeli kaynağın çalıştığı (çalışma günlüğü için)


def _taban(sembol):
    return sembol[:-4] if sembol.endswith("USDT") else sembol


def _normallestir(olaylar):
    """[(t_ms, oran)] → [(t_ms, 8 saatlik eşdeğer oran %)]; ödeme aralığı olaylardan çıkarılır."""
    # İlk ödemenin süresi bilinmiyor. Yalnız geçmiş aralığı kullan.
    sirali = sorted(dict(olaylar).items())
    out = []
    for (once, _), (t, r) in zip(sirali, sirali[1:]):
        saat = round((t - once) / 3_600_000)
        if saat in (1, 2, 4, 8) and abs(t - once - saat * 3_600_000) <= 60_000:
            out.append((t, r * 800 / saat))
    if not out:
        raise VeriYok("Ödeme süresi doğrulanamadı")
    return out


def _fonlama_binance(sembol, bas_ms, bit_ms):
    son = None
    for ad in (sembol, "1000" + sembol):
        out, t = [], bas_ms
        try:
            while t < bit_ms:
                d = json_getir(f"{FAPI}/fapi/v1/fundingRate?symbol={ad}&startTime={t}&endTime={bit_ms}&limit=1000", deneme=2)
                out += [(int(x["fundingTime"]), float(x["fundingRate"])) for x in d]
                if len(d) < 1000:
                    break
                t = int(d[-1]["fundingTime"]) + 1
            if out:
                return out
        except VeriYok as e:
            son = e
    raise son or VeriYok(f"Binance vadelide {sembol} yok")


def _fonlama_hl(sembol, bas_ms, bit_ms):
    son = None
    for ad in (_taban(sembol), "k" + _taban(sembol)):
        out, t = [], bas_ms
        try:
            while t < bit_ms:
                d = json_gonder(HL, {"type": "fundingHistory", "coin": ad, "startTime": t, "endTime": bit_ms},
                                deneme=2 if bit_ms - bas_ms < 7 * 86_400_000 else 6)  # uzun geçmişte istek sınırına takılabilir
                if not d:
                    break
                out += [(int(x["time"]), float(x["fundingRate"])) for x in d]
                if len(d) < 500:
                    break
                t = int(d[-1]["time"]) + 1
            if out:
                return out
        except VeriYok as e:
            son = e
    raise son or VeriYok(f"Hyperliquid'de {sembol} yok")


def fonlama_gecmisi(sembol, bas_ms, bit_ms=None):
    """Fonlama oranı geçmişi [(t_ms, 8 saatlik eşdeğer %)] (eskiden yeniye). Kaynak sırası: Binance, Hyperliquid."""
    bit_ms = bit_ms or int(time.time() * 1000)
    hatalar = []
    for ad, f in (("binance", _fonlama_binance), ("hyperliquid", _fonlama_hl)):
        if KAYNAK_DURUMU.get(ad) is False:
            continue  # bu çalışmada erişilemediği görüldü
        try:
            out = _normallestir(f(sembol, bas_ms, bit_ms))
            KAYNAK_DURUMU[ad] = True
            return out
        except VeriYok as e:
            hatalar.append(f"{ad}: {e}")
            if any(k in str(e) for k in ("451", "403", "Name or service", "Tunnel")):  # zaman aşımı / 429 geçicidir
                KAYNAK_DURUMU[ad] = False  # bölge engeli / erişim yok: diğer coinlerde tekrar deneme
    raise VeriYok("fonlama verisi yok (" + "; ".join(hatalar) + ")")


def binance(yol):
    son = None
    for taban in BINANCE_ADRESLERI:
        try:
            return json_getir(taban + yol, deneme=2)
        except VeriYok as e:
            son = e
    raise son


def kapanmis_yollar(genel, sembol, bas_sn, bit_sn, araliklar=("15m", "1h")):
    """Başlangıçtan sonra açılıp vade veya tarama anına kadar kapanan ardışık mumlar.

    15 dakikalık kaynakta ilk veya son kısmi 15 dakika, saatlikte kısmi saat
    ölçülemez. İlk eksikte dur. Tamamlanmamış yol bir süre çıkışı kanıtlamaz.
    """
    for aralik in araliklar:
        adim = {"15m": 900_000, "1h": 3_600_000}[aralik]
        ilk = math.ceil(bas_sn*1000/adim)*adim
        son = math.floor(bit_sn*1000/adim)*adim
        if ilk >= son:
            continue
        try:
            mumlar = genel.veri(sembol).mumlar(aralik)
        except VeriYok:
            continue
        yol = []
        for m in mumlar or []:
            if m.t < ilk:
                continue
            if m.t >= son or m.t != ilk + len(yol)*adim:
                break
            yol.append(m)
        if yol:
            yield yol, adim, len(yol)*adim == son-ilk


def hedefe_degdi(yuksek, hedef):
    # 100 * 1.1 == 110.00000000000001. Yalnız ikili gösterim hatasına pay bırak.
    # Sabit fiyat toleransı, çok ucuz coinlerde gerçek bir fiyat adımını silebilir.
    return yuksek >= hedef or math.isclose(yuksek, hedef, rel_tol=9e-16)


def stopa_degdi(dusuk, stop):
    return dusuk <= stop or math.isclose(dusuk, stop, rel_tol=9e-16)


class Mum:
    __slots__ = ("t", "o", "h", "l", "c", "v", "qv", "n", "tb")

    def __init__(self, x):
        self.t = int(x[0])
        self.o, self.h, self.l, self.c, self.v = (float(x[i]) for i in range(1, 6))
        self.qv = float(x[7])   # USDT cinsinden hacim
        self.n = int(x[8])      # işlem sayısı
        self.tb = float(x[9])   # alıcı-taker hacmi (coin)


class Veri:
    """Bir sembolün verisini ihtiyaç olduğunda bir kez çeker ve önbelleğe alır."""

    ARALIK_LIMIT = {"15m": 300, "1h": 500, "1d": 400}
    EN_AZ_MUM = {"15m": 100, "1h": 300, "1d": 70}  # yeni listelenen coinlerde botlar çökmesin

    def __init__(self, sembol, genel):
        self.sembol = sembol
        self.genel = genel  # sembolden bağımsız, tüm botların paylaştığı veri
        self._onbellek = {}

    def _al(self, anahtar, uret):
        if anahtar not in self._onbellek:
            try:
                self._onbellek[anahtar] = uret()
            except VeriYok as e:
                self._onbellek[anahtar] = e
        deger = self._onbellek[anahtar]
        if isinstance(deger, VeriYok):
            raise deger
        return deger

    def zaman(self):
        """Şimdiki zaman (sn). Geri testte geçmişteki an döner."""
        return time.time()

    def mumlar(self, aralik):
        """Yalnızca kapanmış mumlar (eskiden yeniye)."""
        def uret():
            ham = binance(f"/api/v3/klines?symbol={self.sembol}&interval={aralik}"
                          f"&limit={self.ARALIK_LIMIT[aralik]}")
            adim = {"15m": 900000, "1h": 3600000, "1d": 86400000}[aralik]
            bit = self.genel.kesit_ms // adim * adim
            try:
                mumlar = [Mum(x) for x in ham if int(x[6]) < bit]
            except (KeyError, IndexError, TypeError, ValueError, OverflowError) as e:
                raise VeriYok("Mum biçimi hatalı") from e
            # Bozuk değerli mum kabul edilmez. Son kapanmış mum, kesimden hemen önceki mum olmalı (bayat veri değil).
            # Aradaki boşluklar (Binance bakımları) reddedilmez: tüm coini kaybetmeye değmez.
            for x in mumlar:
                if (not all(math.isfinite(y) for y in (x.o, x.h, x.l, x.c, x.v, x.qv, x.tb))
                        or not 0 < x.l <= min(x.o, x.c) <= max(x.o, x.c) <= x.h
                        or not 0 <= x.tb <= x.v * (1 + 1e-9) or x.qv < 0 or x.n < 0):
                    raise VeriYok("Mum değeri geçersiz")
            if any(x.t % adim for x in mumlar) or any(a.t >= b.t for a,b in zip(mumlar, mumlar[1:])):
                raise VeriYok(f"{aralik} mum zamanı veya sırası hatalı")
            if mumlar and mumlar[-1].t != bit - adim:
                raise VeriYok(f"Son kapanmış {aralik} mum güncel değil")
            if len(mumlar) < self.EN_AZ_MUM[aralik]:
                raise KisaGecmis(mumlar, aralik, self.EN_AZ_MUM[aralik])
            return mumlar
        return self._al(("mum", aralik), uret)

    def ticker(self):
        return self._al("ticker", lambda: binance(f"/api/v3/ticker/24hr?symbol={self.sembol}"))

    def fiyat(self):
        try:
            t = self.ticker()
            f = float(t["lastPrice"])
            kesim = getattr(self.genel, "kesit_ms", None)
            if (kesim and t.get("closeTime") and abs(int(t["closeTime"]) - kesim) > 900_000
                    or not math.isfinite(f) or f <= 0):
                raise VeriYok("Fiyat geçersiz veya güncel değil")
            return f
        except (KeyError, AttributeError, TypeError, ValueError, OverflowError) as e:
            raise VeriYok("Fiyat okunamadı") from e

    def defter(self):
        def uret():
            d = binance(f"/api/v3/depth?symbol={self.sembol}&limit=500")
            return ([(float(p), float(q)) for p, q in d["bids"]],
                    [(float(p), float(q)) for p, q in d["asks"]])
        return self._al("defter", uret)

    def islemler(self):
        """Son 1000 toplu işlem: (fiyat, miktar, zaman_ms, alici_mi_taker)."""
        def uret():
            ham = binance(f"/api/v3/aggTrades?symbol={self.sembol}&limit=1000")
            return [(float(x["p"]), float(x["q"]), int(x["T"]), not x["m"]) for x in ham]
        return self._al("islemler", uret)

    def fonlama(self):
        """Son 4 günün ödenmiş fonlama oranları [(t_ms, 8 saatlik eşdeğer %)] (eskiden yeniye)."""
        simdi = int(self.zaman() * 1000)
        return self._al("fonlama", lambda: fonlama_gecmisi(self.sembol, simdi - 4 * 86_400_000, simdi))

    def acik_pozisyon(self):
        """Açık pozisyon geçmişi [(t_ms, $)] (eskiden yeniye): Binance'in saatlik geçmişi; yoksa yalnızca şimdiki
        değer (Hyperliquid) — bot geçmişi kendi hafızasında biriktirir."""
        def uret():
            if KAYNAK_DURUMU.get("binance_oi") is not False:
                for ad in (self.sembol, "1000" + self.sembol):
                    try:
                        d = json_getir(f"{FAPI}/futures/data/openInterestHist?symbol={ad}&period=1h&limit=30", deneme=2)
                        if d:
                            return [(int(x["timestamp"]), float(x["sumOpenInterestValue"])) for x in d]
                    except VeriYok as e:
                        if any(k in str(e) for k in ("451", "403", "timed out", "Tunnel")):
                            KAYNAK_DURUMU["binance_oi"] = False
                            break
            ctx = self.genel.hl_baglam()
            for ad in (_taban(self.sembol), "k" + _taban(self.sembol)):
                if ad in ctx:
                    c = ctx[ad]
                    return [(int(self.zaman() * 1000), float(c["openInterest"]) * float(c["markPx"]))]
            raise VeriYok("açık pozisyon verisi yok")
        return self._al("acik_pozisyon", uret)

    def baska(self, sembol):
        return self.genel.veri(sembol)


class Genel:
    """Sembolden bağımsız veriler (korku-açgözlülük, toplam piyasa) ve semboller arası paylaşım."""

    def __init__(self):
        self.kesit_ms = int(time.time() * 1000)  # tur başına tek kesim: tüm coinlerin "kapanmış mum" sınırı aynı
        self._veriler = {}
        self._onbellek = {}
        self.semboller = []  # analiz edilen coin evreni (göreli güç botları kıyas için kullanır)

    def veri(self, sembol):
        if sembol not in self._veriler:
            self._veriler[sembol] = Veri(sembol, self)
        return self._veriler[sembol]

    def _al(self, anahtar, uret):
        if anahtar not in self._onbellek:
            try:
                self._onbellek[anahtar] = uret()
            except VeriYok as e:
                self._onbellek[anahtar] = e
        d = self._onbellek[anahtar]
        if isinstance(d, VeriYok):
            raise d
        return d

    def tum_tickerlar(self):
        """Binance'teki tüm sembollerin 24 saatlik özeti (tek istek)."""
        return self._al("tum_ticker", lambda: binance("/api/v3/ticker/24hr"))

    def delist_json(self, url):
        """Binance delist duyuruları (calistir.delist_kontrol); tek deneme, erişilemezse VeriYok."""
        return self._al("delist", lambda: json_getir(url, deneme=1))

    def duyuru_json(self, url):
        """Binance duyuru listesi (herhangi bir katalog); tek deneme, erişilemezse VeriYok."""
        return self._al("duyuru:" + url, lambda: json_getir(url, deneme=1))

    def korku(self):
        """[(deger, zaman_s), ...] yeniden eskiye."""
        def uret():
            d = json_getir("https://api.alternative.me/fng/?limit=2")
            return [(int(x["value"]), int(x["timestamp"])) for x in d["data"]]
        return self._al("korku", uret)

    def hl_baglam(self):
        """Hyperliquid'deki tüm vadeli kontratların anlık bağlamı {coin: {...}} (tek istek)."""
        def uret():
            meta, ctx = json_gonder(HL, {"type": "metaAndAssetCtxs"})
            return {u["name"]: c for u, c in zip(meta["universe"], ctx)}
        return self._al("hl", uret)

    def fonlamalar(self):
        """{sembol: son 24 saatin ortalama fonlaması (8 saatlik eşdeğer %)} — evrendeki fonlama verisi olan coinler."""
        def uret():
            out = {}
            for s in self.semboller:
                try:
                    fon = self.veri(s).fonlama()
                except VeriYok:
                    continue
                son = [r for t, r in fon if t > fon[-1][0] - 24 * 3_600_000]
                if son:
                    out[s] = sum(son) / len(son)
            return out
        return self._al("fonlamalar", uret)

    def kuresel(self):
        return self._al("kuresel", lambda: json_getir("https://api.coingecko.com/api/v3/global")["data"])

    def goreli(self):
        """{sembol: (7 günlük getiri %, 24 saatlik getiri %)} — evrendeki tüm coinler için (saatlik mumlardan)."""
        def uret():
            out = {}
            for s in self.semboller:
                try:
                    c = self.veri(s).mumlar("1h")
                except VeriYok:
                    continue
                if len(c) >= 169:
                    out[s] = (yuzde(c[-1].c, c[-169].c), yuzde(c[-1].c, c[-25].c))
            return out
        return self._al("goreli", uret)


# ---------------------------------------------------------------- göstergeler

def kapanislar(m):
    return [x.c for x in m]


def sma(d, n):
    if len(d) < n:
        raise VeriYok("SMA için veri yetersiz")
    return sum(d[-n:]) / n


def sma_seri(d, n):
    out, s = [], 0.0
    for i, x in enumerate(d):
        s += x
        if i >= n:
            s -= d[i - n]
        out.append(s / n if i >= n - 1 else None)
    return out


def ema_seri(d, n):
    if not d or n <= 0:
        raise VeriYok("EMA girdisi geçersiz")
    a = 2 / (n + 1)
    out, v = [], d[0]
    for x in d:
        v = a * x + (1 - a) * v
        out.append(v)
    return out


def rsi_seri(d, n=14):
    if len(d) < n + 1:
        raise VeriYok("RSI için veri yetersiz")
    out = [None] * (n + 1)
    kaz = sum(max(d[i] - d[i - 1], 0) for i in range(1, n + 1)) / n
    kay = sum(max(d[i - 1] - d[i], 0) for i in range(1, n + 1)) / n
    out[n] = 100 - 100 / (1 + kaz / kay) if kay else (100.0 if kaz else 50.0)
    for i in range(n + 1, len(d)):
        fark = d[i] - d[i - 1]
        kaz = (kaz * (n - 1) + max(fark, 0)) / n
        kay = (kay * (n - 1) + max(-fark, 0)) / n
        out.append(100 - 100 / (1 + kaz / kay) if kay else (100.0 if kaz else 50.0))
    return out[:len(d)]


def macd(d, h=12, y=26, s=9):
    e1, e2 = ema_seri(d, h), ema_seri(d, y)
    cizgi = [a - b for a, b in zip(e1, e2)]
    sinyal = ema_seri(cizgi, s)
    return cizgi, sinyal


def stdev(d):
    o = sum(d) / len(d)
    return math.sqrt(sum((x - o) ** 2 for x in d) / len(d))


def bollinger(d, n=20, k=2.0):
    if len(d) < n or n <= 0:
        raise VeriYok("Bollinger geçmişi kısa")
    p = d[-n:]
    o = sum(p) / n
    s = stdev(p)
    return o - k * s, o, o + k * s


def gercek_aralik(m):
    out = [m[0].h - m[0].l]
    for a, b in zip(m, m[1:]):
        out.append(max(b.h - b.l, abs(b.h - a.c), abs(b.l - a.c)))
    return out


def atr_seri(m, n=14):
    if len(m) < n or n <= 0:
        raise VeriYok("ATR geçmişi kısa")
    tr = gercek_aralik(m)
    out, v = [], sum(tr[:n]) / n
    for i, x in enumerate(tr):
        if i >= n:
            v = (v * (n - 1) + x) / n
        out.append(v if i >= n - 1 else None)
    return out


def kesisim(a_once, a_simdi, b_once, b_simdi):
    """a, b'yi yukarı keserse 'yukari', aşağı keserse 'asagi', yoksa None."""
    if a_once <= b_once and a_simdi > b_simdi:
        return "yukari"
    if a_once >= b_once and a_simdi < b_simdi:
        return "asagi"
    return None


def yuzde(a, b):
    return (a - b) / b * 100 if b else 0.0


def para(x):
    """Fiyatı okunur biçimde yazar."""
    if x >= 1000:
        return f"{x:,.0f}".replace(",", ".")
    if x >= 1:
        return f"{x:.2f}"
    return f"{x:.6g}"


# ---------------------------------------------------------------- coin evreni

STABIL = {"USDC", "FDUSD", "TUSD", "DAI", "USDP", "BUSD", "EUR", "EURI", "AEUR", "USD1", "PYUSD", "USDE",
          "XUSD", "BFUSD", "RLUSD", "USDS", "U", "GBP", "TRY", "BRL", "PAXG", "WBTC", "WBETH",
          "BNSOL"}


EN_FAZLA_ARALIK = 0.25  # son 24 saatte en yüksek − en düşük fiyat, fiyatın %25'inden büyükse aşırı oynak: taranmaz

# Hisse, borsa fonu ve emtia tokenları (ör. NVDAB = NVIDIA hissesi, SOXLB = 3 kat kaldıraçlı yarı iletken fonu,
# XAUT = altın): fiyatları borsa saatlerine ve hisse piyasasına bağlı; botların kriptodan öğrendiği davranış onlara
# uymaz. Yalnızca coinler taranır. Listede olmayan yeni hisse tokenları hafta sonu davranışından ayrıca yakalanır.
HISSE_TOKENLARI = {"ANTB", "CRCLB", "GOOGLB", "KORUB", "MSTRB", "MUB", "NVDAB", "QQQB", "SNDKB", "SOXLB", "SOXSB",
                   "SPCXB", "TSLAB", "XAUT", "PAXG"}
HISSE_ORTANCA, HISSE_ORTALAMA = 0.45, 0.55  # hafta sonu / hafta içi saatlik hareket oranı (ikisi de altındaysa hisse)


def hisse_benzeri(mumlar_1h, sembol=None):
    """Borsa hafta sonu kapalıdır: hisse / fon / altın tokenlarının hafta sonu saatlik hareketi hafta içinin yarısından
    azdır (geri test verisinde hisse tokenlarında ortanca oran 0,27-0,44; coinlerde son 3 haftada 0,75-1,38, 2 yıllık
    ortalamada en düşük BTC 0,57). En az 2 hafta sonu içeren saatlik mumlarla karar verir. Henüz o kadar geçmişi olmayan
    yeni listelemelerde adı 'B' ile bitenler (Binance hisse tokenları: NVDAB, TSLAB, GOOGLB...) hisse sayılır."""
    hs, hi = [], []
    for a, b in zip(mumlar_1h, mumlar_1h[1:]):
        if b.t - a.t != 3_600_000 or not a.c:
            continue
        (hs if time.gmtime(b.t / 1000).tm_wday >= 5 else hi).append(abs(b.c / a.c - 1))
    if len(hs) < 72 or len(hi) < 120:
        taban = (sembol or "")[:-4] if (sembol or "").endswith("USDT") else (sembol or "")
        return len(taban) >= 3 and taban.endswith("B")
    ortanca = statistics.median(hs) / max(statistics.median(hi), 1e-12)
    ortalama = (sum(hs) / len(hs)) / max(sum(hi) / len(hi), 1e-12)
    return ortanca < HISSE_ORTANCA and ortalama < HISSE_ORTALAMA


def evren(genel, en_az_hacim=1_000_000, en_fazla=400, zorunlu=("BTCUSDT",), en_fazla_aralik=EN_FAZLA_ARALIK):
    """Analiz edilecek USDT coinleri: stabil/kaldıraçlı/sarılmış olmayan, yeterli hacimli, aşırı oynak olmayan
    (24 saatlik fiyat aralığı fiyatın en fazla %25'i), hacme göre sıralı. Zorunlu coinler (BTC, izlenenler) her zaman."""
    simdi = time.time() * 1000
    adaylar = []
    for t in genel.tum_tickerlar():
        if not isinstance(t, dict):
            continue
        s = t.get("symbol")
        if not isinstance(s, str) or not s.isalnum() or not s.endswith("USDT"):
            continue
        taban = s[:-4]
        if taban in STABIL or taban in HISSE_TOKENLARI or taban.endswith(("UP", "DOWN", "BULL", "BEAR", "USD")):
            continue
        try:
            fiyat = float(t["lastPrice"])
            hacim = float(t.get("quoteVolume", 0))
            yuksek = float(t.get("highPrice") or 0)
            dusuk = float(t.get("lowPrice") or 0)
            yas = simdi - int(t.get("closeTime", 0))
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if (not all(math.isfinite(y) for y in (fiyat, hacim, yuksek, dusuk)) or fiyat <= 0
                or hacim < 0 or yas < -900_000 or yas > 2 * 86_400_000):
            continue
        if en_fazla_aralik and yuksek and (yuksek - dusuk) / fiyat > en_fazla_aralik:
            continue  # aşırı oynak
        if hacim >= en_az_hacim:
            adaylar.append((hacim, s, t))
    adaylar.sort(reverse=True)
    secilen = [s for _, s, _ in adaylar[:en_fazla]]
    for z in reversed(zorunlu):
        if z in secilen:
            secilen.remove(z)
        secilen.insert(0, z)
    # Tek tek ticker isteği yapmamak için toplu veriyi önbelleğe koy
    toplu = {s: t for _, s, t in adaylar}
    for s in secilen:
        if s in toplu:
            genel.veri(s)._onbellek["ticker"] = toplu[s]
    return secilen


def on_yukle(genel, semboller, is_parcacigi=8):
    """Tüm coinlerin verisini paralel çeker (botlar sonra önbellekten okur)."""
    from concurrent.futures import ThreadPoolExecutor
    veriler = [genel.veri(s) for s in semboller]  # nesneler ana iş parçacığında oluşsun

    def yukle(v):
        for f in (lambda: v.mumlar("1h"), lambda: v.mumlar("1d"), lambda: v.mumlar("15m"),
                  v.ticker, v.defter, v.islemler):
            try:
                f()
            except VeriYok:
                pass
    with ThreadPoolExecutor(is_parcacigi) as ex:
        list(ex.map(yukle, veriler))
