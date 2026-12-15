"""Önceden kaydedilmiş tek seçim, aynı saatteki diğer coinlerle eşleştirilmiş sınav.

Araştırma ortamına özgüdür. Canlı kod, bildirim, anahtar veya emir içermez.
"""
import argparse
import csv
import datetime as dt
import json
from pathlib import Path

import numpy as np

import dokum
import gorsel
import saatlik as st
import yon
from ortak import arsiv, rapor, tarih, TEKRAR, TOHUM

ESLE = ("P1", "P2", "T1")
OLCU = ("yukari", "karli", "birlikte", "net", "stres")


def dogrula(d, beklenen_eksik):
    t, s, c = d["T"], d["s"], d["c"]
    if not len(t) or len(s) != len(t) or d["k"].shape != (len(d["nolar"]), len(t)):
        raise ValueError("Sütun uzunluğu veya bot sayısı uyuşmuyor.")
    if (list(d["semboller"]) != sorted(set(d["semboller"])) or s.min() < 0 or s.max() >= len(d["semboller"])
            or np.any((np.diff(s) < 0) | ((np.diff(s) == 0) & (np.diff(t) <= 0)))):
        raise ValueError("Yinelenen veya sırası bozuk sembol ve saat.")
    for k in ("o", "c", "hi", "l", "v", "h", "atr"):
        a = d[k]
        if len(a) != len(t) or not np.isfinite(a).all() or a.min() < 0:
            raise ValueError(f"Bozuk sütun {k}")
    if (d["l"].min() <= 0 or np.any(d["l"] > np.minimum(c, d["o"]))
            or np.any(d["hi"] < np.maximum(c, d["o"]))):
        raise ValueError("Fiyat kapanış, açılış veya aralıkla uyuşmuyor.")
    bos = np.isnan(d["r"])
    if bos.sum() != beklenen_eksik or np.isinf(d["r"]).any():
        raise ValueError("Eksik etiket sayısı uyuşmuyor.")
    _, sonra = st.sureler(t, s)
    i = np.flatnonzero(sonra >= 24)
    # Arşivde r dört ondalıkla saklanır. Son 24 arşiv saatinin sonrasında fiyat
    # çifti yoksa, ham mumdan oluşturulmuş etiketi sınavda kullanmayız.
    if bos[i].any() or (np.abs((c[i+24]/c[i]-1)*100-d["r"][i]) > .000051).any():
        raise ValueError("24 saat sonraki kapanış etiketi doğrulamıyor.")
    return dict(dogrulanan_fiyat_cifti=len(i), eksik_etiket=int(bos.sum()),
                arsivde_cifti_yok=int(len(t)-len(i)-bos.sum()))


def oku(kaynak, sha):
    ham = arsiv(kaynak, sha)
    if ham.get("surum") != 2 or "o" not in ham["alanlar"]:
        raise ValueError("Bu sınav, eksik gelecekleri tutan ikinci döküm için.")
    eksik = ham["etiket_eksik"]
    d = dokum.cevir(ham, sha)
    return d, dogrula(d, eksik), ham["gunluk"]


def saatler(t, maske):
    """Maskede aynı UTC karar saatinin satırları. Gelecek veya sonuç verisi almaz."""
    i = np.flatnonzero(maske)
    i = i[np.argsort(t[i], kind="stable")]
    a, j = np.unique(t[i], return_index=True)
    return {int(k): grup for k, grup in zip(a, np.split(i, j[1:]))}


