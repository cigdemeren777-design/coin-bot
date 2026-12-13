"""Seçimler sabitlendikten sonra yalnız betimleyici görselleştirme. KARNE_YONTEM.md."""
from collections import defaultdict
from itertools import groupby
import math
import statistics

import numpy as np

import saatlik
import yon

SINIR = (-10., -5., -2., 0., 2., 5., 10.)


def oynakliklar(gunler):
    """Harita anahtarı bir günlük mumun açıldığı saat değil, kapandığı UTC saatidir."""
    gunler = sorted(gunler, key=lambda x:x[0])
    sonuc = {}
    for j in range(30,len(gunler)):
        m = gunler[j-30:j+1]
        if any(x[4]<=0 or not math.isfinite(x[4]) or x[0]%24 for x in m):
            continue
        if any(b[0]-a[0]!=24 for a,b in zip(m,m[1:])):
            continue
        r = [math.log(b[4]/a[4]) for a,b in zip(m,m[1:])]
        sonuc[m[-1][0]+24] = statistics.stdev(r)
    return sonuc


def sakinlik(d, gunler, i):
    """Sonuç görmeden aynı saatteki tüm adaylara aynı geçmiş eşiği uygula."""
    t, s = d["T"], d["s"]
    isimler = d["semboller"]
    vol = {}
    gruplar = {"sakin": [], "hareketli": [], "sinifsiz": []}
    eski = []
    for an, j in groupby(sorted(i, key=lambda k:(t[k],s[k])), key=lambda k:int(t[k])):
        esik = np.quantile(eski, .33) if len(eski)>=100 else None
        yeni = []
        for k in j:
            ad = isimler[s[k]]
            if ad not in vol:
                vol[ad] = oynakliklar(gunler.get(ad, []))
            v = vol[ad].get(an//24*24)
            grup = "sinifsiz"
            if v is not None:
                yeni.append(round(v,6))
                if esik is not None:
                    grup = "sakin" if v<esik else "hareketli"
            gruplar[grup].append(k)
        eski = (eski+yeni)[-2000:]
    return {k:np.array(v, dtype=np.int64) for k,v in gruplar.items()}


def temas(d, sonra, i):
    """İlk temas. Karar mumunu, giriş mumunu ve vadeden sonraki mumları kullanmaz."""
    son = int(d["T"].max())
    o = dict(hedef=0,stop=0,ikisi=0,sure=0,eksik=0,takvim_disi=0,n=0)
    for k in i:
        if int(d["T"][k])+73>son:
            o["takvim_disi"] += 1
            continue
        o["n"] += 1
        if sonra[k] < 1:
            o["eksik"] += 1
            continue
        giris = d["c"][k+1]
        stop = giris*(1-min(3*d["atr"][k], .10))
        hedef = giris+giris/10
        for j in range(k+2, k+min(73, sonra[k])+1):
            l,h = d["l"][j],d["hi"][j]
            asagi = l<=stop or math.isclose(l,stop,rel_tol=9e-16)
            yukari = h>=hedef or math.isclose(h,hedef,rel_tol=9e-16)
            if asagi or yukari:
                o["stop" if asagi else "hedef"] += 1
                o["ikisi"] += int(asagi and yukari)
                break
        else:
            o["sure" if sonra[k]>=73 else "eksik"] += 1
    if o["n"] != sum(o[k] for k in ("hedef","stop","sure","eksik")):
        raise ValueError("İlk temas sayımı uyuşmuyor.")
    return o


def yol(d, sonra, i):
    """Her saatte yalnız kopmadan ilerleyen gözlemler. Her sütunda ayrı payda."""
    c = d["c"]
    a = []
    for saat in range(25):
        j = i[sonra[i]>=saat]
        degisim = (c[j+saat]/c[j]-1)*100
        q = np.quantile(degisim,[.25,.5,.75]).tolist() if len(j) else [None]*3
        a.append(dict(n=len(j),ort=degisim.mean() if len(j) else None,alt=q[0],ortanca=q[1],ust=q[2]))
    return a


def dagilim(net):
    # Sıfıra eşit getiri dördüncü, yani kârsız grupta.
    ix = np.searchsorted(SINIR, net, side="left")
    return np.bincount(ix, minlength=len(SINIR)+1).tolist()


def grup(d, sonra, i, ozet=False):
    yukari, r, eksik, dogru = yon.olcum(d, sonra, i, 1, .0015)
    tam = r[~eksik]
    o = dict(n=len(i),gun=len(set((d["T"][i]+1)//24)), eksik=eksik.sum(),
             artan=yukari.sum(), karli=(tam>0).sum(), ortak=dogru.sum(),
             ort=tam.mean() if len(tam) else None, ortanca=np.median(tam) if len(tam) else None)
    if ozet:
        return o
    return dict(**o, yol=yol(d,sonra,i), dagilim=dagilim(tam), temas=temas(d,sonra,i))


def kartlar(d, gunler, r, indis):
    _,sonra = saatlik.sureler(d["T"],d["s"])
    aday,coin = {},{}
    for ad,i in indis.items():
        v = r["adaylar"][ad]
        o = aday[ad] = grup(d,sonra,i)
        if (o["n"]!=v["n"] or o["ortak"]!=v.get("dogru",0) or o["eksik"]!=v.get("eksik",0)
                or o["n"]!=sum(o["dagilim"])+o["eksik"] or o["karli"]!=sum(o["dagilim"][4:])):
            raise ValueError(ad+" dağılımı ana sınavla uyuşmuyor.")
        o["esleme"] = r["eslesen"][ad]
        if ad=="P1":
            o["oynaklik"] = {k:grup(d,sonra,j,True) for k,j in sakinlik(d,gunler,i).items()}
            sira = defaultdict(list)
            for k in i:
                sira[d["semboller"][d["s"][k]]].append(k)
            coin = {s:grup(d,sonra,np.asarray(j),True) for s,j in sorted(sira.items())}
    return dict(sembol=r["sembol"], kaynak=r["kaynak"]["sha256"], bas=r["sinav_bas"], bit=r["bit"][:10],
                aday=aday, coin=coin, sinir=SINIR)
