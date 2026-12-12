"""Ön kayıt: arastirma/portfoy2_onkayit.md. Kullanım: python portfoy2.py gunluk_uzun.json.xz"""
import sys
import numpy as np
import adaylar as A
from motor import Veri, calistir, ozet, sma

V = Veri(sys.argv[1])
BAS, BIT = V.gun_index("2018-03-05"), V.n - 1
YARI = (BAS + BIT) // 2
SEM = ("BTCUSDT", "ETHUSDT")


def oyn(c, n=30):
    r = np.full_like(c, np.nan); r[1:] = np.log(c[1:] / c[:-1])
    out = np.full_like(c, np.nan)
    for i in range(n, len(c)):
        w = r[i - n + 1:i + 1]
        if not np.isnan(w).any():
            out[i] = w.std(ddof=1) * np.sqrt(365)
    return out


def adim(x):
    return np.floor(np.nan_to_num(x) / 0.05 + 1e-9) * 0.05


def m1():
    return A.m1(V)


def e1():
    W = np.zeros_like(V.C)
    for s in SEM:
        k = V.si[s]
        W[k] = 0.5 * np.nan_to_num(A.s1(V.C[k], (30, 50, 100)))
    return W


def v1():
    W = np.zeros_like(V.C)
    for s in SEM:
        k = V.si[s]
        W[k] = adim(0.5 * np.nan_to_num(A.s0(V.C[k])) * np.minimum(1, 0.60 / oyn(V.C[k])))
    return W


def v2():
    W = np.zeros_like(V.C)
    ic = {s: np.nan_to_num(A.s0(V.C[V.si[s]])) for s in SEM}
    o = {s: oyn(V.C[V.si[s]]) for s in SEM}
    toplam = 0.5 * sum(ic.values())
    ters = {s: np.where(ic[s] > 0, 1 / o[s], 0.0) for s in SEM}
    payda = sum(np.nan_to_num(t) for t in ters.values())
    for s in SEM:
        with np.errstate(all="ignore"):
            W[V.si[s]] = adim(np.where(payda > 0, toplam * np.nan_to_num(ters[s]) / payda, 0.0))
    return W


ADAY = {"M1 (kıyas)": m1(), "E1 ortalama birleşimi": e1(), "V1 oynaklık sınırı": v1(), "V2 oynaklığa göre paylaştırma": v2()}


def olc(W, gec=0, mal=0.0015):
    g, islem, mz = calistir(V, W, BAS, BIT, gecikme=gec, maliyet=mal)
    return ozet(g), ozet(g[:YARI - BAS]), ozet(g[YARI - BAS:]), islem, mz


def gecer(o, k):
    (t, a, b), (kt, ka, kb) = o, k
    yuksek = a["cagr"] > ka["cagr"] and b["cagr"] > kb["cagr"]
    risk = (a["sharpe"] >= ka["sharpe"] + 0.05 and b["sharpe"] >= kb["sharpe"] + 0.05 and t["dd"] >= kt["dd"] + 3
            and t["cagr"] >= kt["cagr"] - 2)
    return yuksek or risk


sonuc = {}
for (gec, mal), etiket in (((0, 0.0015), "temel"), ((1, 0.0015), "1 gün geç"), ((0, 0.0025), "maliyet %0,25")):
    print(f"\n== {etiket}")
    for ad, W in ADAY.items():
        t, a, b, islem, mz = olc(W, gec, mal)
        sonuc[(ad, etiket)] = (t, a, b)
        print(f"{ad:30s} yıllık %{t['cagr']:5.1f}  düşüş %{t['dd']:6.1f}  Sharpe {t['sharpe']:.2f}  Calmar {t['calmar']:.2f}  "
              f"yarılar %{a['cagr']:.1f} / %{b['cagr']:.1f} (Sharpe {a['sharpe']:.2f} / {b['sharpe']:.2f})  "
              f"işlem {islem}  piyasada %{mz*100:.0f}")
print("\nKarar:")
for ad in list(ADAY)[1:]:
    s = [gecer(sonuc[(ad, e)], sonuc[("M1 (kıyas)", e)]) for e in ("temel", "1 gün geç", "maliyet %0,25")]
    print(f"{ad:30s} " + " ".join("✓" if x else "✗" for x in s) + ("  GEÇTİ" if all(s) else "  geçmedi"))
