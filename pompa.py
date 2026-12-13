"""Hacimli yükseliş (pompa) radarı.

Saatlik botlar yalnızca hacmi yüksek ve aşırı oynak olmayan ~30-100 coini analiz eder; SHELL gibi bir günde %50
pompalanan küçük coinler bu yüzden hiç taranmaz. Bu radar Binance'teki TÜM USDT coinlerine bakar (tek toplu istek)
ve son 1-3 saatte hem fiyatı sert yükselen hem de hacmi olağanın kat kat üstüne çıkan coinleri yakalar.

  python pompa.py --dosya pompa.json            # tarama (zamanlayıcı 5 dakikada bir çalıştırır)
  python pompa.py --dosya pompa.json --gecmis   # geçmiş testi: bu tür yükselişlerden sonra fiyat ne yaptı

Tespit = AL sinyali DEĞİLDİR. Her tespitin 1/4/24 saat sonrası kaydedilir (karne), geçmiş testi de aynı kuralın
geçmişteki sonuçlarını ölçer; kovalamanın işe yarayıp yaramadığı böylece görülür.
"""
import argparse
import json
import os
import statistics
import sys
import time

from botlar.ortak import HISSE_TOKENLARI, STABIL, VeriYok, binance
import tg_ayar
from calistir import PANEL, telegram, tsi_saat

EN_AZ_HACIM = float(os.environ.get("POMPA_MIN_HACIM", 1_000_000))  # 24 saatlik $ hacim (likit olmayanlar elenir)
ON_ELEME = 5.0        # 24 saatlik değişim en az %5 olan coinlerin saatlik mumlarına bakılır
YUKSELIS = 6.0        # son 1-3 saatte en az %6 yükseliş
HACIM_KAT = 5.0       # ve o saatlerdeki hacim, son 7 günün saatlik ortanca hacminin en az 5 katı
EN_AZ_PENCERE_HACMI = 300_000  # ve pencerede en az 300 bin $ işlem
EN_FAZLA_ADAY = 40
SOGUMA_MS = 6 * 3_600_000      # aynı coin için en fazla 6 saatte bir bildirim
TAKIP = (("f1", 1), ("f4", 4), ("f24", 24))  # tespitten kaç saat sonra fiyat kaydedilir
KAYIT_SINIRI = 300
GECMIS_YENILE_MS = 7 * 86_400_000


def uygun(sembol):
    if not sembol.endswith("USDT"):
        return False
    taban = sembol[:-4]
    return not (taban in STABIL or taban in HISSE_TOKENLARI or taban.endswith(("UP", "DOWN", "BULL", "BEAR", "USD")))


def on_eleme(tickerlar, simdi_ms):
    """Toplu 24 saatlik özetten aday coinler: yeterli hacim ve en az %5 yükseliş (en çok yükselen önce)."""
    out = []
    for t in tickerlar:
        s = t.get("symbol", "")
        if not uygun(s) or simdi_ms - int(t.get("closeTime", 0)) > 2 * 3_600_000:
            continue
        try:
            hacim, d = float(t.get("quoteVolume", 0)), float(t.get("priceChangePercent", 0))
        except (TypeError, ValueError):
            continue
        if hacim >= EN_AZ_HACIM and d >= ON_ELEME and float(t.get("lastPrice", 0) or 0) > 0:
            out.append((d, s))
    out.sort(reverse=True)
    return [s for _, s in out[:EN_FAZLA_ADAY]]


def hacimli_yukselis(mumlar):
    """mumlar: [(acilis, kapanis, $hacim)] eskiden yeniye (sonuncusu süren saat olabilir).
    Son 1-3 saatlik pencerelerden koşulu sağlayan en güçlüsü: {saat, yukselis, kat, hacim} ya da None."""
    if len(mumlar) < 30:
        return None
    gecmis = [m[2] for m in mumlar[-171:-3]]
    ortanca = statistics.median(gecmis) if gecmis else 0
    if ortanca <= 0:
        return None
    en_iyi = None
    for k in (1, 2, 3):
        pencere = mumlar[-k:]
        acilis, kapanis = pencere[0][0], pencere[-1][1]
        if acilis <= 0:
            continue
        yuk = (kapanis / acilis - 1) * 100
        hacim = sum(m[2] for m in pencere)
        kat = hacim / (ortanca * k)
        if yuk >= YUKSELIS and kat >= HACIM_KAT and hacim >= EN_AZ_PENCERE_HACMI:
            if en_iyi is None or yuk > en_iyi["yukselis"]:
                en_iyi = {"saat": k, "yukselis": round(yuk, 2), "kat": round(kat, 1), "hacim": round(hacim)}
    return en_iyi


