"""Seyrek işlem yapan stratejilerin geri testi (günlük mumlarla; yalnızca okuma, emir yok).

24 saatlik sık alım satımda komisyon, botların küçük tahmin gücünü yiyor. Burada günler / haftalar boyunca tutan,
kriptoda en çok belgelenmiş iki etki sınanır. Parametreler ÖNCEDEN sabittir (ayar yapılmaz, aşırı uyum olmasın):

  btc_trend      BTC'nin kapanışı 50 günlük ortalamanın üstündeyse BTC tut, altındaysa nakit
  trend_sepeti   kapanışı 50 günlük ortalamasının üstündeki her coine eşit ağırlık, diğerleri nakit
  momentum       haftada bir: son 28 günde en çok yükselen 5 coin, eşit ağırlık; BTC 50 günlük ortalamanın
                 altındaysa tamamen nakit
Kıyas: BTC al-tut, tüm coinler eşit ağırlık al-tut.

Karar t gününün kapanışında verilir, t+1 gününün getirisine uygulanır (geleceği görmez). Her ağırlık değişiminde
alış/satış komisyonu %0,1 düşülür. Coin evreni bugün en çok işlem görenlerden seçilir; geçmişte batan coinler dışarıda kalmasın diye (hayatta kalma
yanlılığı) dönemde yeterli hacimle işlem görüp bugün listede olmayan coinler Binance arşivinden eklenir
(STRATEJI_DELIST). Bugün popüler olan coinlerin seçilmesinden gelen iyimserlik yine de tamamen giderilemez.
"""
import datetime
import math

GUN = 86_400_000
SMA = 50
MOM_GUN, MOM_ADET, MOM_ARALIK = 28, 5, 7
KOMISYON = 0.1  # % / taraf


