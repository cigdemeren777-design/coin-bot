"""Ön kayıt: arastirma/patlama_onkayit.md (B). Binance "yeni listeleme" duyurularından sonra, duyuru anında zaten
spotta işlem gören coinlerin fiyatı ne yaptı? GitHub Actions'ta çalışır (yalnızca herkese açık veri, yalnız okuma).
  python arastirma/katalizor.py --cikti katalizor.json"""
import argparse
import json
import re
import statistics
import sys
import time
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from botlar.ortak import binance, json_getir  # noqa: E402

DUYURU = ("https://www.binance.com/bapi/composite/v1/public/cms/article/list/query"
          "?type=1&catalogId={}&pageNo={}&pageSize=50")
DK = 60_000
GECIKMELER = (1, 5, 15, 60)


def duyurular(katalog=48, en_fazla_sayfa=80):
    out, gorulen = [], set()
    for p in range(1, en_fazla_sayfa + 1):
        try:
            d = json_getir(DUYURU.format(katalog, p), deneme=3)
        except Exception as e:
            print("sayfa", p, "alınamadı:", str(e)[:120], flush=True)
            break
        yeni = 0
        for kat in (d.get("data") or {}).get("catalogs") or []:
            for a in kat.get("articles") or []:
                k = str(a.get("id") or a.get("code"))
                if k in gorulen:
                    continue
                gorulen.add(k)
                out.append({"id": k, "baslik": a.get("title") or "", "t": int(a.get("releaseDate") or 0)})
                yeni += 1
        if not yeni:
            break
        time.sleep(0.4)
    return out


def tur_ve_semboller(baslik):
    b = baslik
    if re.search(r"futures will launch|perpetual contract", b, re.I):
        tur = "F"
    elif re.search(r"will list|alpha|hodler|launchpool|megadrop|pre-market", b, re.I):
        tur = "S"  # yeni coin (çoğu duyuru anında spotta yok; varsa yine ölçülür)
    elif re.search(r"will add|margin|earn|convert|buy crypto|copy trading|trading bots|vip loan", b, re.I):
        tur = "M"
    else:
        tur = "D"
    sem = set(re.findall(r"\b([A-Z0-9]{2,15})USDT\b", b))
    sem |= {x for x in re.findall(r"\(([A-Z0-9]{2,15})\)", b)}
    sem -= {"USDT", "USDC", "BTC", "ETH", "BNB", "FDUSD", "TRY", "EUR", "USD", "BUSD"}
    sem = {re.sub(r"^1000+", "1000", s) for s in sem}
    return tur, sorted(sem)


def mumlar(sembol, aralik, bas, adet):
    return binance(f"/api/v3/klines?symbol={sembol}&interval={aralik}&startTime={bas}&limit={adet}")