def saatlik(sembol, adet=171, bitis=None):
    yol = f"/api/v3/klines?symbol={sembol}&interval=1h&limit={adet}" + (f"&endTime={bitis}" if bitis else "")
    return [(int(x[0]), float(x[1]), float(x[4]), float(x[2]), float(x[7]), float(x[3])) for x in binance(yol)]


def tara(tickerlar, mum_getir, simdi_ms):
    """Hacimli yükselen coinler [{s, ...}], en hacimli önce (mum_getir(sembol) → saatlik mumlar, testte sahte)."""
    tk = {t["symbol"]: t for t in tickerlar if "symbol" in t}
    bulunan = []
    for s in on_eleme(tickerlar, simdi_ms):
        try:
            m = mum_getir(s)
        except VeriYok as e:
            print(f"{s}: mum alınamadı ({e})", file=sys.stderr)
            continue
        r = hacimli_yukselis([(x[1], x[2], x[4]) for x in m])
        if r:
            t = tk[s]
            bulunan.append({"s": s, "t": simdi_ms, "f": float(t["lastPrice"]), "d24": float(t["priceChangePercent"]),
                            "h24": round(float(t["quoteVolume"])), **r})
    bulunan.sort(key=lambda x: -x["kat"])
    return bulunan


def takip_et(kayitlar, fiyatlar, simdi_ms):
    """Tespit edilen coinlerin 1/4/24 saat sonraki fiyatı ve 24 saat içindeki en yüksek/en düşük fiyat."""
    for x in kayitlar:
        p = fiyatlar.get(x["s"])
        if not p:
            continue
        gecen = simdi_ms - x["t"]
        if gecen <= 24 * 3_600_000:
            x["tepe"] = max(x.get("tepe", x["f"]), p)
            x["dip"] = min(x.get("dip", x["f"]), p)
        for ad, saat in TAKIP:
            if ad not in x and gecen >= saat * 3_600_000:
                x[ad] = round((p / x["f"] - 1) * 100, 2)


def karne(kayitlar):
    out = {"tespit": len(kayitlar)}
    for ad, _ in TAKIP:
        l = [x[ad] for x in kayitlar if ad in x]
        if l:
            out[ad] = {"adet": len(l), "yukselen": round(100 * sum(v > 0 for v in l) / len(l), 1),
                       "ortalama": round(sum(l) / len(l), 2), "ortanca": round(statistics.median(l), 2)}
    return out


def yuzde(v):
    return ("+" if v > 0 else "−" if v < 0 else "") + f"%{abs(v):.1f}".replace(".", ",")


def fiyat_yaz(v):
    return f"{v:,.2f}" if v >= 1 else f"{v:.6g}"


