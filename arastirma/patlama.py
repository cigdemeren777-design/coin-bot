"""Ön kayıt: arastirma/patlama_onkayit.md — büyük yükseliş + hacim patlaması önceden bilinebilir mi?
Kullanım: python patlama.py gunluk_uzun.json.xz"""
import datetime
import sys

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv

from motor import Veri

V = Veri(sys.argv[1])
S, N = V.C.shape
C, H, L, Q = V.C, V.H, V.L, V.V
print(S, "coin", V.gun_tarih(0), "→", V.gun_tarih(N - 1), flush=True)
K = 3            # gün
HEDEF, STOP, MAL = 0.20, 0.10, 0.0015


def kayan(x, n, f):
    out = np.full(x.shape, np.nan)
    if x.shape[-1] >= n:
        with np.errstate(all="ignore"):
            out[..., n - 1:] = f(swv(x, n, axis=-1), axis=-1)
    return out


def ileri(x, n, f):
    """t+1 … t+n penceresi üzerinde f (veri yoksa nan)."""
    out = np.full(x.shape, np.nan)
    with np.errstate(all="ignore"):
        w = swv(x[..., 1:], n, axis=-1)
        out[..., :w.shape[-2]] = f(w, axis=-1)
    return out


med30 = np.full((S, N), np.nan)
for k in range(S):
    med30[k] = kayan(Q[k], 30, np.nanmedian)
with np.errstate(all="ignore"):
    v1 = Q / med30
    v5 = kayan(Q, 5, np.nanmean) / med30
    r1 = C / np.roll(C, 1, 1) - 1
    r7 = C / np.roll(C, 7, 1) - 1
    r30 = C / np.roll(C, 30, 1) - 1
    rng7 = (kayan(H, 7, np.nanmax) - kayan(L, 7, np.nanmin)) / C
    tepe90 = C / kayan(H, 90, np.nanmax) - 1
    dip30 = C / kayan(L, 30, np.nanmin) - 1
for a in (r1, r7, r30):
    a[:, :30] = np.nan
# sıkışma yüzdeliği: bugünkü rng7, son 180 günün rng7 değerleri içinde kaçıncı (≤ oranı)
sik = np.full((S, N), np.nan)
for k in range(S):
    x = rng7[k]
    if np.isnan(x).all():
        continue
    w = swv(np.concatenate([np.full(179, np.nan), x]), 180)
    with np.errstate(all="ignore"):
        n_ok = (~np.isnan(w)).sum(1)
        sik[k] = np.where((n_ok >= 120) & ~np.isnan(x), (w <= x[:, None]).sum(1) / np.maximum(n_ok, 1), np.nan)
# yaş
ilk = np.argmax(~np.isnan(C), axis=1)
yas = np.arange(N)[None, :] - ilk[:, None]
# geçmiş patlama günleri (son 30 gün)
with np.errstate(all="ignore"):
    pg = (H >= 1.2 * np.roll(C, 1, 1)) & (Q >= 5 * np.roll(med30, 1, 1))
pg[:, :1] = False
pg30 = kayan(pg.astype(float), 30, np.nansum)
# olay: t+1..t+3
with np.errstate(all="ignore"):
    f_hi = ileri(H, K, np.max)       # nan varsa nan (veri bitmiş)
    f_q = ileri(Q, K, np.max)
    olay = (f_hi >= 1.2 * C) & (f_q >= 5 * med30)
gecerli = ~np.isnan(f_hi) & ~np.isnan(C) & ~np.isnan(med30) & (yas >= 60) & (med30 > 0)
# BTC
b = V.si["BTCUSDT"]
btc7 = np.broadcast_to(r7[b], (S, N))
# o günün coinleri arasında ortanca hacim sırası (küçük = 0)
hsira = np.full((S, N), np.nan)
for i in range(N):
    m = ~np.isnan(med30[:, i]) & (yas[:, i] >= 60)
    if m.sum() >= 10:
        r = med30[m, i].argsort().argsort()
        hsira[m, i] = r / (m.sum() - 1)


def islem_sonucu(k, t, gec=0):
    """t (+gec) kapanışında al: +%20 hedef / −%10 stop / 3 gün; veri biterse son fiyattan sat. (net, çıkış günü)"""
    e = t + gec
    if e >= N or np.isnan(C[k, e]):
        return None, None
    giris = C[k, e]
    son = e
    for d in range(1, K + 1):
        j = e + d
        if j >= N or np.isnan(C[k, j]):
            break
        son = j
        if L[k, j] <= giris * (1 - STOP):
            return -STOP - 2 * MAL, j
        if H[k, j] >= giris * (1 + HEDEF):
            return HEDEF - 2 * MAL, j
    return C[k, son] / giris - 1 - 2 * MAL, son


yil = np.array([int(V.gun_tarih(i)[:4]) for i in range(N)])
YILLAR = list(range(2019, 2027))
FEAT = [r1, r7, r30, v1, v5, sik, tepe90, dip30, np.log1p(np.maximum(yas, 0)), np.log(np.maximum(med30, 1)), btc7, pg30]


def X_(ix):
    k, t = ix
    X = np.column_stack([f[k, t] for f in FEAT])
    X[:, 3] = np.log(np.clip(np.nan_to_num(X[:, 3], nan=1), 0.05, 100))
    X[:, 4] = np.log(np.clip(np.nan_to_num(X[:, 4], nan=1), 0.05, 100))
    for j in (0, 1, 2, 6, 7):
        X[:, j] = np.clip(X[:, j], -0.95, 5)
    return np.nan_to_num(X, nan=0.0)


