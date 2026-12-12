"""Ön kayıt: arastirma/timesfm_onkayit.md.
Kullanım: python timesfm_test.py tahmin gunluk_uzun.json.xz timesfm_tahmin.json   (timesfm[torch] gerekir)
          python timesfm_test.py degerlendir gunluk_uzun.json.xz timesfm_tahmin.json"""
import json
import sys

import numpy as np

from motor import Veri, calistir, ozet
import adaylar as A

SEM = ("BTCUSDT", "ETHUSDT")
BAGLAM, EN_AZ = 1024, 100
BAS_TARIH, SONRA_TARIH = "2018-03-05", "2025-10-01"


def tahmin(V, cikti):
    import torch
    import timesfm
    torch.set_float32_matmul_precision("high")
    model = timesfm.TimesFM_2p5_200M_torch.from_pretrained("google/timesfm-2.5-200m-pytorch")
    model.compile(timesfm.ForecastConfig(max_context=BAGLAM, max_horizon=16, normalize_inputs=True,
                                         use_continuous_quantile_head=True, force_flip_invariance=True,
                                         infer_is_positive=True, fix_quantile_crossing=True))
    bas = V.gun_index(BAS_TARIH)
    sonuc = {"tarih0": V.gun_tarih(bas), "bas": bas, "coin": {}}
    for s in SEM:
        c = V.C[V.si[s]]
        gunler, girdiler = [], []
        for i in range(bas, V.n):
            if np.isnan(c[i]):
                continue
            g = c[max(0, i - BAGLAM + 1):i + 1]
            g = g[~np.isnan(g)]
            if len(g) < EN_AZ:
                continue
            gunler.append(i)
            girdiler.append(g.astype(np.float32))
        t1, t7 = [], []
        for k in range(0, len(girdiler), 64):
            nokta, _ = model.forecast(horizon=7, inputs=girdiler[k:k + 64])
            nokta = np.asarray(nokta)
            t1 += nokta[:, 0].tolist()
            t7 += nokta[:, 6].tolist()
            print(s, k + len(girdiler[k:k + 64]), "/", len(girdiler), flush=True)
        sonuc["coin"][s] = {"gun": gunler, "t1": t1, "t7": t7}
    with open(cikti, "w") as f:
        json.dump(sonuc, f)


def degerlendir(V, yol):
    with open(yol) as f:
        T = json.load(f)
    bas, bit = V.gun_index(BAS_TARIH), V.n - 1
    yari = (bas + bit) // 2
    sonra = V.gun_index(SONRA_TARIH)
    isaret = {}
    for s in SEM:
        k = V.si[s]
        d = T["coin"][s]
        g = np.array(d["gun"])
        for h in ("t1", "t7"):
            x = np.full(V.n, np.nan)
            x[g] = np.array(d[h]) > V.C[k, g]
            isaret[(s, h)] = x
    m1 = A.m1(V)

    def W_(f):
        W = np.zeros_like(V.C)
        for s in SEM:
            W[V.si[s]] = 0.5 * f(s)
        return W

    ADAY = {
        "M1 (kıyas)": m1,
        "T7": W_(lambda s: np.nan_to_num(isaret[(s, "t7")])),
        "T1": W_(lambda s: np.nan_to_num(isaret[(s, "t1")])),
        "TM": W_(lambda s: np.nan_to_num(A.s0(V.C[V.si[s]])) * np.nan_to_num(isaret[(s, "t7")])),
    }

    print("7 günlük yön isabeti (bilgi):")
    for s in SEM:
        k = V.si[s]
        g = np.array(T["coin"][s]["gun"])
        g = g[g + 7 < V.n]
        gercek = V.C[k, g + 7] > V.C[k, g]
        tah = isaret[(s, "t7")][g] > 0
        print(f"  {s}: model %{(tah == gercek).mean() * 100:.1f}  'hep yükselir' %{gercek.mean() * 100:.1f}  "
              f"model 'yükselir' dediği günlerin oranı %{tah.mean() * 100:.1f}"
              f"  | 2025-10 sonrası model %{(tah == gercek)[g >= sonra].mean() * 100:.1f}"
              f" 'hep yükselir' %{gercek[g >= sonra].mean() * 100:.1f}")

    def olc(W, gec, mal):
        gun, islem, mz = calistir(V, W, bas, bit, gecikme=gec, maliyet=mal)
        return ozet(gun), ozet(gun[:yari - bas]), ozet(gun[yari - bas:]), ozet(gun[sonra - bas:]), islem, mz

    def gecer(o, k):
        (t, a, b, _), (kt, ka, kb, _) = o, k
        yuksek = a["cagr"] > ka["cagr"] and b["cagr"] > kb["cagr"]
        risk = (a["sharpe"] >= ka["sharpe"] + 0.05 and b["sharpe"] >= kb["sharpe"] + 0.05 and t["dd"] >= kt["dd"] + 3
                and t["cagr"] >= kt["cagr"] - 2)
        return yuksek or risk

    sonuc = {}
    for (gec, mal), etiket in (((0, 0.0015), "temel"), ((1, 0.0015), "1 gün geç"), ((0, 0.0025), "maliyet %0,25")):
        print(f"\n== {etiket}")
        for ad, W in ADAY.items():
            t, a, b, so, islem, mz = olc(W, gec, mal)
            sonuc[(ad, etiket)] = (t, a, b, so)
            print(f"{ad:12s} yıllık %{t['cagr']:6.1f}  düşüş %{t['dd']:6.1f}  Sharpe {t['sharpe']:.2f}  "
                  f"yarılar %{a['cagr']:.1f} / %{b['cagr']:.1f}  2025-10 sonrası %{so['cagr']:.1f}  "
                  f"işlem {islem}  piyasada %{mz * 100:.0f}")
    print("\nKarar:")
    for ad in list(ADAY)[1:]:
        s = [gecer(sonuc[(ad, e)], sonuc[("M1 (kıyas)", e)]) for e in ("temel", "1 gün geç", "maliyet %0,25")]
        s.append(sonuc[(ad, "temel")][3]["cagr"] >= sonuc[("M1 (kıyas)", "temel")][3]["cagr"])
        print(f"{ad:12s} " + " ".join("✓" if x else "✗" for x in s) + ("  GEÇTİ" if all(s) else "  geçmedi"))


if __name__ == "__main__":
    V = Veri(sys.argv[2])
    if sys.argv[1] == "tahmin":
        tahmin(V, sys.argv[3])
    else:
        degerlendir(V, sys.argv[3])