def _gunluk(veriler):
    """{sembol: {gün_ms: kapanış}} ve ortak gün listesi."""
    kap = {s: {m.t // GUN * GUN: m.c for m in d["1d"]} for s, d in veriler.items() if d.get("1d")}
    gunler = sorted(set().union(*[set(v) for v in kap.values()])) if kap else []
    return kap, gunler


def _sma_ustu(seri, gunler, i, n=SMA):
    """i. günün kapanışı son n günün ortalamasının üstünde mi (veri eksikse None)."""
    if i < n - 1:
        return None
    son = [seri.get(g) for g in gunler[i - n + 1:i + 1]]
    if any(x is None for x in son):
        return None
    return son[-1] > sum(son) / n


SAGLAMLIK_SMA = (50, 100, 200)


def btc_saglamlik(btc_gunluk):
    """BTC trend stratejisinin uzun geçmişte (Binance'te 2017'den beri) farklı ortalamalarla sonucu. Amaç en iyisini
    seçmek değil: sonuç tek bir ayara bağlıysa güvenilmez; 50 / 100 / 200 günün hepsi al-tuttan iyiyse sağlam."""
    kap = {"BTCUSDT": {m.t // GUN * GUN: m.c for m in btc_gunluk}}
    gunler = sorted(kap["BTCUSDT"])
    bas = max(SAGLAMLIK_SMA)
    if len(gunler) < bas + 60:
        return None
    out = {}
    for n in SAGLAMLIK_SMA:
        gunluk, devir = _calistir(kap, gunler, lambda i, n=n: {"BTCUSDT": 1.0} if _sma_ustu(kap["BTCUSDT"], gunler, i, n)
                                  else {}, bas)
        out[f"sma{n}"] = {**_ozet(gunluk, devir), "islem": round(devir / 2)}
    out["btc_tut"] = _ozet(*_calistir(kap, gunler, lambda i: {"BTCUSDT": 1.0}, bas))
    out["donem"] = {"bas": gunler[bas], "bit": gunler[-1]}
    return out


# BTC trend iyileştirme denemeleri (Aralık 2026). Parametreler ÖNCEDEN sabit; her fikir birkaç ayarla denenir.
# Karar kuralı da önceden sabit: bir fikir ancak HER ayarında, geçmişin HER İKİ yarısında, temel kuraldan (50 gün)
# daha yüksek Sharpe ve daha küçük (ya da eşit) en büyük düşüş verirse "daha iyi" sayılır. Canlı sinyal kendiliğinden
# değişmez; sonuç panelde gösterilir.
VOL_GUN, VOL_HEDEFLER, VOL_BANT = 30, (0.4, 0.6, 0.8), 0.2
KADEME_UZUN = (100, 200)


def _vol(seri, gunler, i, n=VOL_GUN):
    """Son n günün günlük getirilerinin yıllık oynaklığı (veri eksikse None)."""
    if i < n:
        return None
    c = [seri.get(g) for g in gunler[i - n:i + 1]]
    if any(x is None for x in c):
        return None
    r = [math.log(b / a) for a, b in zip(c, c[1:])]
    o = sum(r) / n
    return math.sqrt(sum((x - o) ** 2 for x in r) / max(1, n - 1) * 365)


def gelistirme_denemeleri(btc_gunluk, eth_gunluk=None):
    """BTC trend (50 gün) ile üç iyileştirme fikrinin uzun geçmişte karşılaştırması:
    vol    trendde iken pozisyon = min(1, hedef oynaklık / son 30 günün oynaklığı); ağırlık en az 0,2 değişince ayarlanır
    kade   50 günlüğün üstünde yarım, uzun ortalamanın (100 / 200 gün) da üstünde tam pozisyon
    eth    yarısı BTC, yarısı ETH; her biri kendi 50 günlük ortalamasına göre
    Dönüş: {ad: özet + yarılar}, karar ve dönem."""
    kap = {"BTCUSDT": {m.t // GUN * GUN: m.c for m in btc_gunluk}}
    if eth_gunluk:
        kap["ETHUSDT"] = {m.t // GUN * GUN: m.c for m in eth_gunluk}
    gunler = sorted(kap["BTCUSDT"])
    bas = max(KADEME_UZUN) + 1
    if len(gunler) < bas + 400:
        return None
    btc, eth = kap["BTCUSDT"], kap.get("ETHUSDT")

    def trend(i, s="BTCUSDT", n=SMA):
        return bool(_sma_ustu(kap[s], gunler, i, n))

    def vol_f(h):
        w = {"x": 0.0}

        def f(i):
            if not trend(i):
                w["x"] = 0.0
            else:
                v = _vol(btc, gunler, i)
                yeni = min(1.0, h / v) if v else 1.0
                if w["x"] == 0.0 or abs(yeni - w["x"]) >= VOL_BANT:
                    w["x"] = yeni
            return {"BTCUSDT": w["x"]} if w["x"] else {}
        return f

    def kade_f(n):
        return lambda i: ({"BTCUSDT": 0.5 * trend(i) + 0.5 * trend(i, n=n)} if trend(i) or trend(i, n=n) else {})

    def btc_eth(i):
        w = {}
        if trend(i):
            w["BTCUSDT"] = 0.5
        if eth and _sma_ustu(eth, gunler, i):
            w["ETHUSDT"] = 0.5
        return w

    adaylar = {"temel": lambda i: {"BTCUSDT": 1.0} if trend(i) else {}}
    for h in VOL_HEDEFLER:
        adaylar[f"vol{int(h * 100)}"] = vol_f(h)
    for n in KADEME_UZUN:
        adaylar[f"kade{n}"] = kade_f(n)
    if eth:
        adaylar["btc_eth"] = btc_eth
        adaylar["eth_trend"] = lambda i: {"ETHUSDT": 1.0} if _sma_ustu(eth, gunler, i) else {}
    adaylar["btc_tut"] = lambda i: {"BTCUSDT": 1.0}
    yari = gunler[(bas + len(gunler)) // 2]
    out = {}
    for ad, f in adaylar.items():
        gunluk, devir = _calistir(kap, gunler, f, bas)
        o = _ozet(gunluk, devir)
        o["islem"] = round(devir / 2)
        o["yarilar"] = [_ozet([x for x in gunluk if x[0] <= yari], 0), _ozet([x for x in gunluk if x[0] > yari], 0)]
        out[ad] = o
    t = out["temel"]

    def iyi(ad):
        return all(out[ad]["yarilar"][k]["sharpe"] is not None and t["yarilar"][k]["sharpe"] is not None
                   and out[ad]["yarilar"][k]["sharpe"] > t["yarilar"][k]["sharpe"]
                   and out[ad]["yarilar"][k]["en_buyuk_dusus"] >= t["yarilar"][k]["en_buyuk_dusus"] for k in (0, 1))
    fikirler = {"vol": [f"vol{int(h * 100)}" for h in VOL_HEDEFLER], "kade": [f"kade{n}" for n in KADEME_UZUN]}
    if eth:
        fikirler["eth"] = ["btc_eth"]
    out["karar"] = {fk: all(iyi(a) for a in l) for fk, l in fikirler.items()}
    out["donem"] = {"bas": gunler[bas], "yari": yari, "bit": gunler[-1]}
    return out


def canli_karne(kayit, btc_gunluk, kur=None, n=SMA):
    """BTC trend stratejisinin İLERİYE DÖNÜK canlı takibi (geçmişe uydurma yok): kaydın başladığı günden sonra kapanan
    her günü bir kez işler. Gün içinde pozisyon, bir önceki günün kapanışındaki karara göredir; durum değişince
    komisyon (taraf başına %KOMISYON) düşülür. BEKLE günlerinde para dolarda (USDT) bekler sayılır.
    kayit: önceki dönüş değeri ya da None (ilk çalışma: son kapanmış günden başlar). btc_gunluk: kapanmış günlük mumlar.
    kur: USDT/TRY (yalnızca başlangıçta saklanır; TL karşılığı panelde güncel kurla hesaplanır)."""
    m = {x.t // GUN * GUN: x.c for x in btc_gunluk}
    gunler = sorted(m)
    if len(gunler) < n:
        return kayit

    def ici_mi(i):
        son = [m[g] for g in gunler[i - n + 1:i + 1]]
        return son[-1] > sum(son) / n
    k = KOMISYON / 100
    if not kayit or kayit.get("son", 0) < gunler[n - 1]:
        ici = ici_mi(len(gunler) - 1)
        kayit = {"bas": gunler[-1], "son": gunler[-1], "kur_bas": kur, "ici": ici, "islem": int(ici),
                 "deger": 1 - k if ici else 1.0, "tut": 1 - k}
        kayit["gecmis"] = [[gunler[-1], round(kayit["deger"], 6), round(kayit["tut"], 6)]]
        return kayit
    kayit = {**kayit, "gecmis": list(kayit.get("gecmis") or [])}
    for i, g in enumerate(gunler):
        if g <= kayit["son"]:  # kayıt penceredeyse günler kesintisiz: ilk işlenen günün öncesi kayit["son"]
            continue
        r = m[g] / m[gunler[i - 1]] - 1
        if kayit["ici"]:
            kayit["deger"] *= 1 + r
        kayit["tut"] *= 1 + r
        yeni = ici_mi(i)
        if yeni != kayit["ici"]:
            kayit["deger"] *= 1 - k
            kayit["islem"] += 1
        kayit["ici"], kayit["son"] = yeni, g
        kayit["gecmis"].append([g, round(kayit["deger"], 6), round(kayit["tut"], 6)])
    kayit["gecmis"] = kayit["gecmis"][-400:]
    return kayit


# Trend portföyü (Aralık 2026 araştırması, ARASTIRMA.md): paranın yarısı BTC, yarısı ETH için ayrılır; her yarı kendi
# 50 günlük ortalamasına göre AL / TUT ya da BEKLE (dolarda). 680 coinlik (delist dahil) 2017–2026 verisinde, sonuçlara
# bakmadan sabitlenen 17 aday arasında önceden yazılmış kuralların hepsini geçen tek fikir buydu: tek başına BTC
# trendinden yüksek yıllık getiri (iki yarıda da), daha küçük en büyük düşüş ve 1 gün geç işlemde de üstünlük.
PORTFOY = ("BTCUSDT", "ETHUSDT")
PORTFOY_PAY = 0.5


def trend_portfoy(gunlukler, n=SMA):
    """Canlı portföy sinyali. gunlukler: {sembol: kapanmış günlük mumlar}. Dönüş: {"coinler": {sembol: durum ya da
    None}, "agirlik": {sembol: hedef pay (0 / PORTFOY_PAY)}}; durum btc_trend_durumu biçiminde."""
    coinler = {s: (btc_trend_durumu(gunlukler[s], n) if gunlukler.get(s) else None) for s in PORTFOY}
    return {"coinler": coinler,
            "agirlik": {s: PORTFOY_PAY if d and d["ici"] else 0.0 for s, d in coinler.items()}}


def portfoy_karne(kayit, gunlukler, kur=None, n=SMA):
    """Trend portföyünün İLERİYE DÖNÜK canlı takibi (canli_karne gibi; geriye bakmaz). Bir coinin sinyali AL / TUT'a
    dönünce o coine portföy değerinin PORTFOY_PAY kadarı (eldeki nakitle sınırlı) yatırılır, BEKLE'ye dönünce o coin
    tamamen satılır; arada paylar fiyatla birlikte kayar (her gün yeniden dengelenmez, geri testteki gibi). Her alış /
    satışta taraf başına %KOMISYON düşülür. Kıyas için aynı günden: BTC'yi tutmak (tut) ve tek başına BTC trendi (btc).
    gecmis: [[gün, portföy, BTC tut, BTC trend]]."""
    k = KOMISYON / 100
    seriler = {s: {m.t // GUN * GUN: m.c for m in gunlukler.get(s) or []} for s in PORTFOY}
    gunler = sorted(set.intersection(*[set(v) for v in seriler.values()]))
    if len(gunler) < n:
        return kayit

    def ici_mi(s, i):
        son = [seriler[s][g] for g in gunler[i - n + 1:i + 1]]
        return son[-1] > sum(son) / n
    if not kayit or kayit.get("son", 0) < gunler[n - 1]:
        i = len(gunler) - 1
        ici = {s: ici_mi(s, i) for s in PORTFOY}
        pay = {s: PORTFOY_PAY if ici[s] else 0.0 for s in PORTFOY}
        olcek = max(1.0, sum(pay.values()) * (1 + k))  # alış + komisyon eldeki nakdi (1) aşmasın
        pay = {s: v / olcek for s, v in pay.items()}
        maliyet = sum(pay.values()) * k  # komisyon nakitten ödenir: paylar kalan değere göre
        kayit = {"bas": gunler[i], "son": gunler[i], "kur_bas": kur, "ici": ici,
                 "pay": {s: v / (1 - maliyet) for s, v in pay.items()},
                 "islem": sum(map(int, ici.values())), "deger": 1 - maliyet, "tut": 1 - k,
                 "btc": 1 - k if ici["BTCUSDT"] else 1.0}
        kayit["gecmis"] = [[gunler[i], round(kayit["deger"], 6), round(kayit["tut"], 6), round(kayit["btc"], 6)]]
        return kayit
    kayit = {**kayit, "ici": dict(kayit["ici"]), "pay": dict(kayit["pay"]), "gecmis": list(kayit.get("gecmis") or [])}
    for i, g in enumerate(gunler):
        if g <= kayit["son"]:
            continue
        r = {s: seriler[s][g] / seriler[s][gunler[i - 1]] - 1 for s in PORTFOY}
        p = sum(kayit["pay"][s] * r[s] for s in PORTFOY)
        kayit["deger"] *= 1 + p
        kayit["pay"] = {s: kayit["pay"][s] * (1 + r[s]) / (1 + p) for s in PORTFOY}
        kayit["tut"] *= 1 + r["BTCUSDT"]
        if kayit["ici"]["BTCUSDT"]:
            kayit["btc"] *= 1 + r["BTCUSDT"]
        hedef = {s: ici_mi(s, i) for s in PORTFOY}
        for s in sorted(PORTFOY, key=hedef.get):  # önce satışlar: aynı gün alınan coin satılanın nakdini kullanabilsin
            yeni = hedef[s]
            if yeni == kayit["ici"][s]:
                continue
            if yeni:
                nakit = max(0.0, 1 - sum(kayit["pay"].values()))
                tutar = min(PORTFOY_PAY, nakit / (1 + k))  # komisyon da nakitten ödenir
            else:
                tutar = kayit["pay"][s]
            kayit["pay"][s] = tutar if yeni else 0.0
            kayit["deger"] *= 1 - tutar * k
            kayit["pay"] = {x: v / (1 - tutar * k) for x, v in kayit["pay"].items()}
            kayit["islem"] += 1
            kayit["ici"][s] = yeni
            if s == "BTCUSDT":
                kayit["btc"] *= 1 - k
        kayit["son"] = g
        kayit["gecmis"].append([g, round(kayit["deger"], 6), round(kayit["tut"], 6), round(kayit["btc"], 6)])
    kayit["gecmis"] = kayit["gecmis"][-400:]
    return kayit


# Uydu listesi (kullanıcı isteği, Aralık 2026): BTC ve ETH dışındaki büyük coinler, trend payının küçük bir kısmıyla.
# Seçim geleceği görmeden: en az UYDU_YAS gündür işlem gören, son UYDU_HACIM_GUN günün ortalama hacmine göre en büyük
# UYDU_ADET coin; liste UYDU_SECIM_GUN günde bir yenilenir. Her coin kendi 50 günlük ortalamasına göre AL / TUT ya da
# BEKLE, her biri uydu payının 1/UYDU_ADET'i. Geri test (2018–2026, %0,15 maliyet): uydu tek başına yıllık %45,3, en büyük
# düşüş −%59,9, ama son 4 yılda yalnızca %15,7 (BTC + ETH %34,4); trend payının %80'i BTC + ETH, %20'si uydu: yıllık
# %48,0, düşüş −%56,1 (yalnız BTC + ETH: %47,0, −%56,5). Önceden kayıtlı şartları geçmediği için ana portföye girmedi.
UYDU_ADET, UYDU_YAS, UYDU_HACIM_GUN, UYDU_SECIM_GUN, UYDU_PAY = 6, 365, 90, 30, 0.2


def uydu_adaylari(tickerlar, simdi_ms, n=25):
    """Uydu için aday USDT coinleri: stabil / hisse / kaldıraçlı değil, işlem görüyor, BTC ve ETH dışında; 24 saatlik
    hacme göre ilk n (asıl sıralama günlük mumlarla uydu_sec'te)."""
    from botlar.ortak import HISSE_TOKENLARI, STABIL
    out = []
    for t in tickerlar:
        s = t.get("symbol", "")
        taban = s[:-4]
        if (not s.endswith("USDT") or s in PORTFOY or taban in STABIL or taban in HISSE_TOKENLARI
                or taban.endswith(("UP", "DOWN", "BULL", "BEAR", "USD"))):
            continue
        if simdi_ms - int(t.get("closeTime", 0)) > 2 * GUN or float(t.get("lastPrice", 0) or 0) <= 0:
            continue
        out.append((float(t.get("quoteVolume", 0) or 0), s))
    return [s for _, s in sorted(out, reverse=True)[:n]]


def uydu_sec(gunlukler, adet=UYDU_ADET, yas=UYDU_YAS, n=UYDU_HACIM_GUN):
    """{sembol: günlük mumlar} → en az 'yas' günlük geçmişi olanlar arasından son n günün ortalama $ hacmine göre en
    büyük 'adet' coin (BTC ve ETH hariç)."""
    puan = []
    for s, m in gunlukler.items():
        if s in PORTFOY or not m or len(m) < yas:
            continue
        son = m[-n:]
        puan.append((sum(x.qv for x in son) / len(son), s))
    return [s for _, s in sorted(puan, reverse=True)[:adet]]


def sepet_karne(kayit, gunlukler, uyeler, pay, n=SMA, secim_ms=None):
    """Değişen üyeli trend sepetinin İLERİYE DÖNÜK canlı takibi (uydu listesi için). Her üye kendi 50 günlük
    ortalamasının üstüne çıkınca sepet değerinin 'pay' kadarıyla (eldeki nakitle sınırlı) alınır, altına inince ya da
    listeden çıkınca satılır; paylar fiyatla kayar. Taraf başına %KOMISYON. gecmis: [[gün, değer]].
    gunlukler: {sembol: kapanmış günlük mumlar} (üyeler ve elde tutulanlar için)."""
    k = KOMISYON / 100
    seriler = {s: {m.t // GUN * GUN: m.c for m in v} for s, v in gunlukler.items() if v}
    takvim = sorted(set().union(*[set(v) for v in seriler.values()])) if seriler else []
    if not takvim:
        return kayit

    def ici_mi(s, g):
        sr = seriler.get(s)
        if not sr or g not in sr:
            return False
        gun = [x for x in sorted(sr) if x <= g][-n:]
        if len(gun) < n:
            return False
        return sr[g] > sum(sr[x] for x in gun) / n

    def islem(kayit, g, liste):
        """g gününün kapanışındaki kararlar: listede olmayanı ya da trendden düşeni sat, trende gireni al."""
        for s in list(kayit["pay"]):
            if s not in liste or not ici_mi(s, g):
                tutar = kayit["pay"].pop(s)
                kayit["deger"] *= 1 - tutar * k
                kayit["pay"] = {x: v / (1 - tutar * k) for x, v in kayit["pay"].items()}
                kayit["islem"] += 1
        for s in liste:
            if s not in kayit["pay"] and ici_mi(s, g):
                nakit = max(0.0, 1 - sum(kayit["pay"].values()))
                tutar = min(pay, nakit / (1 + k))
                if tutar <= 0:
                    continue
                kayit["deger"] *= 1 - tutar * k
                kayit["pay"] = {x: v / (1 - tutar * k) for x, v in kayit["pay"].items()}
                kayit["pay"][s] = tutar / (1 - tutar * k)
                kayit["islem"] += 1
    if not kayit:
        kayit = {"bas": takvim[-1], "son": takvim[-1], "deger": 1.0, "pay": {}, "islem": 0}
        # Bugün, kapanıştan sonra seçilmiş üyeleri dünkü kapanışta almış gibi gösterme.
        liste = list(uyeler) if not secim_ms or secim_ms <= takvim[-1] + GUN else []
        kayit["uyeler"] = liste
        islem(kayit, takvim[-1], liste)
        kayit["gecmis"] = [[takvim[-1], round(kayit["deger"], 6)]]
        return kayit
    kayit = {**kayit, "pay": dict(kayit["pay"]), "gecmis": list(kayit.get("gecmis") or [])}
    onceki = kayit["son"]
    for g in takvim:
        if g <= kayit["son"]:
            continue
        # Mumu, o kapanıştan önce bilinen üyelerle değerlendir. Yeni seçim geçmişe yazılamaz.
        esik = secim_ms if secim_ms is not None else takvim[-1] + GUN
        liste = list(uyeler) if g + GUN >= esik else list(kayit.get("uyeler", kayit["pay"]))
        if g != onceki + GUN or any(g not in seriler.get(x, {}) for x in set(liste) | set(kayit["pay"])):
            break  # eksik kapanışı ve delisti sıfır getiriyle doldurma
        p, yeni_pay = 0.0, {}
        for s, v in kayit["pay"].items():
            sr = seriler.get(s) or {}
            r = sr[g] / sr[onceki] - 1 if g in sr and onceki in sr else 0.0
            p += v * r
            yeni_pay[s] = v * (1 + r)
        kayit["deger"] *= 1 + p
        kayit["pay"] = {s: v / (1 + p) for s, v in yeni_pay.items()}
        islem(kayit, g, liste)
        kayit["uyeler"] = liste
        kayit["son"] = onceki = g
        kayit["gecmis"].append([g, round(kayit["deger"], 6)])
    kayit["gecmis"] = kayit["gecmis"][-400:]
    return kayit


VOL_ONERI = 0.4  # canlı büyüklük önerisi: vol40 her iki yarıda da temelden iyiydi (Aralık 2026); 'vol' fikri katı
# kuralı tam geçmediği için (vol80 fark yaratmadı) karar kuralını değil, yalnızca öneriyi etkiler


def pozisyon_onerisi(btc_gunluk, hedef=VOL_ONERI, n=VOL_GUN):
    """Oynaklığa göre büyüklük: min(1, hedef / son n günün yıllık oynaklığı). Dönüş: (pay 0-1, oynaklık) ya da None.
    Al/sat kararını değiştirmez; yalnızca strateji için ayrılan paranın ne kadarıyla girileceğini söyler."""
    gunler = [m.t // GUN * GUN for m in btc_gunluk[-(n + 1):]]
    if len(gunler) < n + 1:
        return None
    v = _vol({g: m.c for g, m in zip(gunler, btc_gunluk[-(n + 1):])}, gunler, n, n)
    if not v:
        return None
    return round(min(1.0, hedef / v), 2), round(v, 3)


# Sakin coin izlemesi (arastirma/timesfm/onkayit3.md): Güçlü AL bildiriminde coinin son 30 günlük oynaklığı önceki
# sinyallerin alt üçte birindeyse "sakin" diye etiketlenir. Ön kayıtlı testi geçmedi (doğrulamada umut verici), bu yüzden
# bildirim engellenmez; yalnızca canlı karne tutulur. Başlangıç eşiği: geri testteki 1.222 Güçlü AL'ın %33'lük dilimi.
SAKIN_GUN, SAKIN_DILIM, SAKIN_EN_AZ, SAKIN_BAS_ESIK = 30, 33, 100, 0.0431
SAKIN_HEDEF, SAKIN_STOP, SAKIN_VADE = 10.0, 10.0, 72


def gunluk_oynaklik(mumlar, simdi_ms, n=SAKIN_GUN):
    """Bugünden önceki son n günün günlük log getirilerinin standart sapması (bugünün açık mumu katılmaz) ya da None."""
    bugun = simdi_ms // GUN * GUN
    k = [m.c for m in mumlar if m.t < bugun and m.c > 0][-(n + 1):]
    if len(k) < 21:
        return None
    r = [math.log(b / a) for a, b in zip(k, k[1:])]
    ort = sum(r) / len(r)
    return math.sqrt(sum((x - ort) ** 2 for x in r) / (len(r) - 1))


def sakin_esigi(gecmis):
    """Önceki sinyallerin oynaklıklarının %33'lük dilimi (doğrusal ara değer); az veri varsa başlangıç eşiği."""
    if len(gecmis) < SAKIN_EN_AZ:
        return SAKIN_BAS_ESIK
    x = sorted(gecmis)
    i = (len(x) - 1) * SAKIN_DILIM / 100
    a = int(i)
    return x[a] + (x[min(a + 1, len(x) - 1)] - x[a]) * (i - a)


def sakin_izle(kayitlar, fiyatlar, zaman_sn):
    """Açık izleme kayıtlarını o anki fiyatla günceller: önce +%10 → hedef, önce −%10 → stop, 72 saat → süre."""
    for k in kayitlar:
        if k.get("sonuc"):
            continue
        f = fiyatlar.get(k["s"])
        if zaman_sn - k["t"] >= SAKIN_VADE * 3600:
            f = None  # vade dolmuş: vade sonrasındaki fiyat hedef / stop sayılmaz
        if f:
            k["son_fiyat"] = f
            k["tepe"] = max(k.get("tepe", k["f"]), f)
            k["dip"] = min(k.get("dip", k["f"]), f)
            if f >= k["f"] * (1 + SAKIN_HEDEF / 100):
                k["sonuc"] = "hedef"
            elif f <= k["f"] * (1 - SAKIN_STOP / 100):
                k["sonuc"] = "stop"
        if not k.get("sonuc") and zaman_sn - k["t"] >= SAKIN_VADE * 3600:
            k["sonuc"] = "sure"
        if k.get("sonuc"):
            k["bitis"] = zaman_sn
            k["getiri"] = round((k.get("son_fiyat", k["f"]) / k["f"] - 1) * 100, 2)
    return kayitlar


def sakin_karne(kayitlar):
    """Sakin ve diğer Güçlü AL'lar için: adet, biten, önce hedef / önce stop oranı (%) ve fark (puan)."""
    out = {}
    for ad, grup in (("sakin", [k for k in kayitlar if k.get("sakin")]),
                     ("diger", [k for k in kayitlar if k.get("sakin") is False])):
        biten = [k for k in grup if k.get("sonuc")]
        h = sum(k["sonuc"] == "hedef" for k in biten)
        st = sum(k["sonuc"] == "stop" for k in biten)
        n = len(biten)
        out[ad] = {"adet": len(grup), "biten": n, "hedef": round(h / n * 100, 1) if n else None,
                   "stop": round(st / n * 100, 1) if n else None,
                   "fark": round((h - st) / n * 100, 1) if n else None}
    return out


def btc_trend_durumu(btc_gunluk, n=SMA):
    """Canlı sinyal: son kapanmış günlük mumun kapanışı n günlük ortalamanın üstünde mi.
    Dönüş: {"ici": bool, "kapanis", "ortalama", "fark_yuzde", "gun", "pozisyon", "oynaklik"} ya da None.
    pozisyon: oynaklığa göre önerilen büyüklük (strateji için ayrılan paranın payı, 0-1)."""
    if not btc_gunluk or n < 2 or len(btc_gunluk) < n:
        return None
    son = [m.c for m in btc_gunluk[-n:]]
    if not all(math.isfinite(x) and x > 0 for x in son):
        return None
    ort = math.fsum(son) / n
    po = pozisyon_onerisi(btc_gunluk)
    return {"ici": son[-1] > ort, "kapanis": son[-1], "ortalama": float(f"{ort:.6g}"),
            "fark_yuzde": round((son[-1] / ort - 1) * 100, 2), "gun": btc_gunluk[-1].t,
            "pozisyon": po[0] if po else None, "oynaklik": po[1] if po else None}


def pozisyon_metni(bt):
    """Telegram için büyüklük önerisi satırı (öneri yoksa boş)."""
    if not bt or bt.get("pozisyon") is None:
        return ""
    yuzde = round(bt["pozisyon"] * 100)
    oyn = round(bt["oynaklik"] * 100)
    return (f"\n  Önerilen büyüklük: bu strateji için ayırdığın paranın (sermaye planı önerisi: paranın ana kısmı, ör. "
            f"%80) %{yuzde} kadarı (son 30 günün yıllık oynaklığı "
            f"%{oyn}; oynaklık yükseldikçe daha az). Bağlayıcı değil, öneri: 2018–2026 geri testinde en büyük düşüşü %58'den %47'ye indirdi.")


def _getiri(seri, g0, g1):
    a, b = seri.get(g0), seri.get(g1)
    return b / a - 1 if a and b else None


def _calistir(kap, gunler, agirlik_f, bas):
    """agirlik_f(i) → {sembol: ağırlık} (i. günün kapanışında karar). Dönüş: günlük net getiri listesi ve devir."""
    w, gunluk, devir = {}, [], 0.0
    for i in range(bas, len(gunler) - 1):
        yeni = agirlik_f(i)
        d = sum(abs(yeni.get(s, 0) - w.get(s, 0)) for s in set(yeni) | set(w))
        devir += d
        w = yeni
        r = 0.0
        for s, a in w.items():
            g = _getiri(kap[s], gunler[i], gunler[i + 1])
            r += a * (g if g is not None else 0.0)
        gunluk.append((gunler[i + 1], r - d * KOMISYON / 100))
    return gunluk, devir


def _ozet(gunluk, devir):
    if not gunluk:
        return None
    deger, tepe, dusus = 1.0, 1.0, 0.0
    yillar = {}
    for t, r in gunluk:
        deger *= 1 + r
        tepe = max(tepe, deger)
        dusus = min(dusus, deger / tepe - 1)
        y = str(datetime.datetime.fromtimestamp(t / 1000, datetime.timezone.utc).year)
        yillar[y] = yillar.get(y, 1.0) * (1 + r)
    n = len(gunluk)
    ort = sum(r for _, r in gunluk) / n
    ss = math.sqrt(sum((r - ort) ** 2 for _, r in gunluk) / max(1, n - 1))
    return {"toplam": round((deger - 1) * 100, 1), "yillik": round((deger ** (365 / n) - 1) * 100, 1),
            "en_buyuk_dusus": round(dusus * 100, 1), "sharpe": round(ort / ss * math.sqrt(365), 2) if ss else None,
            "gun": n, "devir": round(devir, 1),
            "yillar": {y: round((v - 1) * 100, 1) for y, v in sorted(yillar.items())}}


def sina(veriler):
    kap, gunler = _gunluk(veriler)
    if "BTCUSDT" not in kap or len(gunler) < SMA + MOM_GUN + 30:
        return None
    btc = kap["BTCUSDT"]
    bas = max(SMA, MOM_GUN)

    def btc_trend(i):
        return {"BTCUSDT": 1.0} if _sma_ustu(btc, gunler, i) else {}

    def trend_sepeti(i):
        ust = [s for s in kap if _sma_ustu(kap[s], gunler, i)]
        tum = [s for s in kap if _sma_ustu(kap[s], gunler, i) is not None]
        return {s: 1 / len(tum) for s in ust} if tum else {}  # nakit payı: trendde olmayanlar

    mom_w = {}

    def momentum(i):
        nonlocal mom_w
        if not _sma_ustu(btc, gunler, i):
            mom_w = {}
            return {}
        if (i - bas) % MOM_ARALIK == 0 or not mom_w:
            g = [(r, s) for s in kap if (r := _getiri(kap[s], gunler[i - MOM_GUN], gunler[i])) is not None]
            mom_w = {s: 1 / MOM_ADET for _, s in sorted(g, reverse=True)[:MOM_ADET]} if len(g) >= MOM_ADET else {}
        return mom_w

    def btc_tut(i):
        return {"BTCUSDT": 1.0}

    def esit_tut(i):
        var = [s for s in kap if kap[s].get(gunler[i])]
        return {s: 1 / len(var) for s in var} if var else {}

    out = {}
    for ad, f in (("btc_trend", btc_trend), ("trend_sepeti", trend_sepeti), ("momentum", momentum),
                  ("btc_tut", btc_tut), ("esit_tut", esit_tut)):
        out[ad] = _ozet(*_calistir(kap, gunler, f, bas))
    out["donem"] = {"bas": gunler[bas], "bit": gunler[-1], "coin": len(kap), "komisyon": KOMISYON}
    return out


def calistir():
    """Günlük veriyi çeker (hacmi en az 5 milyon $ olan en hacimli coinler, ~1000 gün), sınar, veri/strateji.json'a yazar."""
    import json
    import os
    import pathlib
    import time
    from concurrent.futures import ThreadPoolExecutor
    from botlar.ortak import Genel, VeriYok, evren
    from geritest import mumlar_cek
    bas = time.time()
    genel = Genel()
    semboller = evren(genel, 5_000_000, int(os.environ.get("STRATEJI_COIN", 100)))

    def cek(s):
        try:
            return s, {"1d": mumlar_cek(s, "1d", int(os.environ.get("STRATEJI_GUN", 1000)), genel.kesit_ms)}
        except VeriYok:
            return s, None
    with ThreadPoolExecutor(6) as ex:
        veriler = {s: d for s, d in ex.map(cek, semboller) if d and len(d["1d"]) > SMA}
    delist = []
    if int(os.environ.get("STRATEJI_DELIST", 0)):  # hayatta kalma yanlılığı: dönemde işlem görüp bugün listede olmayanlar
        from geritest import delist_coinleri
        gun = int(os.environ.get("STRATEJI_GUN", 1000))
        try:
            for s, _, gunluk in delist_coinleri(genel, (int(time.time() * 1000) // GUN - gun) * GUN, 5_000_000,
                                                int(os.environ.get("STRATEJI_DELIST"))):
                if len(gunluk) > SMA:
                    veriler[s] = {"1d": gunluk}
                    delist.append(s)
        except Exception as e:
            print("Delist coinleri eklenemedi:", str(e)[:200])
    r = sina(veriler) or {}
    if r.get("donem"):
        r["donem"]["delist"] = len(delist)
    try:
        btc_uzun = mumlar_cek("BTCUSDT", "1d", 4000, genel.kesit_ms)
        r["btc_saglamlik"] = btc_saglamlik(btc_uzun)
        try:
            eth_uzun = mumlar_cek("ETHUSDT", "1d", 4000, genel.kesit_ms)
        except VeriYok as e:
            print("ETH uzun geçmişi alınamadı:", e)
            eth_uzun = None
        r["gelistirme"] = gelistirme_denemeleri(btc_uzun, eth_uzun)
    except VeriYok as e:
        print("BTC uzun geçmişi alınamadı:", e)
    r["guncelleme"] = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
    r["sure_sn"] = round(time.time() - bas)
    yol = pathlib.Path("veri") / "strateji.json"
    yol.parent.mkdir(exist_ok=True)
    yol.write_text(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    calistir()