def mesaj(yeni, kur, kn, gecmis):
    satir = [f"🚀 HACİMLİ YÜKSELİŞ ({len(yeni)} coin)"]
    for x in yeni[:5]:
        tl = f" (₺{fiyat_yaz(x['f'] * kur)})" if kur else ""
        hacim = f"{x['hacim'] / 1e6:.1f}".replace(".", ",")
        satir.append(f"• {x['s'][:-4]}: son {x['saat']} saatte {yuzde(x['yukselis'])}, hacim olağanın {x['kat']:.0f} katı "
                     f"(${hacim} milyon). Fiyat ${fiyat_yaz(x['f'])}{tl}, 24 saat {yuzde(x['d24'])}")
    if len(yeni) > 5:
        satir.append(f"  … ve {len(yeni) - 5} coin daha")
    satir.append(f"Saat: {tsi_saat(yeni[0]['t'] // 1000)} (TSİ)")
    g = (gecmis or {}).get("ozet") or {}
    if g.get("f24"):
        satir.append(f"Geçmişte bu tür yükselişlerden 24 saat sonra fiyat %{g['f24']['yukselen']:.0f} oranında daha "
                     f"yukarıdaydı, ortalama {yuzde(g['f24']['ortalama'])} ({g['f24']['adet']} örnek).")
    if (kn.get("f24") or {}).get("adet", 0) >= 5:
        satir.append(f"Radar karnesi: 24 saat sonra yükselen %{kn['f24']['yukselen']:.0f}, ortalama "
                     f"{yuzde(kn['f24']['ortalama'])} ({kn['f24']['adet']} tespit).")
    satir.append("⚠️ Bu bir AL sinyali değil, haber: pompaların çoğu geri verir. Kovalamak riskli; girersen küçük "
                 "miktarla ve zarar-durdur emriyle (ör. %8 altı) gir.")
    satir.append("8 yıllık günlük veri (680 coin, delist dahil): hacim patlaması başlamış coinlerin sonraki 3 gününde "
                 "%62'si önce −%10'a düştü, yalnız %22'si önce +%20'ye çıktı; ortanca sonuç −%6.")
    satir.append(f"Panel: {PANEL}botlar.html")
    return satir


def tarama(dosya, simdi_ms=None, tum=None, mum_getir=None, gonder=telegram):
    simdi_ms = simdi_ms or int(time.time() * 1000)
    try:
        with open(dosya) as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    tum = tum if tum is not None else binance("/api/v3/ticker/24hr")
    fiyatlar = {t["symbol"]: float(t.get("lastPrice") or 0) for t in tum if "symbol" in t}
    kur = fiyatlar.get("USDTTRY")
    kayitlar = d.get("kayitlar", [])
    takip_et(kayitlar, fiyatlar, simdi_ms)
    bulunan = tara(tum, mum_getir or saatlik, simdi_ms)
    son = d.get("son_bildirim", {})
    yeni = [x for x in bulunan if simdi_ms - son.get(x["s"], 0) >= SOGUMA_MS]
    for x in yeni:
        son[x["s"]] = simdi_ms
        x["tepe"] = x["dip"] = x["f"]
    kayitlar = (yeni + kayitlar)[:KAYIT_SINIRI]
    d.update({"guncelleme": simdi_ms, "kural": {"yukselis": YUKSELIS, "hacim_kat": HACIM_KAT, "saat": 3,
                                                 "en_az_hacim": EN_AZ_HACIM},
              "simdi": bulunan, "kayitlar": kayitlar, "karne": karne(kayitlar),
              "son_bildirim": {s: t for s, t in son.items() if simdi_ms - t < 2 * SOGUMA_MS}})
    if yeni:
        print("Yeni tespit:", ", ".join(f"{x['s']} {x['yukselis']}% x{x['kat']}" for x in yeni))
        gonder(mesaj(yeni, kur, d["karne"], d.get("gecmis")))
    with open(dosya, "w") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    return yeni


# ---------------------------------------------------------------------------------------------------------------
# Geçmiş testi: aynı kural geçmişte saat saat uygulanır (yalnızca kapanmış mumlar), sonrasındaki getiriler ölçülür.

def olay_calismasi(mumlar, soguma_saat=6):
    """mumlar: [(t, acilis, kapanis, yuksek, $hacim, dusuk)] tek coin. Her tespit için sonraki 1/4/24/72 saat getirisi ve
    72 saat içinde önce +%10 mu yoksa -%8 mi görüldüğü (komisyon hariç)."""
    out, son = [], -10**9
    for i in range(170, len(mumlar) - 1):
        if i - son < soguma_saat:
            continue
        r = hacimli_yukselis([(m[1], m[2], m[4]) for m in mumlar[i - 170:i + 1]])
        if not r:
            continue
        son = i
        giris = mumlar[i][2]
        x = {"t": mumlar[i][0], **r}
        for ad, h in (("f1", 1), ("f4", 4), ("f24", 24), ("f72", 72)):
            if i + h < len(mumlar):
                x[ad] = (mumlar[i + h][2] / giris - 1) * 100
        sonuc = None
        for m in mumlar[i + 1:i + 73]:
            if m[5] <= giris * 0.92:  # aynı saatte ikisi de olduysa stop sayılır (temkinli)
                sonuc = "stop"
                break
            if m[3] >= giris * 1.10:
                sonuc = "hedef"
                break
        x["sonuc"] = sonuc
        out.append(x)
    return out


