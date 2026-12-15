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


def yon_yolu(x, mumlar, an):
    """Karar sonrasındaki ilk 25 kapanışı saat sırasına göre koru. Bir boşlukta ileri atlama."""
    t = x["an"]
    fiyat = list(x.get("yol", ()))
    if x.get("celiski"):
        return fiyat, True
    n = min(25, max(0, int((an-t)//SAAT)))
    if len(fiyat) > n:
        return fiyat, True
    for i in range(n):
        m = mumlar.get(t+(i+1)*SAAT)
        gecerli = m and m.t == (t+i*SAAT)*1000 and pozitif(m.c)
        if i < len(fiyat):
            if gecerli and m.c != fiyat[i]:
                return fiyat, True  # Önceden doğrulanmış bir kapanışı yeniden yazma.
        elif gecerli:
            fiyat.append(m.c)
        else:
            break
    return fiyat, False


def yon_izle(x, mumlar, an):
    """Sinyal +24 saat yönü ve +1'den +25'e masraflı işlem ayrı ölçülür. Ara tepe sayılmaz."""
    bit = x["an"] + 25*SAAT
    if an < bit:
        return None
    yol, celiski = yon_yolu(x, mumlar, an)
    if celiski or len(yol) != 25 or not all(map(pozitif, yol)):
        return None
    giris, kapanis, cikis = yol[0], yol[23], yol[24]
    yukari = kapanis > x["karar_fiyat"]
    getiri = net(giris, cikis)
    return {**x, "yol": yol, "giris": giris, "fiyat24": kapanis, "son": bit, "cikis": cikis,
            "yukari": yukari, "karli": getiri > 0, "net": round(getiri, 7), "dogru": yukari and getiri > 0}


def yon_ozet_satiri(s, x):
    """Karar, gecikmeli alış ve iki son fiyatı ayrı tut. Bütün yol yalnız ayrıntı içindir."""
    alan = ("an", "karar_fiyat", "tespit", "egitim", "yol", "celiski", "giris", "fiyat24", "son",
            "cikis", "yukari", "karli", "net", "dogru")
    return dict(s=s, bitis=x["an"]+25*SAAT, **{k: x[k] for k in alan if k in x})


def gun_getirileri(sonuclar):
    """Tüm girişlere ve her UTC giriş gününe eşit ağırlık veren iki ayrı ölçüm."""
    gunler = {}
    for x in sonuclar:
        gunler.setdefault((x["an"] + SAAT) // GUN, []).append(x["net"])
    return {gun: statistics.mean(r) for gun, r in gunler.items()}


ERKEN_BAKIS, ERKEN_TEKRAR, ERKEN_TOHUM = (50, 75), 10000, 20261215


def erken_durma(d, saat):
    """ERKEN_DURMA.md: N1 / N2 ileri testinde yalnız başarısızlık için ara bakış (50 ve 75 işlem).
    Eşit ağırlıklı giriş günü netinin hafta bloklu önyüklemeli tek taraflı %95 üst sınırı < 0 ise bırakılır."""
    import random
    e = d.setdefault("erken", {"bakislar": [], "karar": "suruyor"})
    n = len(d["sonuclar"])
    for esik in ERKEN_BAKIS:
        if n < esik or any(b["esik"] == esik for b in e["bakislar"]) or e["karar"] == "birakildi":
            continue
        gunler = gun_getirileri(d["sonuclar"])
        haftalar = {}
        for gun, r in gunler.items():
            haftalar.setdefault((gun + 3) // 7, []).append(r)
        hafta = list(haftalar.values())
        bakis = {"esik": esik, "n": n, "zaman": saat, "gun": len(gunler), "hafta": len(hafta),
                 "gun_ort": round(statistics.mean(gunler.values()), 4)}
        if len(hafta) >= 3:
            rnd = random.Random(ERKEN_TOHUM)
            ort = sorted(sum(sum(h) for h in o) / sum(len(h) for h in o)
                         for o in ([rnd.choice(hafta) for _ in hafta] for _ in range(ERKEN_TEKRAR)))
            bakis["ust"] = round(ort[int(.95 * ERKEN_TEKRAR) - 1], 4)
            if bakis["ust"] < 0:
                e["karar"] = "birakildi"
        e["bakislar"].append(bakis)
    return e


def deney_ozeti(d, saat):
    biten = d["sonuclar"]
    r = [x["net"] for x in biten]
    gunler = gun_getirileri(biten)
    return dict(bas=d["bas"], gun=(saat-d["bas"])//GUN if d["bas"] is not None else 0, n=len(r),
                acik=len(d["acik"]), eksik=d["eksik"], ort=round(statistics.mean(r), 4) if r else None,
                ortanca=round(statistics.median(r), 4) if r else None, karli=sum(x > 0 for x in r),
                giris_gun=len(gunler), gun_ort=round(statistics.mean(gunler.values()), 4) if r else None,
                gozlenen_saat=d.get("gozlenen_saat", 0))


def deney(hafiza, genel, simdi, puanlar, esik, egitim=None, gozlem=None):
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
                    a["tespit"] = int(simdi)
                    if egitim:
                        a["egitim"] = egitim
                    adaylar[s] = a
            except VeriYok:
                continue
    ozet = {}
    yon24 = {}
    ek = ("R1", "N1") if gozlem is not None or "N1" in defter else ()
    if (gozlem and "N2" in gozlem) or "N2" in defter:
        ek += ("N2",)  # N2 gölge modeli (N2_ONKAYIT.md): yalnız ölçülür
    for ad in ("H0", "H1", "P1", "P2") + ek:
        yon = ad in ("P1", "P2", "R1", "N1", "N2")
        etkin = (gozlem is not None and ad in gozlem) if ad in ek else olcum
        grup = (gozlem or {}).get(ad, {}) if ad in ek else adaylar
        vade = 24 * SAAT if yon else VADE
        d = defter.setdefault(ad, {"bas": None, "acik": {}, "sonuclar": [], "eksik": 0, "son": 0})
        if d["bas"] is None and etkin:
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
            if yon:
                x["yol"], celiski = yon_yolu(x, m, saat)
                if celiski:
                    x["celiski"] = True
                sonuc = yon_izle(x, {}, saat)
            else:
                sonuc = izle(x, m, saat)
            if sonuc:
                d["sonuclar"].append({**sonuc, "s": s, "sonuc_tespit": int(simdi)})
            elif saat > x["an"] + SAAT + vade + 7 * GUN:
                d["eksik"] += 1
                d.setdefault("eksikler", []).append({"s": s, **x})
                del d["eksikler"][:-500]
            else:
                continue
            del acik[s]
            kapanan.add(s)
        if saat > d["son"] and etkin:
            d["gozlenen_saat"] = d.get("gozlenen_saat", 0) + 1
            for s, x in grup.items():
                if s not in acik and s not in kapanan and (ad not in ("H1", "P2") or x["h1"]):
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
            izlenen = [yon_ozet_satiri(s, x) for s, x in bekleyen[:6]]
            son = [yon_ozet_satiri(x["s"], x) for x in sorted(d["sonuclar"], key=lambda x: -x["son"])[:6]]
            z["karli"] = sum(x.get("karli", x["net"] > 0) for x in d["sonuclar"])
            if ad in ("N1", "N2"):
                z["erken"] = erken_durma(d, saat)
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


def hafiza_kontrol(h, onceki=None):
    """Kısmi veya hatalı dosyayı sıfırlamak yerine yayını durdur."""
    for ad, tip in {"KARNE": list, "ISLEM": dict, "ISLEM_GECMIS": list, "ONCEKI": dict, "BOTKARNE": dict}.items():
        if not isinstance(h.get(ad), tip):
            raise RuntimeError(f"hafiza.json içinde {ad} eksik veya bozuk. Önceki veri korunuyor.")
    if "RADAR2" in h and not isinstance(h["RADAR2"], dict):
        raise RuntimeError("CoinRadar hafızası bozuk. Önceki veri korunuyor.")

    if not onceki or not isinstance(onceki.get("radar"), dict) or onceki["radar"].get("surum") != 2:
        return  # İlk geçişte defter yoktur.
    try:
        o, k = onceki["radar"], h["RADAR2"]
        # JSON geçerli kalırken bir listenin silinmesi de gerçek bir kayıptır.
        acik = onceki["islemler"]["acik"]
        if len(acik) != len(h["ISLEM"]) or {x["sembol"]: x for x in acik} != h["ISLEM"]:
            raise ValueError("Açık kâğıt işlemler değişmiş.")
        if onceki["islemler"]["son"] != list(reversed(h["ISLEM_GECMIS"][-40:])):
            raise ValueError("Kapalı kâğıt işlemler değişmiş.")
        if o.get("karne"):
            a, b = k["M1"], o["karne"]
            if (a["bas"] != b["bas"] or a["son"] != b["son"] or len(a["biten"]) != b["adet"]
                    or a["biten"][-6:] != b["sonuclar"] or not 0 <= a["nakit"] < math.inf
                    or set(a["hedef"]) != set(PARITELER) or set(a["acik"])-set(PARITELER)):
                raise ValueError("Günlük defter değişmiş.")
            for s in PARITELER:
                v = o["coin"][s].get("pozisyon")
                z = a["acik"].get(s)
                if bool(v) != bool(z) or z and (not pozitif(z["adet"]) or z["giris"] != v["giris"]):
                    raise ValueError("Günlük pozisyon değişmiş.")
        for grup in ("kurallar", "yon24"):
            for ad, z in o["deney"].get(grup, {}).items():
                d = k["ileri"][ad]
                if (not isinstance(d["acik"],dict) or not isinstance(d["sonuclar"],list)
                        or len(d["acik"]) != z["acik"] or len(d["sonuclar"]) != z["n"]
                        or d["bas"] != z["bas"] or d["eksik"] != z["eksik"]):
                    raise ValueError(f"{ad} sayımları tutarsız.")
                for x in d["acik"].values():
                    if not pozitif(x["an"]) or x["an"] % SAAT or not pozitif(x["karar_fiyat"]):
                        raise ValueError("Açık gözlem zamanı veya fiyatı geçersiz.")
                    yol = x.get("yol", [])
                    if not isinstance(yol, list) or len(yol)>25 or not all(map(pozitif,yol)):
                        raise ValueError("Açık gözlemde kapanış yolu geçersiz.")
                for y in z.get("izlenen", []):
                    x = d["acik"][y["s"]]
                    if y["an"] != x["an"] or y.get("yol") != x.get("yol"):
                        raise ValueError("Yayınlanan ve saklanan fiyat yolları farklı.")
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as hata:
        raise RuntimeError("Kâğıt defterleri son özetle uyuşmuyor. Önceki veri korunuyor.") from hata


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
