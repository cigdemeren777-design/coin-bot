"""KESİN AL listesi: botların en güçlü uzlaştığı coinler, giriş / hedef / zarar-durdur fiyatlarıyla.

"Kesin" bir garanti değildir; kriterler çok sıkıdır ve sonuçları ayrı bir karnede (hedef mi, stop mu) izlenir.

Kriterler (hepsi sağlanmalı):
  1. Karar AL ve yükseliş payı en az %85, yükseliş puanı en az 12
  2. Yükseliş görüşü en az 3 farklı kategoriden geliyor (fiyat, trend, momentum, ...)
  3. Hacim teyidi: hacim / para akışı / agresif alım botlarından en az biri yükseliş diyor
  4. Aşırı ısınma yok: günlük RSI 75'in üstünde değil
  5. Likidite: 24 saatlik hacim en az 5 milyon $
  6. Fiyat gerçekten oynuyor ama aşırı değil (günlük ATR fiyatın %0,5'i ile %10'u arasında)
Geri test ağırlıklı kuralı seçtiyse 1-3 yerine: ağırlıklı skor eşiği (geçmişte işe yarayan botların puanı);
hedef ve zarar-durdur mesafesi de geri testte seçilir (ör. 1 ATR / 1 ATR).
Geri testte hiçbir Kesin AL kuralı hiç görmediği dönemlerde kâr etmediyse ("yok") Kesin AL verilmez.

Fiyatlar (günlük ATR = ortalama günlük fiyat aralığı):
  Giriş         = güncel fiyat
  Hedef (SAT)   = giriş + 1 × günlük ATR
  Zarar-durdur  = giriş − 0.5 × günlük ATR   (kazanç/risk oranı 2)
Sonuç: 72 saat içinde önce hedefe değerse ✓, önce stopa değerse ✗, ikisi de olmazsa süre dolar.
"""
from .ortak import atr_seri, VeriYok
from .sohbet import kategori
from . import icra, karne

EN_AZ_ORAN = 0.85
EN_AZ_PUAN = 12
EN_AZ_KATEGORI = 3
EN_AZ_HACIM_USD = 5_000_000
HACIM_BOTLARI = (41, 43, 46, 50, 56)
HEDEF_ATR, STOP_ATR = 1.0, 0.5
VADE_SN = 72 * 3600
KARLI_KURAL_YOK = "geri testte kârlı bir Kesin AL kuralı bulunamadı"
EN_AZ_ATR_ORANI = 0.005
EN_FAZLA_ATR_ORANI = 0.10   # günlük ortalama aralık fiyatın %10'undan büyükse (zarar-durdur −%10'dan derin) aşırı oynak


def kriterler(kural=None):
    """Panelde gösterilen kriter listesi (seçili kurala göre)."""
    kk = (kural or {}).get("kesin") or {}
    if kk.get("secilen") == "yok":
        return ["Şu an Kesin AL verilmiyor: geri testte denenen Kesin AL kurallarının hiçbiri, hiç görmediği "
                "dönemlerde kâr etmedi. Geri test her hafta yeniden çalışır; kârlı bir kural bulunursa Kesin AL geri gelir."]
    if kk.get("secilen") == "agirlikli":
        rejimli = ((kural or {}).get("al") or {}).get("secilen") == "rejimli"
        bas = [f"Karar AL ve {'BTC rejimine göre ' if rejimli else ''}ağırlıklı skor en az {kk['esik']:+.1f} "
               "(geri testte işe yaradığı ölçülen botların ağırlıklı puanı; bu eşiği geçmişte sinyallerin en güçlü "
               "küçük bir kısmı geçiyordu)"]
    else:
        bas = [f"Karar AL, yükseliş payı en az %{int(EN_AZ_ORAN * 100)} ve yükseliş puanı en az {EN_AZ_PUAN}",
               f"Yükseliş görüşü en az {EN_AZ_KATEGORI} farklı bot kategorisinden geliyor",
               "Hacim teyidi: hacim, para akışı veya agresif alım botlarından en az biri yükseliş diyor"]
    return bas + ["Aşırı ısınma yok: günlük RSI 75'in üstünde değil",
                  f"Likidite: 24 saatlik hacim en az {EN_AZ_HACIM_USD // 1_000_000} milyon $",
                  "Fiyat gerçekten oynuyor ama aşırı değil: günlük ortalama aralık fiyatın %0,5'i ile %10'u arasında "
                  "(stabil coin değil; zarar-durdur en fazla yaklaşık −%10)"]