def gecmis_ozeti(olaylar):
    o = {"adet": len(olaylar)}
    for ad in ("f1", "f4", "f24", "f72"):
        l = [x[ad] for x in olaylar if ad in x]
        if l:
            o[ad] = {"adet": len(l), "yukselen": round(100 * sum(v > 0 for v in l) / len(l), 1),
                     "ortalama": round(sum(l) / len(l), 2), "ortanca": round(statistics.median(l), 2)}
    s = [x["sonuc"] for x in olaylar if x.get("sonuc")]
    if s:
        o["hedef_once"] = round(100 * s.count("hedef") / len(s), 1)
    return o


def gecmis_testi(dosya, coin_sayisi=150, sayfa=3):
    """En hacimli ~150 USDT coinin son ~125 günlük saatlik mumlarında radar kuralını dener (bugün listede olan
    coinler: delist edilenler yok, sonuç biraz iyimser olabilir)."""
    tum = binance("/api/v3/ticker/24hr")
    secilen = sorted(((float(t.get("quoteVolume", 0)), t["symbol"]) for t in tum
                      if uygun(t.get("symbol", "")) and float(t.get("quoteVolume", 0)) >= EN_AZ_HACIM), reverse=True)
    olaylar, coin = [], 0
    for _, s in secilen[:coin_sayisi]:
        try:
            m, bitis = [], None
            for _ in range(sayfa):
                p = saatlik(s, 1000, bitis)
                if not p:
                    break
                m = p + m
                bitis = p[0][0] - 1
                if len(p) < 1000:
                    break
        except VeriYok as e:
            print(f"{s}: {e}", file=sys.stderr)
            continue
        simdi = time.time() * 1000
        m = [x for x in m if x[0] + 3_600_000 <= simdi]
        coin += 1
        for x in olay_calismasi(m):
            x["s"] = s
            olaylar.append(x)
    olaylar.sort(key=lambda x: x["t"])
    try:
        with open(dosya) as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = {}
    yuvarla = lambda x: {k: (round(v, 2) if isinstance(v, float) else v) for k, v in x.items()}
    d["gecmis"] = {"zaman": int(time.time() * 1000), "coin": coin, "ozet": gecmis_ozeti(olaylar),
                   "son_olaylar": [yuvarla(x) for x in olaylar[-40:]][::-1]}
    with open(dosya, "w") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    print(json.dumps(d["gecmis"]["ozet"], ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dosya", default="pompa.json")
    ap.add_argument("--gecmis", action="store_true", help="geçmiş testini çalıştır")
    ap.add_argument("--tg-ayar", help="telegram_ayar.json: 'pompa' türü kapalıysa Telegram'a gönderme")
    ap.add_argument("--gecmis-gerekirse", action="store_true", help="geçmiş testi yoksa / 7 günden eskiyse çalıştır")
    a = ap.parse_args()
    if a.gecmis_gerekirse:
        try:
            with open(a.dosya) as f:
                g = json.load(f).get("gecmis") or {}
        except (OSError, ValueError):
            g = {}
        a.gecmis = time.time() * 1000 - g.get("zaman", 0) > GECMIS_YENILE_MS
    if a.gecmis:
        gecmis_testi(a.dosya)
    else:
        acik = tg_ayar.birlestir(tg_ayar.oku_dosya(a.tg_ayar)).get("pompa", True) if a.tg_ayar else True
        tarama(a.dosya, gonder=telegram if acik else (lambda m: print("Telegram'da pompa bildirimi kapalı")))


if __name__ == "__main__":
    main()
