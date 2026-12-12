"""Günlük strateji araştırma motoru (numpy). Geleceği görmez: i. günün kararı yalnızca ≤ i verisini kullanır ve
i → i+1 getirisine uygulanır (gecikme d ise i+d → i+d+1)."""
import json
import lzma
import math
import sys

import numpy as np

STABIL = {"USDC", "FDUSD", "TUSD", "DAI", "USDP", "BUSD", "EUR", "EURI", "AEUR", "USD1", "PYUSD", "USDE",
          "XUSD", "BFUSD", "RLUSD", "USDS", "GBP", "TRY", "BRL", "PAXG", "WBTC", "WBETH", "BNSOL", "USDSB", "SUSD",
          "PAX", "UST", "USTC", "AUD", "BIDR", "IDRT", "RUB", "UAH", "NGN", "ZAR", "BKRW", "VAI", "XAUT"}
MALIYET = 0.0015  # taraf başına


class Veri:
    def __init__(self, yol):
        with lzma.open(yol, "rt") as f:
            d = json.load(f)
        ss = {s: v for s, v in d["semboller"].items() if s[:-4] not in STABIL and len(v["m"]) >= 30}
        g0 = min(v["m"][0][0] for v in ss.values())
        g1 = max(v["m"][-1][0] for v in ss.values())
        self.g0, self.n = g0, g1 - g0 + 1
        self.semboller = sorted(ss)
        self.si = {s: i for i, s in enumerate(self.semboller)}
        S = len(self.semboller)
        self.C = np.full((S, self.n), np.nan)
        self.H = np.full((S, self.n), np.nan)
        self.L = np.full((S, self.n), np.nan)
        self.V = np.full((S, self.n), np.nan)
        for s, v in ss.items():
            k = self.si[s]
            m = np.array(v["m"], dtype=float)
            j = (m[:, 0] - g0).astype(int)
            self.C[k, j], self.H[k, j], self.L[k, j], self.V[k, j] = m[:, 4], m[:, 2], m[:, 3], m[:, 5]
        self.aktif = {s: v["aktif"] for s, v in ss.items()}

    def gun_tarih(self, i):
        import datetime
        return datetime.datetime.fromtimestamp((self.g0 + i) * 86400, datetime.timezone.utc).strftime("%Y-%m-%d")

    def gun_index(self, tarih):
        import datetime
        t = datetime.datetime.strptime(tarih, "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc)
        return int(t.timestamp() // 86400) - self.g0


def sma(x, n):
    """Kayan ortalama; pencerede nan varsa nan."""
    out = np.full_like(x, np.nan)
    if len(x) < n:
        return out
    c = np.cumsum(np.where(np.isnan(x), 0, x))
    bad = np.cumsum(np.isnan(x).astype(int))
    s = c[n - 1:] - np.concatenate([[0], c[:-n]])
    b = bad[n - 1:] - np.concatenate([[0], bad[:-n]])
    out[n - 1:] = np.where(b == 0, s / n, np.nan)
    return out


def kayan_max(x, n):
    from numpy.lib.stride_tricks import sliding_window_view
    out = np.full_like(x, np.nan)
    if len(x) >= n:
        out[n - 1:] = np.max(sliding_window_view(x, n), axis=1)
    return out


def kayan_min(x, n):
    from numpy.lib.stride_tricks import sliding_window_view
    out = np.full_like(x, np.nan)
    if len(x) >= n:
        out[n - 1:] = np.min(sliding_window_view(x, n), axis=1)
    return out


def geri_al(x, n):
    """x[i-n] (geçmiş değer)."""
    out = np.full_like(x, np.nan)
    out[n:] = x[:-n]
    return out


def calistir(V, hedef, bas, bit=None, gecikme=0, maliyet=MALIYET, yeniden_dengele=None, maruz_dizi=False):
    """hedef: (S, n) ağırlık matrisi (i. günün kapanışında karar; nan = 0). Pozisyonlar sürüklenir (her gün yeniden
    dengelenmez); yalnızca bir coinin hedefi değişince o coin hedef ağırlığa getirilir (kalan nakitle sınırlı).
    yeniden_dengele: bu günlerde (bool dizi) tüm portföy hedefe getirilir.
    Dönüş: günlük net getiri dizisi (bas+1 … bit), işlem sayısı, ortalama piyasada kalma (maruz_dizi: günlük dizi)."""
    C = V.C
    bit = V.n - 1 if bit is None else bit
    W = np.nan_to_num(hedef)
    if gecikme:
        W = np.concatenate([np.zeros((W.shape[0], gecikme)), W[:, :-gecikme]], axis=1)
    S = C.shape[0]
    h = np.zeros(S)  # her coinin portföydeki payı (değer oranı)
    onceki = np.zeros(S)
    gunluk, islem, maruz = [], 0, []
    for i in range(bas, bit):
        hedef_i = W[:, i]
        # verisi bitmiş (delist) coin: son fiyattan satılmış sayılır
        fiyat_yok = np.isnan(C[:, i]) | np.isnan(C[:, i + 1])
        hedef_i = np.where(np.isnan(C[:, i]), 0.0, hedef_i)
        degisen = np.abs(hedef_i - onceki) > 1e-9
        if yeniden_dengele is not None and yeniden_dengele[i]:
            degisen = np.abs(hedef_i - h) > 1e-9
        ciro = 0.0
        if degisen.any():
            yeni = h.copy()
            yeni[degisen] = 0.0
            nakit = 1.0 - yeni.sum()
            istek = hedef_i[degisen]
            if istek.sum() > nakit + 1e-12:
                istek = istek * (nakit / istek.sum())
            yeni[degisen] = istek
            ciro = np.abs(yeni - h).sum()
            islem += int((np.abs(yeni - h) > 1e-9).sum())
            h = yeni
        onceki = hedef_i
        r = np.where(fiyat_yok, 0.0, C[:, i + 1] / C[:, i] - 1)
        r = np.nan_to_num(r)
        # verisi i+1'de biten coin: i kapanışında satılmış say (pozisyonu nakde çevir)
        if fiyat_yok.any() and (h[fiyat_yok] > 0).any():
            ciro += h[fiyat_yok].sum()
            h[fiyat_yok] = 0.0
            onceki = np.where(fiyat_yok, 0.0, onceki)  # veri dönerse (boşluksa) yeniden girilebilsin
        p = (h * r).sum() - ciro * maliyet
        gunluk.append(p)
        maruz.append(h.sum())
        tutar = h * (1 + r)
        toplam = 1.0 - h.sum() + tutar.sum()
        h = tutar / toplam if toplam > 0 else np.zeros(S)
    if maruz_dizi:
        return np.array(gunluk), islem, np.array(maruz)
    return np.array(gunluk), islem, float(np.mean(maruz)) if maruz else 0.0


def ozet(g, V=None, bas=None):
    if len(g) == 0:
        return {}
    deger = np.cumprod(1 + g)
    tepe = np.maximum.accumulate(deger)
    dd = (deger / tepe - 1).min()
    n = len(g)
    cagr = deger[-1] ** (365 / n) - 1
    ss = g.std(ddof=1)
    o = {"cagr": cagr * 100, "toplam": (deger[-1] - 1) * 100, "dd": dd * 100,
         "sharpe": g.mean() / ss * math.sqrt(365) if ss > 0 else float("nan"), "gun": n}
    o["calmar"] = o["cagr"] / -o["dd"] if o["dd"] < 0 else float("nan")
    if V is not None and bas is not None:
        yillar = {}
        for k, r in enumerate(g):
            y = V.gun_tarih(bas + 1 + k)[:4]
            yillar[y] = yillar.get(y, 1.0) * (1 + r)
        o["yillar"] = {y: round((v - 1) * 100, 1) for y, v in yillar.items()}
    return o


def yaz(ad, o, ek=""):
    print(f"{ad:24s} CAGR {o['cagr']:+7.1f}%  düşüş {o['dd']:6.1f}%  Sharpe {o['sharpe']:5.2f}  Calmar {o['calmar']:5.2f}"
          f"  toplam {o['toplam']:+9.0f}% {ek}", flush=True)