KRITERLER = kriterler()


def kosullar(kodlar, karar, hacim, atr_oran, kural=None):
    """
    Kesin AL kriterleri. kodlar: {no: 'U'/'u'/'D'/'d'} coin botlarının görüşleri; karar: karne.karar() çıktısı.
    Canlı çalışma ve geri test aynı fonksiyonu kullanır. Dönüş: eksik kriterler (boş liste = Kesin AL).
    """
    k, y, a, sk = karar
    eksik = []
    kk = (kural or {}).get("kesin") or {}
    if k != "AL":
        eksik.append("karar AL değil")
    if kk.get("secilen") == "yok":
        return eksik + [KARLI_KURAL_YOK]
    if sk is not None and kk.get("secilen") == "agirlikli":
        if sk < kk["esik"]:
            eksik.append(f"ağırlıklı skor {sk:+.1f} (gereken {kk['esik']:+.1f})")
    else:
        oran = y / (y + a) if y + a else 0
        if oran < EN_AZ_ORAN or y < EN_AZ_PUAN:
            eksik.append(f"yükseliş payı %{oran * 100:.0f}, puan {y}")
        yukari = [n for n, c in kodlar.items() if n != 70 and c in ("U", "u")]
        kat = len({kategori(n) for n in yukari})
        if kat < EN_AZ_KATEGORI:
            eksik.append(f"{kat} kategori")
        if not any(n in yukari for n in HACIM_BOTLARI):
            eksik.append("hacim teyidi yok")
    if kodlar.get(23) == "D":
        eksik.append("günlük RSI aşırı ısınmış")
    if atr_oran < EN_AZ_ATR_ORANI:
        eksik.append("fiyat neredeyse hiç oynamıyor (stabil coin olabilir)")
    elif atr_oran > EN_FAZLA_ATR_ORANI:
        eksik.append(f"aşırı oynak: günlük ortalama aralık fiyatın %{atr_oran * 100:.0f}'i")
    if hacim < EN_AZ_HACIM_USD:
        eksik.append(f"hacim {hacim / 1e6:.1f}M $")
    return eksik


def yuvarla(x):
    if x >= 1000:
        return round(x, 1)
    if x >= 1:
        return round(x, 4)
    return float(f"{x:.6g}")


def degerlendir(v, gecerli, karar, adlar, kural=None, piyasa=None):
    """Coin kriterleri sağlıyorsa (Kesin AL kaydı, []) döndürür, yoksa (None, eksik kriter listesi).
    Kayıtta 'katki': ağırlıklı skoru hangi botların ne kadar oluşturduğu (görüş sayısı skoru belirlemez)."""
    from .karne import agirlikli_mi, katkilar, kod
    k, y, a, sk = karar
    try:
        hacim = float(v.ticker().get("quoteVolume", 0))
        fiyat = v.fiyat()
        atr = atr_seri(v.mumlar("1d"))[-1]
    except VeriYok as e:
        return None, [f"veri yok: {e}"]
    if not atr or not fiyat:
        return None, ["veri yok: ATR hesaplanamadı"]
    kodlar = {n: kod(s) for n, s in gecerli.items() if kod(s)}
    eksik = kosullar(kodlar, karar, hacim, atr / fiyat, kural)
    if eksik:
        return None, eksik
    yukari = {n: s for n, s in gecerli.items() if n != 70 and s.gorus == "yukari"}
    asagi = {n: s for n, s in gecerli.items() if n != 70 and s.gorus == "asagi"}

    taban, katki = katkilar(gecerli, kural, piyasa)
    for x in katki:
        x["ad"] = adlar.get(x["no"], "")

    def liste(d):
        return [{"no": n, "ad": adlar[n], "mesaj": s.mesaj, "uyari": s.uyari} for n, s in sorted(d.items())]
    kk = (kural or {}).get("kesin") or {}
    hedef_atr, stop_atr = kk.get("hedef_atr", HEDEF_ATR), kk.get("stop_atr", STOP_ATR)
    hedef, stop = fiyat + hedef_atr * atr, fiyat - stop_atr * atr
    return {
        "sembol": v.sembol,
        "giris": fiyat,
        "hedef": hedef,
        "stop": stop,
        "hedef_atr": hedef_atr, "stop_atr": stop_atr,
        **karne.kimlik(kural),
        "hedef_yuzde": round((hedef - fiyat) / fiyat * 100, 2),
        "stop_yuzde": round((stop - fiyat) / fiyat * 100, 2),
        "yukari": y, "asagi": a, "oran": round(y / (y + a) * 100) if y + a else 0,
        "skor": sk,
        "kategoriler": len({kategori(n) for n in yukari}),
        "hacim": round(hacim),
        "destekleyen": liste(yukari),
        "karsi": liste(asagi),
        **({"katki": katki, "katki_taban": taban} if agirlikli_mi(kural) else {}),
    }, []


