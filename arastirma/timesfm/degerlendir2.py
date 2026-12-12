"""Ön kayıt: arastirma/timesfm/onkayit2.md.
Kullanım: python degerlendir2.py gunluk_uzun.json.xz oynaklik.json hacim_*.json sinyaller.json sinyal_tahmin.json"""
import glob
import json
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 2)[0])
import adaylar as A  # noqa: E402
from motor import Veri, calistir, ozet  # noqa: E402

V = Veri(sys.argv[1])
BAS, BIT = V.gun_index("2018-03-05"), V.n - 1
YARI = (BAS + BIT) // 2
SONRA = V.gun_index("2025-10-01")
SEM = ("BTCUSDT", "ETHUSDT")


def spearman(a, b):
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


def test1(yol):
    print("=== Test 1: oynaklık tahminiyle pay ayarlama")
    with open(yol) as f:
        T = json.load(f)
    W = A.m1(V)
    for s in SEM:
        k, d = V.si[s], T[s]
        g = np.array(d["gun"])
        t = np.array(d["t"])
        aralik = np.full(V.n, np.nan)
        aralik[g] = (t[:, 2] - t[:, 1]) / V.C[k, g]
        carpan = np.ones(V.n)
        gecmis = []
        for i in g:
            if len(gecmis) >= 100:
                carpan[i] = min(1.0, np.median(gecmis) / aralik[i])
            gecmis.append(aralik[i])
        W[k] = np.floor(W[k] * carpan / 0.05 + 1e-9) * 0.05
        # bilgi: tahmin aralığı ve son 30 günün oynaklığı → gerçekleşen 7 günlük mutlak getiri
        c = V.C[k]
        r = np.full(V.n, np.nan)
        r[1:] = np.log(c[1:] / c[:-1])
        gg = g[(g + 7 < V.n) & (g >= 31)]
        gercek = np.abs(np.log(c[gg + 7] / c[gg]))
        tarihsel = np.array([np.nanstd(r[i - 29:i + 1]) for i in gg])
        print(f"  {s}: gerçekleşen 7 günlük hareketle ilişki (Spearman) model {spearman(aralik[gg], gercek):.3f}, "
              f"son 30 gün oynaklığı {spearman(tarihsel, gercek):.3f}")
    kiyasla({"M1 (kıyas)": A.m1(V), "O1": W})


def kiyasla(ADAY):
    def olc(Wx, gec, mal):
        gun, islem, mz = calistir(V, Wx, BAS, BIT, gecikme=gec, maliyet=mal)
        return ozet(gun), ozet(gun[:YARI - BAS]), ozet(gun[YARI - BAS:]), ozet(gun[SONRA - BAS:]), islem, mz

    def gecer(o, k):
        (t, a, b, _), (kt, ka, kb, _) = o, k
        yuksek = a["cagr"] > ka["cagr"] and b["cagr"] > kb["cagr"]
        risk = (a["sharpe"] >= ka["sharpe"] + 0.05 and b["sharpe"] >= kb["sharpe"] + 0.05 and t["dd"] >= kt["dd"] + 3
                and t["cagr"] >= kt["cagr"] - 2)
        return yuksek or risk

    sonuc = {}
    for (gec, mal), et in (((0, 0.0015), "temel"), ((1, 0.0015), "1 gün geç"), ((0, 0.0025), "maliyet %0,25")):
        print(f"  -- {et}")
        for ad, Wx in ADAY.items():
            t, a, b, so, islem, mz = olc(Wx, gec, mal)
            sonuc[(ad, et)] = (t, a, b, so)
            print(f"  {ad:12s} yıllık %{t['cagr']:6.1f}  düşüş %{t['dd']:6.1f}  Sharpe {t['sharpe']:.2f}  "
                  f"yarılar %{a['cagr']:.1f} / %{b['cagr']:.1f} (Sharpe {a['sharpe']:.2f} / {b['sharpe']:.2f})  "
                  f"2025-10 sonrası %{so['cagr']:.1f}  işlem {islem}  piyasada %{mz * 100:.0f}")
    for ad in list(ADAY)[1:]:
        s = [gecer(sonuc[(ad, e)], sonuc[("M1 (kıyas)", e)]) for e in ("temel", "1 gün geç", "maliyet %0,25")]
        s.append(sonuc[(ad, "temel")][3]["cagr"] >= sonuc[("M1 (kıyas)", "temel")][3]["cagr"])
        print(f"  KARAR {ad}: " + " ".join("✓" if x else "✗" for x in s) + ("  GEÇTİ" if all(s) else "  geçmedi"))


def dusus_once(k, i, esik=0.10, vade=3):
    """i. gün kapanışından sonra vade gün içinde önce −esik mi (True), önce +esik mi (False), hiçbiri (None)."""
    c0 = V.C[k, i]
    for j in range(i + 1, min(i + 1 + vade, V.n)):
        lo, hi = V.L[k, j], V.H[k, j]
        if np.isnan(lo):
            return None
        if lo <= c0 * (1 - esik):
            return True
        if hi >= c0 * (1 + esik):
            return False
    return None


