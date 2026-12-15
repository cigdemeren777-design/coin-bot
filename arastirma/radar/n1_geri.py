"""N1'in hiç görmediği 2021–2023 yıllarında sınavı. Kurallar: N1_GERI_ONKAYIT.md (veriden önce sabitlendi).

Kullanım (arastirma/radar içinden):
  python n1_geri.py indir <klasor>     # Binance resmi arşivinden 1 saatlik mumlar -> <klasor>/mumlar.npz
  python n1_geri.py sina <klasor>      # sınav -> <klasor>/n1_geri_sonuc.json
Model yeniden eğitilmez; dondurulmuş net1_model.json olduğu gibi puanlanır."""
import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import net1
import saatlik as st
import yon
from ortak import rapor, tarih

KOK = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"
AYLAR = [f"{y}-{m:02d}" for y in (2021, 2022, 2023) for m in range(1, 13)]
MODEL = Path(__file__).with_name("net1_model.json")
MODEL_SHA = "6622fc2094f836c8959adb83d0e8d90bd88a21f80d8e8ec043a18db1b3fc4d13"
HARIC = {"USDC", "BUSD", "TUSD", "USDP", "PAX", "DAI", "FDUSD", "UST", "USTC", "SUSD", "USDS", "USDSB", "EUR", "GBP",
         "AUD", "BRL", "TRY", "RUB", "UAH", "NGN", "BIDR", "IDRT", "BVND", "AEUR", "EURI", "PAXG", "XAUT"}


def _al(url, deneme=8):
    for i in range(deneme):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if i == deneme - 1:
                raise
        except Exception:  # yarım okuma, bağlantı kopması
            if i == deneme - 1:
                raise
        time.sleep(min(30, 2 ** i))


def semboller():
    out, isaret = [], ""
    while True:
        x = _al(f"{KOK}?delimiter=/&prefix=data/spot/monthly/klines/&marker={isaret}").decode()
        out += re.findall(r"<Prefix>data/spot/monthly/klines/([A-Z0-9]+)/</Prefix>", x)
        m = re.search(r"<NextMarker>([^<]+)</NextMarker>", x)
        if "<IsTruncated>true</IsTruncated>" not in x or not m:
            break
        isaret = m.group(1)
    sec = []
    for s in sorted(set(out)):
        if not s.endswith("USDT"):
            continue
        b = s[:-4]
        if not b or b in HARIC or b.endswith(("UP", "DOWN", "BULL", "BEAR")):
            continue
        sec.append(s)
    return sec


def _ay(s, ay):
    z = _al(f"{KOK}/data/spot/monthly/klines/{s}/1h/{s}-1h-{ay}.zip")
    if not z:
        return None
    with zipfile.ZipFile(io.BytesIO(z)) as f:
        satir = [r for r in csv.reader(io.TextIOWrapper(f.open(f.namelist()[0]))) if r and r[0].isdigit()]
    a = np.array([[float(r[0]), float(r[2]), float(r[3]), float(r[4]), float(r[7])] for r in satir])
    if not len(a):
        return None
    a[:, 0] = np.where(a[:, 0] > 1e14, a[:, 0] / 1000, a[:, 0])  # mikro saniyeli dosyalar
    return a


