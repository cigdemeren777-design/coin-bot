"""Ön kayıt: arastirma/timesfm/onkayit3.md.
Kullanım: python sakin.py gunluk_uzun.json.xz sinyaller.json sinyaller_bant.json"""
import json
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 2)[0])
from motor import Veri  # noqa: E402

V = Veri(sys.argv[1])


def oynaklik(x):
    if x["s"] not in V.si:
        return None
    c = V.C[V.si[x["s"]]]
    gun = int(x["T"] // 86400000) - V.g0
    p = c[max(0, gun - 31):gun]
    p = p[~np.isnan(p)]
    if len(p) < 21:
        return None
    return float(np.std(np.diff(np.log(p)), ddof=1))


def olcu(liste):
    if not liste:
        return float("nan"), 0
    h = sum(r["sonuc"] == "hedef" for r in liste) / len(liste)
    s = sum(r["sonuc"] == "stop" for r in liste) / len(liste)
    return (h - s) * 100, len(liste)


def isaretle(yol):
    with open(yol) as f:
        S = json.load(f)
    S = sorted(S, key=lambda r: r["T"])
    gecmis = []
    for r in S:
        o = oynaklik(r)
        r["o"] = o
        r["kal"] = True
        if o is not None and len(gecmis) >= 100:
            r["kal"] = o >= np.percentile(gecmis, 33)
        if o is not None:
            gecmis.append(o)
    return S


def rapor(ad, S):
    y = len(S) // 2
    out = {}
    for parca_ad, parca in (("1. yarı", S[:y]), ("2. yarı", S[y:]), ("tümü", S)):
        tum, n = olcu(parca)
        kal, nk = olcu([r for r in parca if r["kal"]])
        ele, ne = olcu([r for r in parca if not r["kal"]])
        out[parca_ad] = (tum, kal, n, nk, ne)
        print(f"  {ad} {parca_ad}: tümü {tum:+.1f} puan (n={n}) | kalan {kal:+.1f} (n={nk}) | elenen {ele:+.1f} (n={ne})")
    return out


print("=== Kural S: sakin coinlerde AL bildirimi gönderme")
g1, g2 = rapor("G1", isaretle(sys.argv[2])), rapor("G2", isaretle(sys.argv[3]))
s = [g1["1. yarı"][1] >= g1["1. yarı"][0] + 3 and g1["2. yarı"][1] >= g1["2. yarı"][0] + 3,
     g2["tümü"][1] >= g2["tümü"][0] + 3 and g2["1. yarı"][1] >= g2["1. yarı"][0]
     and g2["2. yarı"][1] >= g2["2. yarı"][0],
     g1["tümü"][4] >= 0.1 * g1["tümü"][2] and g2["tümü"][4] >= 0.1 * g2["tümü"][2] and g1["tümü"][3] >= 300]
print("KARAR S: " + " ".join("✓" if x else "✗" for x in s) + ("  GEÇTİ" if all(s) else "  geçmedi"))