def ikinci_kapanis(d, uygun, p1, gruplar):
    """Birinci kapanışın P1 puanını ikinci kapanışın fiyatları ile teyit et."""
    t, s, c, atr = d["T"], d["s"], d["c"], d["atr"]
    secim = np.zeros(len(t), bool)
    ardarda = np.r_[False, (np.diff(t) == 1) & (np.diff(s) == 0) & uygun[:-1]] & uygun
    onceki_p1 = np.r_[False, p1[:-1]]
    r = np.zeros(len(c))
    i = np.flatnonzero(ardarda)
    r[i] = c[i] / c[i-1] - 1.
    for saat in np.unique(t[ardarda & onceki_p1]):
        j = gruplar[int(saat)]
        j = j[ardarda[j]]
        if len(j) < 6:
            continue
        aday = []
        for k in j[onceki_p1[j] & (r[j] > 0)]:
            ortanca = np.median(r[j[j != k]])
            if r[k] > ortanca and atr[k-1] > 0:
                fark = (r[k]-ortanca) / atr[k-1]
                aday.append((-fark, d["semboller"][s[k]], k))
        if aday:
            secim[min(aday)[2]] = True
    return secim


def tek(d, sec, gec):
    """Tüm coinler için ortak pozisyon ve karar günü sınırı. Sıralama sembole göre olamaz."""
    t = d["T"]
    i = np.flatnonzero(sec)
    i = i[np.argsort(t[i], kind="stable")]
    tut = []
    bitis = gun = -1
    for j in i:
        if t[j] <= bitis or t[j]//24 == gun:
            continue
        tut.append(j)
        bitis = int(t[j])+gec+24
        gun = int(t[j])//24
    return np.asarray(tut, dtype=np.int64)


def degerler(d, sonra, i):
    yukari, r, eksik, dogru = yon.olcum(d, sonra, i, 1, .0015)
    return np.column_stack((100.*yukari, 100.*((r > 0) & ~eksik), 100.*dogru,
                            r, np.where(eksik, -100., r))), eksik


