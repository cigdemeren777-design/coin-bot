"""Yalnız dosya okur. Fiyat yolunu, giriş zamanını ve ücreti bot kodundan bağımsız doğrular."""
import argparse
import datetime as dt
import json
import math
import statistics
from collections import Counter
from decimal import Decimal
from pathlib import Path

SAAT, GUN = 3600, 86400
ASGARI_GUN, ASGARI_N = 90, 100


def saniye(s):
    t = dt.datetime.fromisoformat(s)
    if t.utcoffset() is None:
        raise ValueError("Zaman dilimi eksik.")
    return int(t.timestamp())


def kontrol(kosul, mesaj):
    if not kosul:
        raise ValueError(mesaj)


def fiyat(x):
    return type(x) in (float, int) and math.isfinite(x) and x>0


def giderli(ilk, son):
    # Borsa komisyonu ve kayma her aşamada %0,15. Başlangıç sermayesinden gider de ödenir.
    kontrol(fiyat(ilk) and fiyat(son), "Geçersiz giriş veya çıkış.")
    a, b = Decimal(str(ilk)), Decimal(str(son))
    return float(100*(b*9985-a*10015)/(a*10015))


def yuzde(k,n):
    return round(100*k/n, 3) if n else None


def ham(kayit, an, oz=None):
    """Farklı sürümlerden eski AL kayıtları. Vadedeki son kapalı 15 dakikalık mum."""
    yukari = karli = vadesi_doldu = bekleyen = degisen = korunmus = 0
    net = []
    for x in kayit:
        if x["karar"] != "AL" or not 0 <= an-x["zaman"] < 30*GUN:
            continue
        if an-x["zaman"] < GUN:
            bekleyen += 1
            continue
        vadesi_doldu += 1
        t = (int(x["zaman"])+GUN)//900*900
        dogru = x.get("teyit24") or {}
        if x.get("olcum_sn") == t:
            son = x.get("bitis_fiyat")
        elif dogru.get("an") == t:
            son = dogru.get("fiyat")
            if fiyat(son) and isinstance(x.get("sonuc"), bool):
                korunmus += 1
                degisen += x["sonuc"] != (son > x["fiyat"])
        else:
            continue
        if not fiyat(son) or not fiyat(x["fiyat"]):
            continue
        yukari += son > x["fiyat"]
        r = giderli(x["fiyat"], son)
        karli += r>0
        net.append(r)
    n = len(net)
    k = dict(toplam=vadesi_doldu, bekleyen=bekleyen, eksik=vadesi_doldu-n, n=n, yukari=yukari, karli=karli,
             ort=round(statistics.mean(net),5) if net else None)
    if oz is not None:
        kontrol(all(oz[key] == v for key, v in k.items()), "Ham karne tutar veya sayım farkı.")
    return dict(**k, yeniden_olculen=korunmus, farkli_yon=degisen,
                yukselme_yuzde=yuzde(yukari,n) if n==vadesi_doldu else None,
                masraf_sonrasi_yuzde=yuzde(karli,n) if n==vadesi_doldu else None)