def lojistik(X, y, l2=1.0):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = np.column_stack([np.ones(len(X)), (X - mu) / sd])
    w = np.zeros(Z.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-Z @ w))
        g = Z.T @ (p - y) + l2 * np.r_[0, w[1:]]
        Hs = (Z * (p * (1 - p))[:, None]).T @ Z + l2 * np.eye(len(w))
        dw = np.linalg.solve(Hs, g)
        w -= dw
        if np.abs(dw).max() < 1e-7:
            break
    return (lambda X2: 1 / (1 + np.exp(-(np.column_stack([np.ones(len(X2)), (X2 - mu) / sd]) @ w)))), w


with np.errstate(all="ignore"):
    KURAL = {
        "A1 sessiz birikim": (v1 >= 2) & (np.abs(r1) <= 0.03),
        "A2 sıkışma": sik <= 0.10,
        "A3 kırılım öncesi": (tepe90 >= -0.05) & (v5 >= 1.5),
        "A4 yankı": pg30 >= 1,
        "A5 küçük + artan hacim": (hsira <= 0.5) & (v5 >= 1.5),
    }
rng = np.random.default_rng(7)
sonuc = {}
for Y in YILLAR:
    test = gecerli & (yil[None, :] == Y)
    egt = gecerli & (np.arange(N)[None, :] + K < np.argmax(yil >= Y))
    taban = olay[test].mean()
    sec = {ad: test & m for ad, m in KURAL.items()}
    ei = np.where(egt)
    if len(ei[0]) > 300_000:
        j = rng.choice(len(ei[0]), 300_000, replace=False)
        ei = (ei[0][j], ei[1][j])
    tahmin, w = lojistik(X_(ei), olay[ei].astype(float))
    pe = tahmin(X_(ei))
    ti = np.where(test)
    pt = tahmin(X_(ti))
    for ad, q in (("A6 model üst %1", 0.99), ("A7 model üst %5", 0.95)):
        m = np.zeros((S, N), bool)
        m[ti[0][pt >= np.quantile(pe, q)], ti[1][pt >= np.quantile(pe, q)]] = True
        sec[ad] = m
    sec["taban: rastgele %2"] = test & (rng.random((S, N)) < 0.02)
    print(f"{Y}: taban olay oranı %{taban*100:.2f} ({test.sum()} nokta); model ağırlıkları "
          + " ".join(f"{x:+.2f}" for x in w[1:]), flush=True)
    for ad, m in sec.items():
        n_sin = m.sum()
        prec = olay[m].mean() if n_sin else np.nan
        # işlemler (coinde tek işlem)
        net, gun, netg = [], [], []
        for k in np.unique(np.where(m)[0]):
            serbest = -1
            for t in np.where(m[k])[0]:
                if t <= serbest:
                    continue
                r, cik = islem_sonucu(k, t)
                if r is None:
                    continue
                rg, _ = islem_sonucu(k, t, 1)
                net.append(r); gun.append(t); netg.append(np.nan if rg is None else rg)
                serbest = cik
        sonuc.setdefault(ad, []).append({"yil": Y, "sinyal": int(n_sin), "isabet": prec, "taban": taban,
                                         "net": np.array(net), "gun": np.array(gun), "netg": np.array(netg)})

print("\nAday | sinyal | isabet% | artış (lift) | yıllık lift | işlem | net/işlem% | kârlı yıl | gün ort% | gün | 1 gün geç% | en iyi 10 gün hariç | GEÇTİ?")
for ad, L_ in sonuc.items():
    n_s = sum(x["sinyal"] for x in L_)
    tp = sum(x["isabet"] * x["sinyal"] for x in L_ if x["sinyal"])
    tb = sum(x["taban"] * x["sinyal"] for x in L_ if x["sinyal"])
    lift = tp / tb if tb else np.nan
    ylift = [x["isabet"] / x["taban"] if x["sinyal"] and x["taban"] else np.nan for x in L_]
    net = np.concatenate([x["net"] for x in L_]); gun = np.concatenate([x["gun"] for x in L_])
    netg = np.concatenate([x["netg"] for x in L_])
    ynet = [x["net"].mean() if len(x["net"]) else np.nan for x in L_]
    gl = np.unique(gun)
    gort = np.array([net[gun == g].mean() for g in gl])
    gtop = np.array([net[gun == g].sum() for g in gl])
    en10 = net.sum() - np.sort(gtop)[-10:].sum() if len(gtop) else np.nan
    sart = [lift >= 2.0 and sum(1 for v in ylift if v >= 1.5) >= 6, net.mean() * 100 >= 1.0 and sum(1 for v in ynet if v > 0) >= 6,
            gort.mean() > 0 and len(gl) >= 100, np.nanmean(netg) > 0, en10 > 0]
    print(f"{ad:24s} | {n_s:6d} | {tp/n_s*100 if n_s else 0:5.2f} | {lift:4.2f} | " + " ".join(f"{v:.1f}" for v in ylift)
          + f" | {len(net):5d} | {net.mean()*100:+.2f} | {sum(1 for v in ynet if v > 0)}/8 | {gort.mean()*100:+.2f} | {len(gl)} | "
          f"{np.nanmean(netg)*100:+.2f} | {en10*100:+.0f} | "
          + ("EVET" if all(sart) and not ad.startswith("taban") else "hayır " + "".join("✓" if s else "✗" for s in sart)), flush=True)