def alt_sinirlar(gun, deger):
    """Her giriş gününe bir oy. Kıyas ve seçim aynı haftalarla birlikte çekilir."""
    aktif, j, say = np.unique(gun, return_inverse=True, return_counts=True)
    hafta, h, adet = np.unique((aktif+3)//7, return_inverse=True, return_counts=True)
    ix = np.random.default_rng(TOHUM).integers(0, len(hafta), (TEKRAR, len(hafta)))
    bol = adet[ix].sum(1)
    out = {}
    for isim, a in deger.items():
        ort, alt = {}, {}
        for et, x in zip(OLCU, a.T):
            v = np.bincount(j, weights=x)/say
            ort[et] = v.mean()
            if et in ("birlikte", "net") and isim in ("secim", "fark"):
                b = np.bincount(h, weights=v)[ix].sum(1)/bol
                alt[et] = np.quantile(b, .05/12) if len(hafta) > 1 else None
        out[isim] = dict(gun_ort=ort, alt=alt)
    return dict(**out, gun=len(aktif), hafta=len(hafta))


def esle(d, sonra, i, gruplar, kat):
    t, sym = d["T"], d["s"]
    secim, eksik = degerler(d, sonra, i)
    kayit = []
    karsilik = []
    secili = []
    sayac = kayip = 0
    for j, k in enumerate(i):
        an = int(t[k])
        diger = gruplar[an]
        diger = diger[sym[diger] != sym[k]]
        satir = dict(s=d["semboller"][sym[k]], kat=int(kat[k])+1, karar=utc(an),
                     fiyat=d["c"][k], eksik=int(eksik[j]), diger_adet=len(diger))
        for saat in (1, 24, 25):
            satir[f"f{saat}"] = d["c"][k+saat] if sonra[k] >= saat else None
        satir.update({k:round(float(v), 7) for k,v in zip(OLCU, secim[j])})
        kayit.append(satir)
        if len(diger) < 5:
            continue
        v, e = degerler(d, sonra, diger)
        sayac += len(v)
        kayip += e.sum()
        ort = v.mean(0)
        satir.update({"diger_eksik": int(e.sum()), **{"diger_"+k:round(float(z),7) for k,z in zip(OLCU,ort)}})
        karsilik.append(ort)
        secili.append(j)
    n = len(secili)
    o = dict(n=n, eslesmeyen=len(i)-n, diger_adet=sayac, diger_eksik=kayip,
             secim_eksik=eksik.sum(), gecti=False)
    if not n:
        return o, kayit
    secim = secim[secili]
    kiyas = np.array(karsilik)
    gun = (t[i[secili]]+1)//24
    o.update(alt_sinirlar(gun, dict(secim=secim, diger=kiyas, fark=secim-kiyas)))
    alt = o["fark"]["alt"]
    o["gecti"] = bool(n == len(i) and all(alt[k] is not None and alt[k] > 0 for k in ("net","birlikte")))
    return o, kayit


def utc(saat):
    return dt.datetime.fromtimestamp(3600*int(saat), dt.timezone.utc).isoformat(timespec="minutes")


def kos(d, kontrol, kaynak):
    sec, donem, kat, sonra = yon.yaris(d)
    gruplar = saatler(d["T"], sec["F"])
    sec["T1"] = ikinci_kapanis(d, sec["F"], sec["P1"], gruplar)

    def brier(k):
        return sum(z[k]*z["sinav"] for z in donem)/sum(z["sinav"] for z in donem)

    br, sr = brier("brier"), brier("sabit_brier")
    adaylar, eslesen, satirlar, indis = {}, {}, [], {}
    for ad, maske in sec.items():
        secici = tek if ad == "T1" else yon.cakismasiz
        model = ad not in ("P3","P4","P5") or br < sr
        v = adaylar[ad] = yon.deger(d, maske, kat, sonra, model, secici)
        if ad == "F":
            v["gecti"] = False
        if ad in ESLE:
            i = indis[ad] = secici(d, maske, 1)
            o, satir = esle(d, sonra, i, gruplar, kat)
            satirlar.extend(dict(kural=ad, **x) for x in satir)
            eslesen[ad] = o
            if len(i) != v["n"]:
                raise ValueError("Karar sayısı uyuşmuyor.")
            if len(i) and o["eslesmeyen"] == 0:
                for k, ad2 in (("birlikte","gun_dogru"),("net","gun_net")):
                    if not np.isclose(o["secim"]["gun_ort"][k], v[ad2], atol=1e-9, rtol=0):
                        raise ValueError("Gün ortalaması uyuşmuyor.")
            v["kosullar"]["ayni_saat"] = o["gecti"]
            v["gecti"] = bool(v["gecti"] and o["gecti"])
        print(ad, v["n"], v.get("isabet"), v.get("net"), v["gecti"], flush=True)
    r = dict(kaynak=kaynak, kontrol=kontrol, kayit=len(d["T"]), sembol=len(d["semboller"]),
             bas=utc(d["T"].min()), bit=utc(d["T"].max()), sinav_bas=tarih(donem[0]["saat"]//24),
             katlar=donem, brier=br, sabit_brier=sr, adaylar=adaylar, eslesen=eslesen,
             gecen=[a for a,x in adaylar.items() if x["gecti"]], kisa_al=False, otomatik_terfi=False)
    return r, satirlar, indis


def yaz(dizin, r, satirlar):
    dizin.mkdir(exist_ok=True, parents=True)
    rapor(r, dizin/"secim.json")
    with (dizin/"secimler.csv").open("w", encoding="utf-8", newline="") as f:
        alan = list(dict.fromkeys(k for x in satirlar for k in x))
        w = csv.DictWriter(f, fieldnames=alan, lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(satirlar, key=lambda x:(x["karar"], x["kural"], x["s"])))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dokum", type=Path)
    p.add_argument("kaynak", type=Path)
    p.add_argument("cikti", type=Path)
    a = p.parse_args()
    bilgi = json.loads(a.kaynak.read_bytes())
    d, kontrol, gunluk = oku(a.dokum, bilgi["sha256"])
    r, satirlar, indis = kos(d, kontrol, bilgi)
    kart = gorsel.kartlar(d, gunluk, r, indis)
    yaz(a.cikti, r, satirlar)
    rapor(kart, a.cikti/"gorsel.json")
