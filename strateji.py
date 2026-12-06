"""Seyrek işlem yapan stratejilerin geri testi (günlük mumlarla; yalnızca okuma, emir yok).

24 saatlik sık alım satımda komisyon, botların küçük tahmin gücünü yiyor. Burada günler / haftalar boyunca tutan,
kriptoda en çok belgelenmiş iki etki sınanır. Parametreler ÖNCEDEN sabittir (ayar yapılmaz, aşırı uyum olmasın):

  btc_trend      BTC'nin kapanışı 50 günlük ortalamanın üstündeyse BTC tut, altındaysa nakit
  trend_sepeti   kapanışı 50 günlük ortalamasının üstündeki her coine eşit ağırlık, diğerleri nakit
  momentum       haftada bir: son 28 günde en çok yükselen 5 coin, eşit ağırlık; BTC 50 günlük ortalamanın
                 altındaysa tamamen nakit
Kıyas: BTC al-tut, tüm coinler eşit ağırlık al-tut.

Karar t gününün kapanışında verilir, t+1 gününün getirisine uygulanır (geleceği görmez). Her ağırlık değişiminde
alış/satış komisyonu %0,1 düşülür. Uyarı: coin evreni BUGÜN en çok işlem görenlerden seçildiği için geçmişte batan
coinler dışarıda kalır (hayatta kalma yanlılığı); sonuçlar gerçekte olacağından iyimser olabilir.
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


def btc_trend_durumu(btc_gunluk, n=SMA):
    """Canlı sinyal: son kapanmış günlük mumun kapanışı n günlük ortalamanın üstünde mi.
    Dönüş: {"ici": bool, "kapanis", "ortalama", "fark_yuzde", "gun"} ya da None."""
    if len(btc_gunluk) < n:
        return None
    son = [m.c for m in btc_gunluk[-n:]]
    ort = sum(son) / n
    return {"ici": son[-1] > ort, "kapanis": son[-1], "ortalama": round(ort, 2),
            "fark_yuzde": round((son[-1] / ort - 1) * 100, 2), "gun": btc_gunluk[-1].t}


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
    semboller = evren(Genel(), 5_000_000, int(os.environ.get("STRATEJI_COIN", 100)))

    def cek(s):
        try:
            return s, {"1d": mumlar_cek(s, "1d", int(os.environ.get("STRATEJI_GUN", 1000)))}
        except VeriYok:
            return s, None
    with ThreadPoolExecutor(6) as ex:
        veriler = {s: d for s, d in ex.map(cek, semboller) if d and len(d["1d"]) > SMA}
    r = sina(veriler) or {}
    try:
        r["btc_saglamlik"] = btc_saglamlik(mumlar_cek("BTCUSDT", "1d", 4000))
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
