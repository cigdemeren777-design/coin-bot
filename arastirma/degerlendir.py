"""Ön kayda göre değerlendirme. Kullanım: python degerlendir.py gunluk_uzun.json.xz"""
import math
import sys

import numpy as np

import adaylar as A
from motor import MALIYET, Veri, calistir, ozet, sma, yaz

V = Veri(sys.argv[1])
print(len(V.semboller), "coin;", V.gun_tarih(0), "→", V.gun_tarih(V.n - 1), flush=True)
BAS = V.gun_index("2018-03-05")
BIT = V.n - 1
YARI = (BAS + BIT) // 2
print("Dönem", V.gun_tarih(BAS), "→", V.gun_tarih(BIT), "yarı", V.gun_tarih(YARI), flush=True)


def tek_calistir(c, w, bas, bit, gecikme=0, maliyet=MALIYET):
    """Tek varlık hızlı sürüm: hedef değişince pozisyon hedefe getirilir, arada sürüklenir."""
    w = np.nan_to_num(w)
    if gecikme:
        w = np.concatenate([np.zeros(gecikme), w[:-gecikme]])
    h, onceki, out = 0.0, 0.0, []
    for i in range(bas, bit):
        if np.isnan(c[i]) or np.isnan(c[i + 1]):
            out.append(-h * maliyet if h else 0.0)
            h, onceki = 0.0, 0.0
            continue
        ciro = 0.0
        if abs(w[i] - onceki) > 1e-9:
            ciro = abs(w[i] - h)
            h = w[i]
        onceki = w[i]
        r = c[i + 1] / c[i] - 1
        out.append(h * r - ciro * maliyet)
        h = h * (1 + r) / (1 + h * r) if h else 0.0
    return np.array(out)


def degerlendirme(g_tum, g1, g2, g_gec):
    return {"tum": ozet(g_tum), "y1": ozet(g1), "y2": ozet(g2), "gec": ozet(g_gec)}


def tek_sonuc(c, f):
    w = f(c)
    return degerlendirme(tek_calistir(c, w, BAS, BIT), tek_calistir(c, w, BAS, YARI), tek_calistir(c, w, YARI, BIT),
                         tek_calistir(c, w, BAS, BIT, 1))


def cok_sonuc(W, dengele=None):
    g = lambda b, e, d=0: calistir(V, W, b, e, d, yeniden_dengele=dengele)[0]
    return degerlendirme(g(BAS, BIT), g(BAS, YARI), g(YARI, BIT), g(BAS, BIT, 1))


def satir(ad, r):
    t = r["tum"]
    yaz(ad, t, f"| yarılar {r['y1']['cagr']:+6.1f}/{r['y2']['cagr']:+6.1f}  gecikmeli {r['gec']['cagr']:+6.1f}")


btc = V.C[V.si["BTCUSDT"]]
sonuc = {}
print("\n== Kıyas ==")
tut = np.ones_like(btc)
satir("BTC al-tut", tek_sonuc(btc, lambda c: np.ones_like(c)))
print("\n== Tek varlık (BTC) ==")
for ad, f in A.TEK.items():
    sonuc[ad] = tek_sonuc(btc, f)
    satir(ad, sonuc[ad])
print("\n-- temelin komşuları (bilgi; aday değil) --")
for n in (30, 40, 60, 80, 100):
    satir(f"sma{n}", tek_sonuc(btc, lambda c, n=n: A.s0(c, n)))

print("\n== Çok varlık ==", flush=True)
hv = A.hacim_sirasi(V)
cok = {}
cok["M1_btc_eth"] = cok_sonuc(A.m1(V))
satir("M1_btc_eth", cok["M1_btc_eth"])
cok["M2_sepet10"] = cok_sonuc(A.m_sepet(V, hv, 10, A.s0))
satir("M2_sepet10", cok["M2_sepet10"])
cok["M3_sepet10_topluluk"] = cok_sonuc(A.m_sepet(V, hv, 10, A.s1))
satir("M3_sepet10_topluluk", cok["M3_sepet10_topluluk"])
for L, K in ((30, 3), (60, 3), (90, 3), (60, 5)):
    W, d = A.m4(V, hv, L, K)
    cok[f"M4_guc{L}/{K}"] = cok_sonuc(W, d)
    satir(f"M4_guc{L}/{K}", cok[f"M4_guc{L}/{K}"])
for L in (30, 60, 90):
    cok[f"M5_ikili{L}"] = cok_sonuc(A.m5(V, L))
    satir(f"M5_ikili{L}", cok[f"M5_ikili{L}"])

print("\n== Diğer coinlerde doğrulama (tek varlık; Sharpe, temel S0'a karşı) ==", flush=True)
kazanma = {ad: [0, 0] for ad in A.TEK if ad != "S0_sma50"}
fark = {ad: [] for ad in kazanma}
coin_sayisi = 0
for s in V.semboller:
    if s == "BTCUSDT":
        continue
    c = V.C[V.si[s]]
    ok = np.where(~np.isnan(c))[0]
    if len(ok) < 200 + 3 * 365:
        continue
    b, e = ok[0] + 200, ok[-1]
    if np.isnan(c[b:e + 1]).mean() > 0.02:
        continue
    coin_sayisi += 1
    t = ozet(tek_calistir(c, A.TEK["S0_sma50"](c), b, e))["sharpe"]
    for ad in kazanma:
        x = ozet(tek_calistir(c, A.TEK[ad](c), b, e))["sharpe"]
        kazanma[ad][0] += x > t
        kazanma[ad][1] += 1
        fark[ad].append(x - t)
print(coin_sayisi, "coin")
for ad, (k, n) in kazanma.items():
    print(f"{ad:24s} temeli geçtiği coin {k}/{n}  ortanca Sharpe farkı {np.median(fark[ad]):+.3f}")

print("\n== Karar (ön kayıt) ==")
t0 = sonuc["S0_sma50"]


def gecer(r, capraz=None):
    neden = []
    if not r["tum"]["cagr"] > t0["tum"]["cagr"]:
        neden.append("tüm dönem")
    if not (r["y1"]["cagr"] > t0["y1"]["cagr"] and r["y2"]["cagr"] > t0["y2"]["cagr"]):
        neden.append("yarılar")
    if r["tum"]["dd"] < t0["tum"]["dd"] - 5:
        neden.append("düşüş")
    if not r["gec"]["cagr"] > t0["gec"]["cagr"]:
        neden.append("gecikme")
    if capraz is not None and not capraz[0] * 2 > capraz[1]:
        neden.append("diğer coinler")
    return neden


for fk, l in A.FIKIR.items():
    nedenler = {ad: gecer(sonuc[ad], kazanma[ad]) for ad in l}
    print(fk, "GEÇTİ" if not any(nedenler.values()) else "kaldı", {a: n for a, n in nedenler.items() if n})
fikir_cok = {"M1": ["M1_btc_eth"], "M2": ["M2_sepet10"], "M3": ["M3_sepet10_topluluk"],
             "M4": [k for k in cok if k.startswith("M4")], "M5": [k for k in cok if k.startswith("M5")]}
for fk, l in fikir_cok.items():
    nedenler = {ad: gecer(cok[ad]) for ad in l}
    print(fk, "GEÇTİ" if not any(nedenler.values()) else "kaldı", {a: n for a, n in nedenler.items() if n})
