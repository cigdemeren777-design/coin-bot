"""Ön kayıt: arastirma/timesfm/onkayit2.md. TimesFM tahminlerini üretir (timesfm[torch] gerekir).
Kullanım: python tahmin2.py oynaklik gunluk_uzun.json.xz cikti.json
          python tahmin2.py hacim gunluk_uzun.json.xz cikti.json PARCA TOPLAM_PARCA
          python tahmin2.py sinyal gunluk_uzun.json.xz cikti.json sinyaller.json"""
import json
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 2)[0])
from motor import Veri  # noqa: E402

BAS_TARIH, HACIM_BAS = "2018-03-05", "2020-01-01"
EVREN, HACIM_BAGLAM, EN_AZ = 100, 256, 60
model = None


def kur():
    global model
    import torch
    import timesfm
    torch.set_float32_matmul_precision("high")
    model = timesfm.TimesFM_2p5_200M_torch.from_pretrained("google/timesfm-2.5-200m-pytorch")
    model.compile(timesfm.ForecastConfig(max_context=1024, max_horizon=16, normalize_inputs=True,
                                         use_continuous_quantile_head=True, force_flip_invariance=True,
                                         infer_is_positive=True, fix_quantile_crossing=True))


def tahminle(girdiler, ufuk, parti=128):
    """Dönüş: her girdi için (ortanca, q10, q90) — ufuk günü sonrası."""
    out = []
    for k in range(0, len(girdiler), parti):
        nokta, dilim = model.forecast(horizon=ufuk, inputs=girdiler[k:k + parti])
        nokta, dilim = np.asarray(nokta), np.asarray(dilim)
        # dilim[..., 0] ortalama, 1..9 → %10..%90
        for a, b in zip(nokta[:, ufuk - 1], dilim[:, ufuk - 1, :]):
            out.append((float(a), float(b[1]), float(b[9])))
        print(k + len(girdiler[k:k + parti]), "/", len(girdiler), flush=True)
    return out


def oynaklik(V):
    bas, out = V.gun_index(BAS_TARIH), {}
    for s in ("BTCUSDT", "ETHUSDT"):
        c = V.C[V.si[s]]
        gunler = [i for i in range(bas, V.n) if not np.isnan(c[i])]
        girdi = []
        for i in gunler:
            g = c[max(0, i - 1023):i + 1]
            girdi.append(g[~np.isnan(g)].astype(np.float32))
        t = tahminle(girdi, 7)
        out[s] = {"gun": gunler, "t": t}
    return out


def evren_gunleri(V):
    """Her gün için (o gün hariç) son 30 günün ortanca dolar hacmine göre ilk EVREN coin."""
    dolar = V.C * V.V
    ort = np.full_like(dolar, np.nan)
    for i in range(30, V.n):
        with np.errstate(all="ignore"):
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ort[:, i] = np.nanmedian(dolar[:, i - 30:i], axis=1)
    sec = {}
    for i in range(V.gun_index(HACIM_BAS), V.n):
        x = np.nan_to_num(ort[:, i], nan=-1)
        x[np.isnan(dolar[:, i])] = -1
        k = np.argsort(-x)[:EVREN]
        sec[i] = [int(j) for j in k if x[j] > 0]
    return sec


def hacim(V, parca, toplam):
    dolar = V.C * V.V
    isler = [(i, k) for i, ks in sorted(evren_gunleri(V).items()) for k in ks]
    isler = isler[parca::toplam]
    girdi, tut = [], []
    for i, k in isler:
        g = dolar[k, max(0, i - HACIM_BAGLAM):i]
        g = g[~np.isnan(g) & (g > 0)]
        if len(g) < EN_AZ:
            continue
        girdi.append(np.log(g).astype(np.float32))
        tut.append((i, k))
    t = tahminle(girdi, 1)
    return {"is": tut, "t": t, "semboller": V.semboller}


def sinyal(V, yol):
    with open(yol) as f:
        S = json.load(f)
    girdi, tut = [], []
    for n, x in enumerate(S):
        if x["s"] not in V.si:
            continue
        c = V.C[V.si[x["s"]]]
        gun = int(x["T"] // 86400000) - V.g0  # sinyalin günü; o gün henüz kapanmadı
        g = c[max(0, gun - 1023):gun]
        g = g[~np.isnan(g)]
        if len(g) < EN_AZ:
            continue
        girdi.append(np.append(g, x["c"]).astype(np.float32))
        tut.append(n)
    t = tahminle(girdi, 3)
    return {"sira": tut, "t": t}


if __name__ == "__main__":
    V = Veri(sys.argv[2])
    kur()
    if sys.argv[1] == "oynaklik":
        r = oynaklik(V)
    elif sys.argv[1] == "hacim":
        r = hacim(V, int(sys.argv[4]), int(sys.argv[5]))
    else:
        r = sinyal(V, sys.argv[4])
    with open(sys.argv[3], "w") as f:
        json.dump(r, f)