# ------------------------------------------------------------------ Kesin AL karnesi

def kaydet(kayitlar, sinyal, simdi, tarih):
    """Coin için açık kayıt yoksa yeni Kesin AL kaydı açar. Dönüş: yeni kayıt açıldı mı."""
    if any(k["sembol"] == sinyal["sembol"] and (k["sonuc"] is None or k["zaman"] == simdi) for k in kayitlar):
        return False
    kayitlar.append({"sembol": sinyal["sembol"], "giris": sinyal["giris"], "hedef": sinyal["hedef"],
                     "stop": sinyal["stop"], "zaman": simdi, "tarih": tarih, "sonuc": None,
                     **{a: sinyal[a] for a in ("model_surumu", "kural_id", "hedef_atr", "stop_atr",
                                               "tutar", "maliyet") if a in sinyal},
                     **({"kart": sinyal} if "destekleyen" in sinyal else {})})
    del kayitlar[:-5000]
    return True


def takip(kayitlar, genel, simdi):
    """Açık kayıtları saatlik mumlarla kontrol eder. Dönüş: bu çalışmada sonuçlananlar."""
    biten = []
    for k in kayitlar:
        if k["sonuc"] is not None:
            continue
        bas = int(k["zaman"] * 1000)
        son = bas + VADE_SN * 1000
        try:
            mumlar = genel.veri(k["sembol"]).mumlar("1h")
        except VeriYok:
            mumlar = ()
        # While running, an intermediate close without a touch is not a timeout.
        simdi_ms = int(simdi * 1000)
        sonuc = icra.cikis((m for m in mumlar if m.t + icra.SAAT <= simdi_ms),
                          bas, son, k["hedef"], k["stop"])
        if sonuc:
            ad, fiyat, bitis = sonuc
            k.update(sonuc=ad, cikis=fiyat, bitis=bitis / 1000)
            k["getiri"] = round((fiyat / k["giris"] - 1) * 100, 4)
            if k.get("maliyet"):
                k["net_getiri"] = icra.Kosullar(**k["maliyet"]).net(k["giris"], fiyat)
        elif simdi_ms >= son:
            k.update(sonuc="VERI_YOK", bitis=son / 1000, cikis=None, getiri=None)
        if k["sonuc"]:
            k.pop("kart", None)
            biten.append(k)
    return biten


def istatistik(kayitlar, model=None):
    if model is not None:
        kayitlar = [k for k in kayitlar if karne.grup(k) == karne.grup(model)]
    biten = [k for k in kayitlar if k["sonuc"] in {"STOP", "HEDEF", "SURE"}]
    hedef = sum(1 for k in biten if k["sonuc"] == "HEDEF")
    stop = sum(1 for k in biten if k["sonuc"] == "STOP")
    net = [k["net_getiri"] for k in biten if "net_getiri" in k]
    return {
        "ort_net_getiri": round(sum(net) / len(net), 4) if net else None,
        "adet": len(biten), "hedef": hedef, "stop": stop,
        "veri_yok": sum(k["sonuc"] == "VERI_YOK" for k in kayitlar),
        "sure": sum(1 for k in biten if k["sonuc"] == "SURE"),
        "isabet": round(hedef / (hedef + stop) * 100, 1) if hedef + stop else None,
        "ort_getiri": round(sum(k["getiri"] for k in biten) / len(biten), 2) if biten else None,
        "acik": sum(1 for k in kayitlar if k["sonuc"] is None),
        "son": list(reversed(kayitlar[-40:])),
    }