def yon(ad, d, an, o=None, mumlar=None, es=None):
    kontrol(ad in ("P1","P2"), "Bilinmeyen kural.")
    mumlar = mumlar or {}
    ilk = d["bas"]
    saat = an//SAAT*SAAT
    gun = (saat-ilk)//GUN if ilk is not None else 0
    kontrol(ilk is None or (ilk % SAAT == 0 and ilk <= d["son"] <= saat), f"{ad} ölçüm saati hatalı.")
    onceki, getiriler = {}, []
    adet = Counter()
    kayit = ([(x["s"], x, "bitti") for x in d["sonuclar"]] +
             [(s,x,"acik") for s,x in d["acik"].items()] +
             [(x["s"], x, "eksik") for x in d.get("eksikler",[])])
    for s,x,durum in sorted(kayit,key=lambda r:r[1]["an"]):
        t = x["an"]
        kim = f"{ad} {s} {t}"
        kontrol(ilk is not None and ilk<=t<=d["son"] and t%SAAT==0, kim+" karar zamanı.")
        kontrol(t>onceki.get(s,-1), kim+" mükerrer veya çakışan kayıt.")
        onceki[s] = t+25*SAAT
        kontrol(fiyat(x["karar_fiyat"]) and fiyat(x["esik"]) and fiyat(x["skor"]) and x["skor"]>=x["esik"],
                kim+" eşik veya fiyat hatası.")
        kontrol(ad!="P2" or x["h1"] is True, kim+" hacimli dönüş teyidi yok.")
        if "tespit" in x:
            kontrol(t<=x["tespit"]<t+SAAT and x["tespit"]<=an, kim+" girişten sonra kaydedilmiş.")
            if "egitim" in x:
                kontrol(0<=x["tespit"]-saniye(x["egitim"])<=48*SAAT, kim+" eğitim zamanı geçersiz.")
        if "tespit" not in x or "egitim" not in x:
            adet["eksik_zaman_damgasi"] += 1
        yol = x.get("yol",[])
        kontrol(isinstance(yol,list) and len(yol)<=25 and all(map(fiyat,yol)) and t+len(yol)*SAAT<=saat,
                kim+" henüz kapanmamış veya bozuk fiyat.")
        for j, p in enumerate([x["karar_fiyat"]]+yol):
            anahtar = s, t+j*SAAT
            if anahtar in mumlar:
                kontrol(p==mumlar[anahtar], kim+" saatlik mum uyuşmuyor.")
                adet["grafikle_dogrulanan"] += 1
        if es and (s,t) in es and yol:
            y = es[s,t]
            if "giris" in y:
                kontrol(y["giris"]==yol[0], kim+" iki kâğıt defterinin girişi farklı.")
                adet["ikinci_defterle_dogrulanan"] += 1
        if durum!="bitti":
            if t+25*SAAT<=saat:
                adet["acik_eksik"] += (durum=="acik")
            else:
                kontrol(durum=="acik", kim+" vade öncesi eksik yazılmış.")
                adet["bekleyen"] += 1
            continue
        kontrol(x["son"]==t+25*SAAT<=x.get("sonuc_tespit",an)<=an and len(yol)==25 and not x.get("celiski"),
                kim+" vade veya yol eksik.")
        kontrol([x["giris"],x["fiyat24"],x["cikis"]]==[yol[0],yol[23],yol[24]],kim+" fiyatlar farklı.")
        yukari = yol[23]>x["karar_fiyat"]
        r = giderli(yol[0],yol[24])
        dogru = yukari and r>0
        kontrol(abs(x["net"]-r)<=5.1e-8 and x["yukari"] is yukari and
                x["karli"] is (r>0) and x["dogru"] is dogru,kim+" yön veya net sonuç yanlış.")
        getiriler.append(r)
        adet.update(yukari=yukari,karli=r>0,dogru=dogru)
    n, eksik = len(getiriler), d["eksik"]+adet["acik_eksik"]
    payda = n+eksik
    a = dict(n=n, acik=len(d["acik"]), yukari=adet["yukari"], karli=adet["karli"], dogru=adet["dogru"],
             toplam=payda, belirsiz=eksik)
    if o:
        kontrol(all(o[k]==v for k,v in a.items()),ad+" özet sayımı tutmuyor.")
    engel = []
    if gun < ASGARI_GUN:
        engel.append("90 tam gün dolmadı.")
    if n < ASGARI_N:
        engel.append("100 olgunlaşmış işlem yok.")
    if eksik or d.get("arsiv_disinda") or len(d.get("eksikler",[]))!=d["eksik"]:
        engel.append("Eksik veya arşiv dışı kayıt var.")
    return dict(**a, gun=gun, gozlenen_saat=d.get("gozlenen_saat",0), bekleyen=adet["bekleyen"],
                grafik_kontrol=adet["grafikle_dogrulanan"], giris_eslesme=adet["ikinci_defterle_dogrulanan"],
                eski_damgasiz=adet["eksik_zaman_damgasi"], ort_net=round(statistics.mean(getiriler),5) if n else None,
                basari_yuzde=yuzde(adet["dogru"],payda), engel=engel)


def rapor(dizin):
    def oku(ad):
        return json.loads((dizin/(ad+".json")).read_bytes())
    h, o = oku("hafiza"), oku("ozet")
    an = saniye(o["guncelleme"])
    kontrol(oku("surum")["guncelleme"] == o["guncelleme"], "Özet ve sürüm aynı taramadan değil.")
    r = o["radar"]
    kontrol(r["kisa_al"] is False and r["deney"]["otomatik_terfi"] is False, "Beklenmeyen alım ayarı.")
    mumlar = {}
    for f in (dizin/"coin").glob("*.json"):
        m = json.loads(f.read_bytes())
        kontrol(o["guncelleme"]==m["guncelleme"] and f.stem==m["sembol"], "Farklı taramadan coin.")
        for x in m.get("mumlar",{}).get("1h", []):
            kontrol(x[0]<=an and x[0]%3600==0, "Geçersiz saatlik kapanış.")
            mumlar[f.stem,x[0]]=x[4]
    k = h["RADAR2"]["ileri"]
    out = dict(kesim=o["guncelleme"], otomatik_terfi=False, kisa_al=False,
               ham24=ham(h["KARNE"],an,r.get("ham24")))
    for ad,es_ad in (("P1","H0"), ("P2","H1")):
        e = k[es_ad]
        es = {(s,x["an"]):x for s,x in e["acik"].items()}
        es.update({(x["s"],x["an"]):x for x in e["sonuclar"]})
        out[ad] = yon(ad,k[ad],an,r["deney"]["yon24"][ad],mumlar,es)
    return out


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dizin", type=Path)
    a=p.parse_args()
    print(json.dumps(rapor(a.dizin),ensure_ascii=False,allow_nan=False,indent=2))
