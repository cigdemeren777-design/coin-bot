"""Ön kayıttaki adaylar: her fonksiyon (S, n) hedef ağırlık matrisi döndürür (i. günün kapanışında karar)."""
import numpy as np

from motor import geri_al, kayan_max, kayan_min, sma


def _bos(V):
    return np.zeros_like(V.C)


# ---------------------------------------------------------------- tek varlık sinyalleri (bir fiyat dizisi → 0..1)
def s0(c, n=50):
    m = sma(c, n)
    return np.where(np.isnan(m), np.nan, (c > m).astype(float))


def s1(c, ns=(20, 50, 100, 200)):
    parca = [s0(c, n) for n in ns]
    return np.mean(parca, axis=0)  # herhangi biri nan ise nan (en uzun ortalama oluşana kadar sinyal yok)


def s2(c, ns=(20, 40, 80, 160)):
    parca = []
    for n in ns:
        g = geri_al(c, n)
        parca.append(np.where(np.isnan(g), np.nan, (c > g).astype(float)))
    return np.mean(parca, axis=0)


def _durum(giris, cikis, gecerli):
    out = np.full(len(giris), np.nan)
    ici = 0.0
    for i in range(len(giris)):
        if not gecerli[i]:
            continue
        if ici == 0.0 and giris[i]:
            ici = 1.0
        elif ici == 1.0 and cikis[i]:
            ici = 0.0
        out[i] = ici
    return out


def s3(c, N=55, M=20):
    ust = geri_al(kayan_max(c, N), 1)  # önceki N günün en yüksek kapanışı
    alt = geri_al(kayan_min(c, M), 1)
    gecerli = ~np.isnan(ust) & ~np.isnan(alt) & ~np.isnan(c)
    return _durum(c > ust, c < alt, gecerli)


def s4(c, b=0.02, n=50):
    m = sma(c, n)
    gecerli = ~np.isnan(m) & ~np.isnan(c)
    return _durum(c > m * (1 + b), c < m * (1 - b), gecerli)


def s5(c, h=20, y=100):
    a, b = sma(c, h), sma(c, y)
    return np.where(np.isnan(a) | np.isnan(b), np.nan, (a > b).astype(float))


TEK = {
    "S0_sma50": lambda c: s0(c, 50),
    "S1_topluluk": lambda c: s1(c),
    "S2_momentum": lambda c: s2(c),
    "S3_kirilim20/10": lambda c: s3(c, 20, 10),
    "S3_kirilim55/20": lambda c: s3(c, 55, 20),
    "S3_kirilim100/50": lambda c: s3(c, 100, 50),
    "S4_bant1": lambda c: s4(c, 0.01),
    "S4_bant2": lambda c: s4(c, 0.02),
    "S4_bant3": lambda c: s4(c, 0.03),
    "S5_kesisim10/50": lambda c: s5(c, 10, 50),
    "S5_kesisim20/100": lambda c: s5(c, 20, 100),
    "S5_kesisim50/200": lambda c: s5(c, 50, 200),
}
FIKIR = {"S1": ["S1_topluluk"], "S2": ["S2_momentum"], "S3": ["S3_kirilim20/10", "S3_kirilim55/20", "S3_kirilim100/50"],
         "S4": ["S4_bant1", "S4_bant2", "S4_bant3"], "S5": ["S5_kesisim10/50", "S5_kesisim20/100", "S5_kesisim50/200"]}


def tek_varlik(V, sembol, f):
    W = _bos(V)
    k = V.si[sembol]
    W[k] = np.nan_to_num(f(V.C[k]))
    return W


# ---------------------------------------------------------------- çok varlık
def hacim_sirasi(V, n=30):
    """(S, n) o günkü 30 günlük ortalama hacim (eksikse nan)."""
    return np.vstack([sma(V.V[k], n) for k in range(V.C.shape[0])])


def en_hacimli(V, hv, i, adet, dislanan=()):
    col = hv[:, i].copy()
    col[np.isnan(V.C[:, i])] = np.nan
    for s in dislanan:
        if s in V.si:
            col[V.si[s]] = np.nan
    gecerli = np.where(~np.isnan(col))[0]
    return gecerli[np.argsort(-col[gecerli])][:adet]


def m1(V):
    W = _bos(V)
    for s in ("BTCUSDT", "ETHUSDT"):
        k = V.si[s]
        W[k] = 0.5 * np.nan_to_num(s0(V.C[k]))
    return W


def m_sepet(V, hv, adet=10, sinyal=s0):
    W = _bos(V)
    sig = np.vstack([np.nan_to_num(sinyal(V.C[k])) for k in range(V.C.shape[0])])
    for i in range(V.n):
        sec = en_hacimli(V, hv, i, adet)
        W[sec, i] = sig[sec, i] / adet
    return W


def m4(V, hv, L=60, K=3, havuz=20, aralik=7):
    W = _bos(V)
    btc = np.nan_to_num(s0(V.C[V.si["BTCUSDT"]]))
    dengele = np.zeros(V.n, dtype=bool)
    secim = np.array([], dtype=int)
    for i in range(V.n):
        if i % aralik == 0:
            sec = en_hacimli(V, hv, i, havuz)
            if i >= L:
                g = V.C[sec, i] / V.C[sec, i - L] - 1
                ok = ~np.isnan(g)
                sec, g = sec[ok], g[ok]
                secim = sec[np.argsort(-g)][:K]
            dengele[i] = True
        if btc[i] and len(secim):
            canli = secim[~np.isnan(V.C[secim, i])]
            if len(canli):
                W[canli, i] = 1.0 / K
    return W, dengele


def m5(V, L=60):
    W = _bos(V)
    b, e = V.si["BTCUSDT"], V.si["ETHUSDT"]
    tb, te = np.nan_to_num(s0(V.C[b])), np.nan_to_num(s0(V.C[e]))
    gb, ge = V.C[b] / geri_al(V.C[b], L) - 1, V.C[e] / geri_al(V.C[e], L) - 1
    for i in range(V.n):
        if np.isnan(gb[i]) or np.isnan(ge[i]):
            continue
        sira = [(gb[i], b, tb[i]), (ge[i], e, te[i])]
        sira.sort(key=lambda x: -x[0])
        for _, k, t in sira:
            if t:
                W[k, i] = 1.0
                break
    return W
