"""KESİN AL listesi: botların en güçlü uzlaştığı coinler, giriş / hedef / zarar-durdur fiyatlarıyla.

"Kesin" bir garanti değildir; kriterler çok sıkıdır ve sonuçları ayrı bir karnede (hedef mi, stop mu) izlenir.

Kriterler (hepsi sağlanmalı):
  1. Karar AL ve yükseliş payı en az %85, yükseliş puanı en az 12
  2. Yükseliş görüşü en az 3 farklı kategoriden geliyor (fiyat, trend, momentum, ...)
  3. Hacim teyidi: hacim / para akışı / agresif alım botlarından en az biri yükseliş diyor
  4. Aşırı ısınma yok: günlük RSI 75'in üstünde değil
  5. Likidite: 24 saatlik hacim en az 5 milyon $

Fiyatlar (günlük ATR = ortalama günlük fiyat aralığı):
  Giriş         = güncel fiyat
  Hedef (SAT)   = giriş + 1 × günlük ATR
  Zarar-durdur  = giriş − 0.5 × günlük ATR   (kazanç/risk oranı 2)
Sonuç: 72 saat içinde önce hedefe değerse ✓, önce stopa değerse ✗, ikisi de olmazsa süre dolar.
"""
from .ortak import atr_seri, VeriYok
from .sohbet import kategori

EN_AZ_ORAN = 0.85
EN_AZ_PUAN = 12
EN_AZ_KATEGORI = 3
EN_AZ_HACIM_USD = 5_000_000
HACIM_BOTLARI = (41, 43, 46, 50, 56)
HEDEF_ATR, STOP_ATR = 1.0, 0.5
VADE_SN = 72 * 3600
KRITERLER = [
    f"Karar AL, yükseliş payı en az %{int(EN_AZ_ORAN * 100)} ve yükseliş puanı en az {EN_AZ_PUAN}",
    f"Yükseliş görüşü en az {EN_AZ_KATEGORI} farklı bot kategorisinden geliyor",
    "Hacim teyidi: hacim, para akışı veya agresif alım botlarından en az biri yükseliş diyor",
    "Aşırı ısınma yok: günlük RSI 75'in üstünde değil",
    f"Likidite: 24 saatlik hacim en az {EN_AZ_HACIM_USD // 1_000_000} milyon $",
]


def yuvarla(x):
    if x >= 1000:
        return round(x, 1)
    if x >= 1:
        return round(x, 4)
    return float(f"{x:.6g}")


def degerlendir(v, gecerli, karar, adlar):
    """Coin kriterleri sağlıyorsa Kesin AL kaydı döndürür, yoksa (None, eksik kriter listesi)."""
    k, y, a = karar
    eksik = []
    oran = y / (y + a) if y + a else 0
    if k != "AL" or oran < EN_AZ_ORAN or y < EN_AZ_PUAN:
        eksik.append(f"yükseliş payı %{oran * 100:.0f}, puan {y}")
    yukari = {n: s for n, s in gecerli.items() if n != 70 and s.gorus == "yukari"}
    asagi = {n: s for n, s in gecerli.items() if n != 70 and s.gorus == "asagi"}
    kategoriler = sorted({kategori(n) for n in yukari})
    if len(kategoriler) < EN_AZ_KATEGORI:
        eksik.append(f"{len(kategoriler)} kategori")
    if not any(n in yukari for n in HACIM_BOTLARI):
        eksik.append("hacim teyidi yok")
    r = gecerli.get(23)
    if r and r.uyari and r.yon == "asagi":
        eksik.append("günlük RSI aşırı ısınmış")
    try:
        hacim = float(v.ticker().get("quoteVolume", 0))
        fiyat = v.fiyat()
        atr = atr_seri(v.mumlar("1d"))[-1]
    except VeriYok as e:
        return None, [f"veri yok: {e}"]
    if atr / fiyat < 0.005:
        eksik.append("fiyat neredeyse hiç oynamıyor (stabil coin olabilir)")
    if hacim < EN_AZ_HACIM_USD:
        eksik.append(f"hacim {hacim / 1e6:.1f}M $")
    if eksik:
        return None, eksik

    def liste(d):
        return [{"no": n, "ad": adlar[n], "mesaj": s.mesaj, "uyari": s.uyari} for n, s in sorted(d.items())]
    hedef, stop = fiyat + HEDEF_ATR * atr, fiyat - STOP_ATR * atr
    return {
        "sembol": v.sembol,
        "giris": yuvarla(fiyat),
        "hedef": yuvarla(hedef),
        "stop": yuvarla(stop),
        "hedef_yuzde": round((hedef - fiyat) / fiyat * 100, 2),
        "stop_yuzde": round((stop - fiyat) / fiyat * 100, 2),
        "yukari": y, "asagi": a, "oran": round(oran * 100),
        "kategoriler": len(kategoriler),
        "hacim": round(hacim),
        "destekleyen": liste(yukari),
        "karsi": liste(asagi),
    }, []


# ------------------------------------------------------------------ Kesin AL karnesi

def kaydet(kayitlar, sinyal, simdi, tarih):
    """Coin için açık kayıt yoksa yeni Kesin AL kaydı açar. Dönüş: yeni kayıt açıldı mı."""
    if any(k["sembol"] == sinyal["sembol"] and k["sonuc"] is None for k in kayitlar):
        return False
    kayitlar.append({"sembol": sinyal["sembol"], "giris": sinyal["giris"], "hedef": sinyal["hedef"],
                     "stop": sinyal["stop"], "zaman": simdi, "tarih": tarih, "sonuc": None})
    del kayitlar[:-5000]
    return True


def takip(kayitlar, genel, simdi):
    """Açık kayıtları saatlik mumlarla kontrol eder. Dönüş: bu çalışmada sonuçlananlar."""
    biten = []
    for k in kayitlar:
        if k["sonuc"] is not None:
            continue
        try:
            mumlar = genel.veri(k["sembol"]).mumlar("1h")
        except VeriYok:
            continue
        for m in mumlar:
            if m.t < k["zaman"] * 1000:
                continue
            if m.l <= k["stop"]:  # aynı mumda ikisi de olduysa temkinli davran: stop say
                k.update(sonuc="STOP", cikis=k["stop"])
                break
            if m.h >= k["hedef"]:
                k.update(sonuc="HEDEF", cikis=k["hedef"])
                break
        if k["sonuc"] is None and simdi - k["zaman"] >= VADE_SN:
            k.update(sonuc="SURE", cikis=mumlar[-1].c)
        if k["sonuc"]:
            k["getiri"] = round((k["cikis"] - k["giris"]) / k["giris"] * 100, 2)
            k["bitis"] = simdi
            biten.append(k)
    return biten


def istatistik(kayitlar):
    biten = [k for k in kayitlar if k["sonuc"]]
    hedef = sum(1 for k in biten if k["sonuc"] == "HEDEF")
    stop = sum(1 for k in biten if k["sonuc"] == "STOP")
    return {
        "adet": len(biten), "hedef": hedef, "stop": stop,
        "sure": sum(1 for k in biten if k["sonuc"] == "SURE"),
        "isabet": round(hedef / (hedef + stop) * 100, 1) if hedef + stop else None,
        "ort_getiri": round(sum(k["getiri"] for k in biten) / len(biten), 2) if biten else None,
        "acik": sum(1 for k in kayitlar if k["sonuc"] is None),
        "son": list(reversed(kayitlar[-40:])),
    }