def test2(desen):
    print("\n=== Test 2: hacim anormalliği uyarısı")
    dolar = V.C * V.V
    yari = V.gun_index("2023-01-01")
    say = {}

    def ekle(ad, i, k):
        d = dusus_once(k, i)
        if i + 3 >= V.n:
            return
        for p in (("yari1" if i < yari else "yari2"), "sonra" if i >= SONRA else None):
            if p:
                a = say.setdefault((ad, p), [0, 0])
                a[0] += 1
                a[1] += bool(d)

    for yol in sorted(glob.glob(desen)):
        with open(yol) as f:
            T = json.load(f)
        for (i, k), (orta, q10, q90) in zip(T["is"], T["t"]):
            gercek = dolar[k, i]
            if np.isnan(gercek) or gercek <= 0:
                continue
            lg = np.log(gercek)
            ekle("taban", i, k)
            if lg > q90 and lg >= orta + np.log(3):
                ekle("A", i, k)
            onceki = dolar[k, max(0, i - 30):i]
            onceki = onceki[~np.isnan(onceki)]
            if len(onceki) >= 20 and gercek >= 3 * np.median(onceki):
                ekle("B", i, k)
    oran = {key: v[1] / v[0] if v[0] else float("nan") for key, v in say.items()}
    for p in ("yari1", "yari2", "sonra"):
        tb = oran.get(("taban", p), float("nan"))
        print(f"  {p}: taban %{tb * 100:.1f} (n={say.get(('taban', p), [0])[0]})", end="")
        for ad in ("A", "B"):
            n = say.get((ad, p), [0])[0]
            print(f" | {ad} %{oran.get((ad, p), float('nan')) * 100:.1f} (n={n}, kat {oran.get((ad, p), 0) / tb:.2f})",
                  end="")
        print()
    kat = {(ad, p): oran.get((ad, p), 0) / oran[("taban", p)] for ad in ("A", "B") for p in ("yari1", "yari2", "sonra")}
    s = [kat[("A", "yari1")] >= 1.3 and say.get(("A", "yari1"), [0])[0] >= 300,
         kat[("A", "yari2")] >= 1.3 and say.get(("A", "yari2"), [0])[0] >= 300,
         kat[("A", "sonra")] >= 1.3,
         kat[("A", "yari1")] > kat[("B", "yari1")] and kat[("A", "yari2")] > kat[("B", "yari2")]]
    print("  KARAR A: " + " ".join("✓" if x else "✗" for x in s) + ("  GEÇTİ" if all(s) else "  geçmedi"))


def test3(yol_s, yol_t):
    print("\n=== Test 3: AL bildirimlerine süzgeç")
    with open(yol_s) as f:
        S = json.load(f)
    with open(yol_t) as f:
        T = json.load(f)
    kayit = []
    for n, (orta, q10, q90) in zip(T["sira"], T["t"]):
        x = S[n]
        kayit.append((x["T"], x["sonuc"], orta >= x["c"], (q90 - q10) / x["c"]))
    kayit.sort(key=lambda r: r[0])

    def olcu(liste):
        if not liste:
            return float("nan"), 0
        h = sum(r[1] == "hedef" for r in liste) / len(liste)
        st = sum(r[1] == "stop" for r in liste) / len(liste)
        return (h - st) * 100, len(liste)

    yarim = len(kayit) // 2
    s = []
    for ad, parca in (("1. yarı", kayit[:yarim]), ("2. yarı", kayit[yarim:]), ("tümü", kayit)):
        tum, n = olcu(parca)
        kal, nk = olcu([r for r in parca if r[2]])
        ele, ne = olcu([r for r in parca if not r[2]])
        print(f"  {ad}: tüm sinyaller {tum:+.1f} puan (n={n}) | süzgeçten geçen {kal:+.1f} (n={nk}) | "
              f"elenen {ele:+.1f} (n={ne})")
        if ad != "tümü":
            s.append(kal >= tum + 3)
        else:
            s += [ne >= 0.10 * n, nk >= 300]
    print("  KARAR F: " + " ".join("✓" if x else "✗" for x in s) + ("  GEÇTİ" if all(s) else "  geçmedi"))
    ar = sorted(kayit, key=lambda r: r[3])
    u = len(ar) // 3
    for ad, parca in (("dar aralık", ar[:u]), ("orta", ar[u:2 * u]), ("geniş aralık", ar[2 * u:])):
        st = sum(r[1] == "stop" for r in parca) / len(parca) * 100
        h = sum(r[1] == "hedef" for r in parca) / len(parca) * 100
        print(f"  bilgi {ad}: önce stop %{st:.1f}, önce hedef %{h:.1f} (n={len(parca)})")


if __name__ == "__main__":
    test1(sys.argv[2])
    test2(sys.argv[3])
    test3(sys.argv[4], sys.argv[5])
