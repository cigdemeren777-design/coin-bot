"""CoinRadar. Spot için iki ayrı kâğıt defteri, emir gönderen kod içermez.

Zamanlar UTC kapanış anı, saniye. Mum.t UTC açılış anı, milisaniye.
Günlük M1 kararı bir sonraki kapanışta uygulanır. Deney defterleri asla alım kararı vermez.
"""
import datetime as dt
import math
import statistics

from .ortak import KisaGecmis, VeriYok, atr_seri, stopa_degdi

PARITELER = ("BTCUSDT", "ETHUSDT")
SAAT = 3600
GUN = 24 * SAAT
GIDER = .0015
VADE = 72 * SAAT
SURE_ASIMI = 48 * SAAT


def pozitif(x):
    return type(x) in (int, float) and math.isfinite(x) and x > 0


def net(giris, cikis, gider=GIDER):
    return (cikis / giris * (1 - gider) / (1 + gider) - 1) * 100


def son_seri(mum, kapanis, adim, adet):
    """Son kapanan mum dahil kesintisiz kuyruğu getir. Açık, gelecek ve bozuk mumu alma."""
    son = kapanis * 1000
    fark = adim * 1000
    sonuc = []
    for m in reversed(mum or []):
        if m.t >= son and not sonuc:
            continue
        if (m.t + fark != son or not all(pozitif(z) for z in (m.c, m.o, m.l, m.h))
                or not m.l <= min(m.o, m.c) <= max(m.o, m.c) <= m.h
                or not math.isfinite(m.qv) or m.qv < 0):
            break
        sonuc.append(m)
        son -= fark
        if len(sonuc) == adet:
            break
    return sonuc[::-1]