def olc(sembol, t):
    """Duyuru zamanı t (ms) çevresinde ölçüm; coin o anda spotta işlem görmüyorsa None."""
    m1 = mumlar(sembol, "1m", t - 60 * DK, 200)
    if not m1 or int(m1[0][0]) > t - 30 * DK:
        return None  # duyurudan önce fiyat yok
    on = [x for x in m1 if int(x[0]) < t]
    if not on:
        return None
    p0 = float(on[-1][4])  # duyurudan önceki son dakika kapanışı
    s1 = {int(x[0]): x for x in m1}
    def dk_kapanis(e):
        x = s1.get((t // DK + e) * DK)
        return float(x[4]) if x else None
    h1 = mumlar(sembol, "1h", t - 25 * 3_600_000, 100)
    b1 = mumlar("BTCUSDT", "1h", t - 25 * 3_600_000, 100)
    def saat_kapanis(liste, saat):
        hedef = t + saat * 3_600_000
        ok = [x for x in liste if int(x[6]) <= hedef]
        return float(ok[-1][4]) if ok else None
    out = {"p0": p0, "on24": None, "sicrama5": None, "giris": {}}
    pre = saat_kapanis(h1, -24)
    out["on24"] = round((p0 / pre - 1) * 100, 3) if pre else None
    ilk5 = [float(x[2]) for x in m1 if t <= int(x[0]) < t + 5 * DK]
    out["sicrama5"] = round((max(ilk5) / p0 - 1) * 100, 3) if ilk5 else None
    son24, son72 = saat_kapanis(h1, 24), saat_kapanis(h1, 72)
    btc0, btc24 = saat_kapanis(b1, 0), saat_kapanis(b1, 24)
    btc_r = (btc24 / btc0 - 1) * 100 if btc0 and btc24 else None
    for e in GECIKMELER:
        g = dk_kapanis(e) if e <= 130 else None
        if g is None and e == 60:
            g = saat_kapanis(h1, 1)
        if not g or not son24:
            continue
        r24 = (son24 / g - 1) * 100
        out["giris"][str(e)] = {"fiyat_artis": round((g / p0 - 1) * 100, 3), "r24": round(r24, 3),
                                "r72": round((son72 / g - 1) * 100, 3) if son72 else None,
                                "fazla24": round(r24 - btc_r, 3) if btc_r is not None else None}
    return out


def ozet(olaylar, tur, e, alan="fazla24"):
    x = [(o, o["olcum"]["giris"][str(e)]) for o in olaylar if o["tur"] == tur and str(e) in o["olcum"]["giris"]
         and o["olcum"]["giris"][str(e)].get(alan) is not None]
    if not x:
        return None
    v = [g[alan] - 0.3 for _, g in x]
    yillar = {}
    for (o, g), n in zip(x, v):
        yillar.setdefault(time.strftime("%Y", time.gmtime(o["t"] / 1000)), []).append(n)
    yo = {y: round(statistics.mean(l), 2) for y, l in sorted(yillar.items())}
    return {"adet": len(v), "ort": round(statistics.mean(v), 2), "ortanca": round(statistics.median(v), 2),
            "pozitif": round(sum(1 for n in v if n > 0) / len(v) * 100, 1), "yillar": yo,
            "artis_ort": round(statistics.mean(g["fiyat_artis"] for _, g in x), 2)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cikti", default="katalizor.json")
    ap.add_argument("--kataloglar", default="48", help="virgülle duyuru katalogları")
    ap.add_argument("--haric", help="bu id'leri atla (json liste: önceki örnek)")
    ap.add_argument("--yalniz-vadeli", action="store_true", help="yalnız 'Futures Will Launch … Perpetual' duyuruları")
    a = ap.parse_args()
    d, gor = [], set()
    for k in a.kataloglar.split(","):
        dk = duyurular(int(k))
        print("katalog", k, len(dk), "duyuru", flush=True)
        for x in dk:
            if x["id"] not in gor:
                gor.add(x["id"]); d.append(x)
    if a.haric:
        haric = set(json.load(open(a.haric)))
        d = [x for x in d if x["id"] not in haric]
    if a.yalniz_vadeli:
        d = [x for x in d if re.search(r"will (launch|list)", x["baslik"], re.I) and re.search(r"perpetual", x["baslik"], re.I)]
        print(len(d), "vadeli listeleme duyurusu (ilk örnek hariç)", flush=True)
    print(len(d), "duyuru;", time.strftime("%Y-%m-%d", time.gmtime(min(x["t"] for x in d) / 1000)) if d else "", "→",
          time.strftime("%Y-%m-%d", time.gmtime(max(x["t"] for x in d) / 1000)) if d else "", flush=True)
    try:
        spot = {s["symbol"] for s in binance("/api/v3/exchangeInfo?permissions=SPOT")["symbols"]}
    except Exception:
        spot = None
    olaylar = []
    for x in d:
        tur, sem = tur_ve_semboller(x["baslik"])
        for s in sem:
            sym = s + "USDT"
            if spot is not None and sym not in spot:
                continue
            try:
                o = olc(sym, x["t"])
            except Exception as e:
                print("ölçülemedi", sym, str(e)[:80], flush=True)
                continue
            if o:
                olaylar.append({"id": x["id"], "baslik": x["baslik"], "t": x["t"], "tur": tur, "sembol": sym, "olcum": o})
            time.sleep(0.15)
    print(len(olaylar), "ölçülen olay", {t: sum(1 for o in olaylar if o["tur"] == t) for t in "FSMD"}, flush=True)
    sonuc = {}
    for tur in "FSMD":
        for e in GECIKMELER:
            for alan in ("fazla24", "r24", "r72"):
                z = ozet(olaylar, tur, e, alan)
                if z:
                    sonuc[f"{tur}_{e}dk_{alan}"] = z
                    print(tur, f"{e:>2} dk", alan, z, flush=True)
        on = [o["olcum"]["on24"] for o in olaylar if o["tur"] == tur and o["olcum"]["on24"] is not None]
        sc = [o["olcum"]["sicrama5"] for o in olaylar if o["tur"] == tur and o["olcum"]["sicrama5"] is not None]
        if on:
            print(tur, "duyurudan önceki 24 saat ort/ortanca", round(statistics.mean(on), 2), round(statistics.median(on), 2),
                  "| ilk 5 dk en yüksek ort/ortanca", round(statistics.mean(sc), 2) if sc else None,
                  round(statistics.median(sc), 2) if sc else None, flush=True)
    with open(a.cikti, "w") as f:
        json.dump({"olusturma": int(time.time() * 1000), "duyuru": len(d), "olaylar": olaylar, "ozet": sonuc}, f)


if __name__ == "__main__":
    main()