def indir(klasor):
    klasor = Path(klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    sem = semboller()
    print(len(sem), "USDT paritesi", flush=True)
    isler = [(s, a) for s in sem for a in AYLAR]
    ara = klasor / "aylar"
    ara.mkdir(exist_ok=True)

    def getir(p):
        yol = ara / f"{p[0]}_{p[1]}.npy"
        yok = ara / f"{p[0]}_{p[1]}.yok"
        if yol.exists():
            return np.load(yol)
        if yok.exists():
            return None
        a = _ay(*p)
        if a is None:
            yok.touch()
        else:
            np.save(yol, a)
        return a
    with ThreadPoolExecutor(16) as h:
        sonuc = list(h.map(getir, isler))
    veri = {}
    for (s, _), a in zip(isler, sonuc):
        if a is not None:
            veri.setdefault(s, []).append(a)
    np.savez_compressed(klasor / "mumlar.npz", **{s: np.concatenate(v) for s, v in veri.items()})
    print(len(veri), "paritede veri", sum(len(np.concatenate(v)) for v in veri.values()), "mum", flush=True)


def _atr_orani(T, hi, lo, c):
    """UTC günlük mumlardan 14 günlük Wilder ATR / kapanış; saat, yalnız ÖNCEKİ kapanmış günün değerini görür."""
    gun = T // 24
    g, i0 = np.unique(gun, return_index=True)
    i1 = np.r_[i0[1:], len(T)]
    H = np.maximum.reduceat(hi, i0)
    L = np.minimum.reduceat(lo, i0)
    C = c[i1 - 1]
    tr = np.r_[H[0] - L[0], np.maximum(H[1:] - L[1:], np.maximum(abs(H[1:] - C[:-1]), abs(L[1:] - C[:-1])))]
    atr = np.full(len(g), np.nan)
    if len(g) >= 14:
        v = tr[:14].mean()
        atr[13] = v
        for k in range(14, len(g)):
            v = (v * 13 + tr[k]) / 14
            atr[k] = v
    oran = atr / C
    # gün k'nın saatleri, k-1 gününün (kapanmış) ATR'sini görür; takvim boşluğu varsa görmez
    once = np.full(len(g), np.nan)
    once[1:] = np.where(g[1:] - g[:-1] == 1, oran[:-1], np.nan)
    return np.nan_to_num(once[np.searchsorted(g, gun)], nan=0.)


def kur(klasor):
    z = np.load(Path(klasor) / "mumlar.npz")
    sem = sorted(z.files)
    parca = {k: [] for k in ("s", "T", "c", "hi", "l", "v", "atr")}
    for j, s in enumerate(sem):
        a = z[s]
        a = a[np.argsort(a[:, 0], kind="stable")]
        T = (a[:, 0] // 3_600_000).astype(np.int64)
        tut = np.r_[True, np.diff(T) > 0]  # aynı saatin tekrarı atılır
        a, T = a[tut], T[tut]
        hi, lo, c, qv = a[:, 1], a[:, 2], a[:, 3], a[:, 4]
        iyi = (hi > 0) & (lo > 0) & (c > 0) & (hi >= lo) & (qv >= 0) & np.isfinite(a).all(1)
        a, T, hi, lo, c, qv = a[iyi], T[iyi], hi[iyi], lo[iyi], c[iyi], qv[iyi]
        if not len(T):
            continue
        for k, v in (("s", np.full(len(T), j)), ("T", T), ("c", c), ("hi", hi), ("l", lo), ("v", qv),
                     ("atr", _atr_orani(T, hi, lo, c))):
            parca[k].append(v)
    d = {k: np.concatenate(v) for k, v in parca.items()}
    d["s"] = d["s"].astype(np.int32)
    d["T"] = d["T"].astype(np.int32)
    d["semboller"] = np.array(sem)
    d["h"] = st.hizala(d["v"], 24, np.sum)  # canlıdaki gibi son 24 saatin işlem hacmi (USDT)
    d["h"] = np.nan_to_num(d["h"], nan=0.)
    return d


def agac_puanla(model, x):
    """Dondurulmuş ağaçları tüm satırlarda vektörel puanla (net1.oku_model ile aynı yol)."""
    y = np.full(len(x), model["taban"])
    satir = np.arange(len(x))
    for agac in model["agaclar"]:
        yaprak = np.array([len(n) == 1 for n in agac])
        oz = np.array([n[0] if len(n) > 1 else 0 for n in agac], int)
        es = np.array([n[1] if len(n) > 1 else 0. for n in agac])
        sol = np.array([n[2] if len(n) > 1 else i for i, n in enumerate(agac)], int)
        sag = np.array([n[3] if len(n) > 1 else i for i, n in enumerate(agac)], int)
        deger = np.array([n[0] if len(n) == 1 else 0. for n in agac])
        i = np.zeros(len(x), int)
        while not yaprak[i].all():
            i = np.where(yaprak[i], i, np.where(x[satir, oz[i]] <= es[i], sol[i], sag[i]))
        y += deger[i]
    return y


def _kontrol(d, x, uygun, model, r, p):
    """Bağımsız kontroller: (1) girdiler canlı koddaki net_izle.girdi ile, (2) puanlar net1.oku_model ile aynı."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from botlar import net_izle
    rng = np.random.default_rng(7)
    aday = rng.choice(np.flatnonzero(uygun), size=min(300, uygun.sum()), replace=False)
    b = list(d["semboller"]).index("BTCUSDT")
    bi = {int(t): k for k, t in zip(np.flatnonzero(d["s"] == b), d["T"][d["s"] == b])}
    def mumlar(k):
        return [SimpleNamespace(c=d["c"][j], h=d["hi"][j], l=d["l"][j], qv=d["v"][j]) for j in range(k - 168, k + 1)]
    for k in aday:
        canli = net_izle.girdi(mumlar(k), mumlar(bi[int(d["T"][k])]))
        np.testing.assert_allclose(canli, x[k], rtol=1e-7, atol=1e-6)  # canlı hacmi yuvarlar
        assert abs(net1.oku_model(model["getiri"], x[k]) - r[k]) < 1e-9
        assert abs(1 / (1 + math.exp(-net1.oku_model(model["ortak_logit"], x[k]))) - p[k]) < 1e-9
    return len(aday)


def _yil_ozeti(d, sec, sonra):
    i = yon.cakismasiz(d, sec, 1)
    _, r, eksik, basari = yon.olcum(d, sonra, i, 1, .0015)
    yil = ((d["T"][i] + 1) // 24).astype("datetime64[D]").astype("datetime64[Y]").astype(int) + 1970
    out = {}
    for y in sorted(set(yil)):
        m = yil == y
        gun, ort = st.ortalamalar((d["T"][i][m] + 1) // 24, r[m])
        out[str(y)] = dict(n=int(m.sum()), net=float(r[m].mean()), gun=len(gun), gun_net=float(ort.mean()),
                           karli=float(100 * (r[m] > 0).mean()), basari=float(100 * basari[m].mean()))
    return out


def sina(klasor):
    veri = MODEL.read_bytes()
    assert hashlib.sha256(veri).hexdigest() == MODEL_SHA, "Model dosyası değişmiş"
    model = json.loads(veri)
    d = kur(klasor)
    print(len(d["semboller"]), "parite", len(d["T"]), "satır", flush=True)
    uygun, x, sonra = net1.girdiler(d)
    xu = np.where(uygun[:, None], x, 0.)
    r = np.where(uygun, agac_puanla(model["getiri"], xu), np.nan)
    p = np.where(uygun, 1 / (1 + np.exp(-agac_puanla(model["ortak_logit"], xu))), np.nan)
    kontrol = _kontrol(d, x, uygun, model, r, p)
    n1 = uygun & (r >= .30) & (p >= .52)
    t = d["T"]
    kat = np.minimum(5, (6 * (t - t.min()) // (t.max() - t.min() + 1))).astype(int)
    sonuc = dict(model_sha256=MODEL_SHA, parite=len(d["semboller"]), satir=len(t), ilk=tarih(int(t.min()) // 24),
                 son=tarih(int(t.max()) // 24), uygun=int(uygun.sum()), uygun_parite=int(len(np.unique(d["s"][uygun]))),
                 n1_secilen=int(n1.sum()), kontrol_ornek=kontrol)
    for ad, sec in (("T", uygun), ("N1", n1)):
        a = yon.deger(d, sec, kat, sonra, True)
        a["yillar"] = _yil_ozeti(d, sec, sonra)
        sonuc[ad] = a
    a, b = sonuc["N1"], sonuc["T"]
    sonuc["karar"] = dict(
        gun_pozitif=bool(a["n"] and a["gun_net"] > 0),
        kiyastan_iyi=bool(a["n"] and a["gun_net"] > b["gun_net"]),
        bes_haric_pozitif=bool(a.get("en_iyi_bes_haric") is not None and a["en_iyi_bes_haric"] > 0),
        alt_sinir_pozitif=bool(a.get("net_alt") is not None and a["net_alt"] > 0))
    sonuc["karar"]["tutarli"] = all(sonuc["karar"].values())
    rapor(sonuc, Path(klasor) / "n1_geri_sonuc.json")
    print(json.dumps(sonuc["karar"]), flush=True)
    for ad in ("T", "N1"):
        z = sonuc[ad]
        print(ad, "n", z["n"], "net", z.get("net"), "gun_net", z.get("gun_net"), "bes_haric", z.get("en_iyi_bes_haric"),
              "net_alt", z.get("net_alt"), "isabet", z.get("isabet"), flush=True)
        print("  yıllar", json.dumps(z["yillar"]), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("is_", choices=("indir", "sina"))
    p.add_argument("klasor")
    a = p.parse_args()
    (indir if a.is_ == "indir" else sina)(a.klasor)
