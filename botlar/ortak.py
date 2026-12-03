"""Tüm botların ortak çatısı: veri çekme, göstergeler, bot kaydı.

Yalnızca izleme yapar. API anahtarı yok, emir yok. Sadece Python standart kütüphanesi.
"""
import json
import math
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

def json_getir(url, deneme=3):
    son_hata = None
    for i in range(deneme):
        try:
            req = urllib.request.Request(url, headers=KULLANICI)
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.load(resp)
        except Exception as e:  # ağ hatası, 429 vb.
            son_hata = e
            time.sleep(1.5 * (i + 1))
    raise VeriYok(f"{url.split('?')[0]}: {son_hata}")


def binance(yol):
    son = None
    for taban in BINANCE_ADRESLERI:
        try:
            return json_getir(taban + yol, deneme=2)
        except VeriYok as e:
            son = e
    raise son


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
            simdi = int(time.time() * 1000)
            mumlar = [Mum(x) for x in ham if int(x[6]) < simdi]
            if len(mumlar) < self.EN_AZ_MUM[aralik]:
                raise VeriYok(f"geçmiş kısa: {len(mumlar)} adet {aralik} mum (en az {self.EN_AZ_MUM[aralik]})")
            return mumlar
        return self._al(("mum", aralik), uret)

    def ticker(self):
        return self._al("ticker", lambda: binance(f"/api/v3/ticker/24hr?symbol={self.sembol}"))

    def fiyat(self):
        return float(self.ticker()["lastPrice"])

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

    def baska(self, sembol):
        return self.genel.veri(sembol)


class Genel:
    """Sembolden bağımsız veriler (korku-açgözlülük, toplam piyasa) ve semboller arası paylaşım."""

    def __init__(self):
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

    def korku(self):
        """[(deger, zaman_s), ...] yeniden eskiye."""
        def uret():
            d = json_getir("https://api.alternative.me/fng/?limit=2")
            return [(int(x["value"]), int(x["timestamp"])) for x in d["data"]]
        return self._al("korku", uret)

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
    a = 2 / (n + 1)
    out, v = [], d[0]
    for x in d:
        v = a * x + (1 - a) * v
        out.append(v)
    return out


def rsi_seri(d, n=14):
    if len(d) <= n + 1:
        raise VeriYok("RSI için veri yetersiz")
    out = [None] * (n + 1)
    kaz = sum(max(d[i] - d[i - 1], 0) for i in range(1, n + 1)) / n
    kay = sum(max(d[i - 1] - d[i], 0) for i in range(1, n + 1)) / n
    out[n] = 100 - 100 / (1 + kaz / kay) if kay else 100.0
    for i in range(n + 1, len(d)):
        fark = d[i] - d[i - 1]
        kaz = (kaz * (n - 1) + max(fark, 0)) / n
        kay = (kay * (n - 1) + max(-fark, 0)) / n
        out.append(100 - 100 / (1 + kaz / kay) if kay else 100.0)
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
          "XUSD", "BFUSD", "RLUSD", "USDS", "GBP", "TRY", "BRL", "PAXG", "WBTC", "WBETH", "BNSOL"}


def evren(genel, en_az_hacim=1_000_000, en_fazla=400, zorunlu=("BTCUSDT",)):
    """Analiz edilecek USDT coinleri: stabil/kaldıraçlı/sarılmış olmayan, yeterli hacimli, hacme göre sıralı."""
    simdi = time.time() * 1000
    adaylar = []
    for t in genel.tum_tickerlar():
        s = t["symbol"]
        if not s.endswith("USDT"):
            continue
        taban = s[:-4]
        if taban in STABIL or taban.endswith(("UP", "DOWN", "BULL", "BEAR", "USD")):
            continue
        if simdi - int(t.get("closeTime", 0)) > 2 * 86_400_000 or float(t.get("lastPrice", 0)) <= 0:
            continue  # işlem görmeyen / delist edilmiş
        hacim = float(t.get("quoteVolume", 0))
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