def ohlc(m, adim):
    return [[x.t // 1000 + adim, x.o, x.h, x.l, x.c, round(x.qv)] for x in m]


def fiyat_grafigi(v, simdi):
    """Sadece aynı taramanın önbelleğinden, en fazla 240 gün ve 168 saat."""
    out = {}
    for tur, adim, adet in (("1d", GUN, 240), ("1h", SAAT, 168)):
        try:
            seri = v.mumlar(tur)
        except KisaGecmis as e:
            # Yalnızca çizim için. Botlar ve kâğıt defterleri VeriYok almaya devam eder.
            seri = e.mumlar
        except VeriYok:
            continue
        m = son_seri(seri, int(simdi // adim) * adim, adim, adet)
        if m:
            out[tur] = ohlc(m, adim)
    return out


def gunluk_karar(mum, kapanis):
    m = son_seri(mum, kapanis, GUN, 200)
    if len(m) < 51:
        return None
    f = [x.c for x in m]
    ort = math.fsum(f[-50:]) / 50
    # Bir sonraki kapanış P için P > (son 49 kapanış + P) / 50.
    esik = math.fsum(f[-49:]) / 49
    once = f[-2] > math.fsum(f[-51:-1]) / 50
    ici = f[-1] > ort
    durum = ("tut" if once else "giris") if ici else ("cikis" if once else "bekle")
    return {"durum": durum, "ici": ici, "kapanis": f[-1], "sma": ort, "esik": esik,
            "kapanis_sn": kapanis, "sonraki_sn": kapanis + GUN, "gun": len(m)}


def uygula(k, zaman, fiyatlar, hedef):
    """Sadece önceden kaydedilmiş hedefi uygula. İki varlık için ortak nakit."""
    acik = k["acik"]
    for s in PARITELER:
        if s not in acik or hedef[s]:
            continue
        eski = acik.pop(s)
        fiyat = fiyatlar[s]
        k["nakit"] += eski["adet"] * fiyat * (1 - GIDER)
        k["biten"].append(dict(s=s, bas=eski["bas"], son=zaman, giris=eski["giris"],
                                cikis=fiyat, net=round(net(eski["giris"], fiyat), 5)))
    deger = k["nakit"] + sum(x["adet"]*fiyatlar[s] for s, x in acik.items())
    yeni = [s for s in PARITELER if s not in acik and hedef[s]]
    if yeni:
        butce = min(.5*deger, k["nakit"]/len(yeni))
        for s in yeni:
            if butce > 1e-14:
                acik[s] = {"bas": zaman, "giris": fiyatlar[s], "adet": butce/(1+GIDER)/fiyatlar[s]}
                k["nakit"] -= butce
    k["nakit"] = max(0., k["nakit"])
    del k["biten"][:-1000]


def trend_defteri(k, gunluk, sinyaller, zaman):
    if not k:
        k.update(bas=zaman, son=zaman-GUN, nakit=1., acik={}, biten=[], hedef={}, atlanan=0)
    if k["son"] > zaman:
        return None
    if k["son"] < zaman:
        eski = k["son"]
        # Aradaki kayıp taramalar için geriye dönük sinyal oluşturma.
        if k["hedef"]:
            doldur = eski + GUN
            fiyatlar = {s: next((m.c for m in gunluk[s] if m.t == eski * 1000), None) for s in PARITELER}
            if not all(pozitif(x) for x in fiyatlar.values()):
                return None
            uygula(k, doldur, fiyatlar, k["hedef"])
        k["atlanan"] += max(0, (zaman-eski)//GUN - 1)
        k["hedef"] = {s: x["ici"] for s, x in sinyaller.items()}
        k["son"] = zaman
    # Portföy, kapanışta tüm varlıkların satış masrafı da düşülerek değerlenir.
    deger = k["nakit"]
    for s, x in k["acik"].items():
        f = sinyaller[s]["kapanis"]
        deger += x["adet"] * f * (1 - GIDER)
        sinyaller[s]["pozisyon"] = dict(giris=x["giris"], bas=x["bas"], net=round(net(x["giris"], f), 5))
    for s, x in sinyaller.items():
        x["plan"] = ("giris" if k["hedef"][s] else "cikis") if (s in k["acik"]) != k["hedef"][s] else None
    return dict(bas=k["bas"], son=k["son"], atlanan=k["atlanan"], net=round((deger-1)*100, 5),
                nakit=round(100*k["nakit"]/deger, 4), adet=len(k["biten"]), sonuclar=k["biten"][-6:])


def gunluk(hafiza, gunlukler, simdi):
    zaman = int(simdi // GUN) * GUN
    sinyal = {s: gunluk_karar(gunlukler.get(s), zaman) for s in PARITELER}
    karne = None
    if all(sinyal.values()):
        karne = trend_defteri(hafiza.setdefault("M1", {}), gunlukler, sinyal, zaman)
    return {"surum": 2, "gider": GIDER, "zaman": zaman, "gecerli": karne is not None, "coin": sinyal,
            "karne": karne, "kisa_al": False}


def guncel_mi(geritest, zaman):
    try:
        t = dt.datetime.fromisoformat(geritest["guncelleme"])
        return t.utcoffset() is not None and 0 <= zaman - t.timestamp() <= SURE_ASIMI
    except (TypeError, ValueError, KeyError, OverflowError):
        return False


def aday(m, gunler, an, skor, esik):
    """H0 ve H1. Komşu 24 saat ile karşılaştırırken sinyal saati dışarıda."""
    if not pozitif(esik) or not pozitif(skor) or skor < esik:
        return None
    seri = son_seri(m, an, SAAT, 169)
    gunler = son_seri(gunler, an//GUN*GUN, GUN, 400)
    if len(seri) < 169 or len(gunler) < 50:
        return None
    son = seri[-1]
    a = seri[-24:]
    if sum(x.qv for x in a) < 5e6 or (max(x.h for x in a) - min(x.l for x in a)) / son.c > .25:
        return None
    atr = atr_seri(gunler)[-1]
    if not pozitif(atr):
        return None
    once = seri[-25:-1]
    dip = min(x.l for x in once)
    donus = son.l < dip < son.c and son.qv > sum(x.qv for x in once)/24
    return {"an": an, "risk": min(3 * atr / son.c, .1), "skor": skor, "esik": esik, "h1": donus, "karar_fiyat": son.c}


def izle(x, mumlar, an):
    """Sinyalden bir saat sonraki kapanışta gir. Yol eksikse daha sonraki fiyata atlama."""
    bas = x["an"] + SAAT
    bit = bas + VADE
    if an < bas:
        return None
    if "giris" not in x:
        m = mumlar.get(bas)
        if not m or not pozitif(m.c):
            return None
        x.update(giris=m.c, stop=m.c*(1-x["risk"]), son=bas)
    for t in range(x["son"] + SAAT, min(an, bit) + 1, SAAT):
        m = mumlar.get(t)
        if not m or not all(pozitif(y) for y in (m.l, m.c, m.o)):
            return None
        x["son"] = t
        stop = stopa_degdi(m.l, x["stop"])
        if stop or t == bit:
            fiyat = min(m.o, x["stop"]) if stop else m.c
            return {**x, "neden": "stop" if stop else "sure", "cikis": fiyat,
                    "net": round(net(x["giris"], fiyat), 5)}
    return None


def yon_izle(x, mumlar, an):
    """Sinyal +24 saat yönü ve +1'den +25'e masraflı işlem ayrı ölçülür. Ara tepe sayılmaz."""
    t = x["an"]
    bit = t + 25 * SAAT
    if an < bit:
        return None
    # Eksik yol varsa bekle. Eski fiyattan veya tarama anından doldurma.
    for i in range(1, 26):
        m = mumlar.get(t + i*SAAT)
        if not m or not pozitif(m.c):
            return None
    giris = mumlar[t + SAAT].c
    kapanis = mumlar[t + 24*SAAT].c
    cikis = mumlar[bit].c
    yukari = kapanis > x["karar_fiyat"]
    getiri = net(giris, cikis)
    return {**x, "giris": giris, "fiyat24": kapanis, "son": bit, "cikis": cikis, "yukari": yukari,
            "net": round(getiri, 7), "dogru": yukari and getiri > 0}


def gun_getirileri(sonuclar):
    """Tüm girişlere ve her UTC giriş gününe eşit ağırlık veren iki ayrı ölçüm."""
    gunler = {}
    for x in sonuclar:
        gunler.setdefault((x["an"] + SAAT) // GUN, []).append(x["net"])
    return {gun: statistics.mean(r) for gun, r in gunler.items()}


def deney_ozeti(d, saat):
    biten = d["sonuclar"]
    r = [x["net"] for x in biten]
    gunler = gun_getirileri(biten)
    return dict(bas=d["bas"], gun=(saat-d["bas"])//GUN if d["bas"] is not None else 0, n=len(r),
                acik=len(d["acik"]), eksik=d["eksik"], ort=round(statistics.mean(r), 4) if r else None,
                ortanca=round(statistics.median(r), 4) if r else None, karli=sum(x > 0 for x in r),
                giris_gun=len(gunler), gun_ort=round(statistics.mean(gunler.values()), 4) if r else None,
                gozlenen_saat=d.get("gozlenen_saat", 0))


def deney(hafiza, genel, simdi, puanlar, esik):
    """H0/H1 72 saatlik stoplu kuralı, P1/P2 ise 24 saatlik yönü izler. Alarm üretmez."""
    saat = int(simdi // SAAT)*SAAT
    defter = hafiza.setdefault("ileri", {})
    kaynak = {}
    adaylar = {}
    olcum = pozitif(esik) and any(type(x) in (float, int) and math.isfinite(x) for x in puanlar.values())
    if olcum:
        for s, puan in puanlar.items():
            if not pozitif(puan) or puan < esik:
                continue
            try:
                v = genel.veri(s)
                kaynak[s] = v.mumlar("1h")
                a = aday(kaynak[s], v.mumlar("1d"), saat, puan, esik)
                if a:
                    adaylar[s] = a
            except VeriYok:
                continue
    ozet = {}
    yon24 = {}
    for ad in ("H0", "H1", "P1", "P2"):
        yon = ad in ("P1", "P2")
        vade = 24 * SAAT if yon else VADE
        d = defter.setdefault(ad, {"bas": None, "acik": {}, "sonuclar": [], "eksik": 0, "son": 0})
        if d["bas"] is None and olcum:
            d["bas"] = saat
        acik = d["acik"]
        kapanan = set()
        for s, x in list(acik.items()):
            try:
                if s not in kaynak:
                    kaynak[s] = genel.veri(s).mumlar("1h")
                m = {y.t//1000 + SAAT: y for y in kaynak[s] if y.t % (SAAT*1000) == 0}
            except VeriYok:
                m = {}
                kaynak[s] = []
            sonuc = yon_izle(x, m, saat) if yon else izle(x, m, saat)
            if sonuc:
                d["sonuclar"].append({**sonuc, "s": s})
            elif saat > x["an"] + SAAT + vade + 7 * GUN:
                d["eksik"] += 1
                d.setdefault("eksikler", []).append({"s": s, **x})
                del d["eksikler"][:-500]
            else:
                continue
            del acik[s]
            kapanan.add(s)
        if saat > d["son"] and olcum:
            d["gozlenen_saat"] = d.get("gozlenen_saat", 0) + 1
            for s, x in adaylar.items():
                if s not in acik and s not in kapanan and (ad in ("H0", "P1") or x["h1"]):
                    acik[s] = dict(x)
            d["son"] = saat
        if len(d["sonuclar"]) > 5000:
            d["arsiv_disinda"] = d.get("arsiv_disinda", 0) + len(d["sonuclar"]) - 5000
            del d["sonuclar"][:-5000]
        z = deney_ozeti(d, saat)
        if yon:
            # Zamanı dolmuş ama yolu bilinmeyen kayıtlar başarı paydasından düşmez.
            eksik = d["eksik"] + sum(x["an"] + 25*SAAT <= saat for x in acik.values())
            toplam = z["n"] + eksik
            dogru = sum(x["dogru"] for x in d["sonuclar"])
            bekleyen = sorted(acik.items(), key=lambda p: (-p[1]["an"], p[0]))
            izlenen = [dict(s=s, an=x["an"], bitis=x["an"]+25*SAAT)
                       for s, x in bekleyen[:6]]
            son = [dict(s=x["s"], an=x["an"], son=x["son"], yukari=x["yukari"],
                        net=x["net"], dogru=x["dogru"]) for x in
                   sorted(d["sonuclar"], key=lambda x: -x["son"])[:6]]
            yon24[ad] = dict(**z, izlenen=izlenen, son=son, yukari=sum(x["yukari"] for x in d["sonuclar"]), dogru=dogru,
                             belirsiz=eksik, toplam=toplam, isabet=round(100*dogru/toplam, 2) if toplam else None)
        else:
            ozet[ad] = z
    return {"aktif": olcum, "kurallar": ozet, "yon24": yon24, "otomatik_terfi": False}


def sayi(x, yedek=0.):
    try:
        f = float(x)
        return f if math.isfinite(f) else yedek
    except (TypeError, ValueError, OverflowError):
        return yedek


def kural_gecerli(k):
    """Eski ya da yarım kalmış JSON, skor ve eşik karışımına dönüşmesin."""
    if not isinstance(k, dict) or not isinstance(k.get("al"), dict) or not isinstance(k.get("kesin"), dict):
        return False
    if any(k.get(t) is not None and not isinstance(k[t], dict)
           for t in ("agirlik", "rejim", "ortak", "islem", "bildirim", "radar")):
        return False
    sec = k["al"].get("secilen")
    if sec not in ("esit", "agirlikli", "rejimli", "ortak") or not k["kesin"].get("secilen"):
        return False
    if sec != "esit" and not pozitif(k["al"].get("esik")):
        return False
    if sec == "rejimli" and not k.get("rejim") or sec == "ortak" and not k.get("ortak"):
        return False
    try:
        ag = [k.get("agirlik") or {}, (k.get("ortak") or {}).get("agirlik") or {}]
        ag.extend(((k.get("rejim") or {}).get("agirlik") or {}).values())
        return all(isinstance(w, dict) and all(isinstance(v, dict) and
                   all(type(y) in (float, int) and math.isfinite(y) for y in v.values()) for v in w.values()) for w in ag)
    except (TypeError, AttributeError):
        return False


def deney_esigi(k):
    if not kural_gecerli(k) or not k.get("agirlik"):
        return None
    # Yeni raporda H0 her zaman aynı ağırlıklı aileden gelir. Eski sürümde yalnız aynı aile kabul edilir.
    if "radar" in k:
        a = k["radar"] or {}
        al, ust = a.get("al"), a.get("esik")
    elif k["al"].get("secilen") == "agirlikli":
        al, ust = k["al"].get("esik"), (k.get("bildirim") or {}).get("esik")
    else:
        return None
    return ust if pozitif(al) and pozitif(ust) and ust >= al else None


def hafiza_kontrol(h):
    """Kısmi veya hatalı dosyayı sıfırlamak yerine yayını durdur."""
    for ad, tip in {"KARNE": list, "ISLEM": dict, "ISLEM_GECMIS": list, "ONCEKI": dict, "BOTKARNE": dict}.items():
        if not isinstance(h.get(ad), tip):
            raise RuntimeError(f"hafiza.json içinde {ad} eksik veya bozuk. Önceki veri korunuyor.")
    if "RADAR2" in h and not isinstance(h["RADAR2"], dict):
        raise RuntimeError("CoinRadar hafızası bozuk. Önceki veri korunuyor.")


def vade_okuyucu(genel, simdi):
    """Tarama gecikince vade anı veya öncesindeki son 15 dk kapanışı. Sonraki fiyatı kullanma."""
    onbellek = {}

    def oku(s, vade):
        if vade > simdi or simdi - vade > 75*SAAT:
            return None
        if s not in onbellek:
            try:
                m = genel.veri(s).mumlar("15m")
                onbellek[s] = {x.t//1000 + 900: x.c for x in m if pozitif(x.c) and x.t % 900_000 == 0}
            except VeriYok:
                onbellek[s] = {}
        t = int(vade//900)*900
        f = onbellek[s].get(t)
        return (f, t) if f else None
    return oku
