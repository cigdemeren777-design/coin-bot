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
Sonuç: süre (72 ya da 24 saat) içinde önce hedefe değerse ✓, önce stopa değerse ✗, ikisi de olmazsa süre dolar.
Çıkış geri testte seçilir; 'izleyen stop' seçilirse hedef yoktur, zarar-durdur fiyat yükseldikçe yukarı taşınır.
Geri test isterse bir BTC filtresi de seçer: BTC son 24 saatte belirgin düştüyse Kesin AL verilmez.
"""
from .ortak import atr_seri, VeriYok, hedefe_degdi, stopa_degdi, kapanmis_yollar
from .sohbet import kategori

EN_AZ_ORAN = 0.85
EN_AZ_PUAN = 12
EN_AZ_KATEGORI = 3
EN_AZ_HACIM_USD = 5_000_000
HACIM_BOTLARI = (41, 43, 46, 50, 56)
HEDEF_ATR, STOP_ATR = 1.0, 0.5
VADE_SN = 72 * 3600
KARLI_KURAL_YOK = "geri testte kârlı bir Kesin AL kuralı bulunamadı"
EN_AZ_ATR_ORANI = 0.005
TEYIT_DIP = 1.0            # teyitli Kesin AL: fiyat son 24 saatin en düşüğünden en az %1 yukarıda (düşen bıçak değil)
TEYIT_KATEGORI = (1, 4)    # teyit veren kategoriler: trend, hacim
EN_FAZLA_ATR_ORANI = 0.10   # günlük ortalama aralık fiyatın %10'undan büyükse (zarar-durdur −%10'dan derin) aşırı oynak


def kriterler(kural=None):
    """Panelde gösterilen kriter listesi (seçili kurala göre)."""
    kk = (kural or {}).get("kesin") or {}
    if kk.get("secilen") == "yok":
        return ["Şu an Kesin AL verilmiyor: geri testte denenen Kesin AL kurallarının hiçbiri, hiç görmediği "
                "dönemlerde kâr etmedi. Geri test her hafta yeniden çalışır; kârlı bir kural bulunursa Kesin AL geri gelir."]
    if kk.get("secilen") == "agirlikli":
        al_k = ((kural or {}).get("al") or {}).get("secilen")
        on = {"rejimli": "BTC rejimine göre ", "ortak": "ortak modelin "}.get(al_k, "")
        if kk.get("aday") == "ust":
            bas = [f"Karar AL ve {on}ağırlıklı skor en az {kk['esik']:+.1f}: AL kararlarının en güçlü %30'u "
                   "(geri testte skoru yüksek AL'lar daha isabetli ve daha kazançlı çıktı)"]
        elif kk.get("aday") == "genis":
            bas = [f"Karar AL ({on}ağırlıklı skor en az {kk['esik']:+.1f}; ayrıca en güçlü sinyaller beklenmez, "
                   "aşağıdaki teyitler aranır)"]
        else:
            bas = [f"Karar AL ve {on}ağırlıklı skor en az {kk['esik']:+.1f} "
                   "(geri testte işe yaradığı ölçülen botların ağırlıklı puanı; bu eşiği geçmişte sinyallerin en güçlü "
                   "küçük bir kısmı geçiyordu)"]
    else:
        bas = [f"Karar AL, yükseliş payı en az %{int(EN_AZ_ORAN * 100)} ve yükseliş puanı en az {EN_AZ_PUAN}",
               f"Yükseliş görüşü en az {EN_AZ_KATEGORI} farklı bot kategorisinden geliyor",
               "Hacim teyidi: hacim, para akışı veya agresif alım botlarından en az biri yükseliş diyor"]
    if kk.get("secilen") == "agirlikli" and kk.get("teyit"):
        bas.append(f"Düşen bıçak değil: fiyat son 24 saatin en düşüğünden en az %{TEYIT_DIP:g} yukarıda")
        bas.append("Trend ya da hacim botlarından en az biri de yükseliş diyor (yalnızca 'aşırı düştü' botları değil)")
    if kk.get("secilen") == "agirlikli" and kk.get("btc_min") is not None:
        bas.append(f"Piyasa çökmüyor: BTC son 24 saatte %{-kk['btc_min']:.0f}'den fazla düşmemiş "
                   "(geri testte bu filtre sinyallerin ortalama getirisini artırdığı için seçildi)")
    return bas + ["Aşırı ısınma yok: günlük RSI 75'in üstünde değil",
                  f"Likidite: 24 saatlik hacim en az {EN_AZ_HACIM_USD // 1_000_000} milyon $",
                  "Fiyat gerçekten oynuyor ama aşırı değil: günlük ortalama aralık fiyatın %0,5'i ile %10'u arasında "
                  "(stabil coin değil; zarar-durdur en fazla yaklaşık −%10)"]


KRITERLER = kriterler()


def kosullar(kodlar, karar, hacim, atr_oran, kural=None, btc24=None, dip=None):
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
    if kk.get("teyit") and kk.get("secilen") == "agirlikli":
        if dip is None or dip < TEYIT_DIP:
            eksik.append(f"fiyat 24 saatin dibinden henüz dönmedi (dipten %{dip or 0:.1f}, gereken %{TEYIT_DIP:g})")
        if not any(kategori(n) in TEYIT_KATEGORI for n, c in kodlar.items() if c in ("U", "u")):
            eksik.append("trend / hacim botlarından yükseliş teyidi yok")
    b = kk.get("btc_min")
    if b is not None and kk.get("secilen") == "agirlikli":
        if btc24 is None:
            eksik.append("BTC'nin 24 saatlik değişimi alınamadı")
        elif btc24 < b:
            eksik.append(f"BTC 24 saatte %{btc24:+.1f} (piyasa düşerken Kesin AL verilmez, sınır %{b:+.0f})")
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
    try:
        btc = v.genel.goreli().get("BTCUSDT")
    except Exception:
        btc = None
    try:
        son24 = v.mumlar("1h")[-24:]
        dip = (fiyat / min(x.l for x in son24) - 1) * 100
    except (VeriYok, ValueError, ZeroDivisionError):
        dip = None
    eksik = kosullar(kodlar, karar, hacim, atr / fiyat, kural, btc[1] if btc else None, dip)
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
    iz = not hedef_atr  # hedef yok: izleyen zarar-durdur
    hedef, stop = (None if iz else fiyat + hedef_atr * atr), fiyat - stop_atr * atr
    return {
        "sembol": v.sembol,
        "giris": yuvarla(fiyat),
        "hedef": yuvarla(hedef) if hedef else None,
        "stop": yuvarla(stop),
        "vade_saat": kk.get("vade_saat", VADE_SN // 3600),
        **({"iz": stop_atr * atr} if iz else {}),
        "hedef_yuzde": round((hedef - fiyat) / fiyat * 100, 2) if hedef else None,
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
    if any(k["sembol"] == sinyal["sembol"] and k["sonuc"] is None for k in kayitlar):
        return False
    kayitlar.append({"sembol": sinyal["sembol"], "giris": sinyal["giris"], "hedef": sinyal["hedef"],
                     "stop": sinyal["stop"], "zaman": simdi, "tarih": tarih, "sonuc": None,
                     "vade_saat": sinyal.get("vade_saat", VADE_SN // 3600),
                     **({"iz": sinyal["iz"], "stop0": sinyal["stop"]} if sinyal.get("iz") else {})})
    del kayitlar[:-5000]
    return True


def takip(kayitlar, genel, simdi):
    """Açık kayıtları saatlik mumlarla kontrol eder. Dönüş: bu çalışmada sonuçlananlar."""
    biten = []
    for k in kayitlar:
        if k["sonuc"] is not None:
            continue
        bit = k["zaman"] + k.get("vade_saat", VADE_SN // 3600) * 3600
        # İzleyen stopu geriye taşımamak için her çalışmada baştan ve yalnız saatlik.
        tam = False
        stop, tepe = k.get("stop0", k["stop"]), k["giris"]
        for yol, adim, tam in kapanmis_yollar(genel, k["sembol"], k["zaman"], min(simdi, bit), ("1h",)):
            for m in yol:
                if stopa_degdi(m.l, stop):
                    k.update(sonuc="STOP", cikis=min(m.o, stop))
                elif k.get("hedef") and hedefe_degdi(m.h, k["hedef"]):
                    k.update(sonuc="HEDEF", cikis=k["hedef"])
                if k["sonuc"]:
                    k["bitis"] = (m.t + adim)/1000
                    break
                if k.get("iz") and m.h > tepe:
                    tepe = m.h
                    stop = max(stop, tepe - k["iz"])
            if not k["sonuc"] and tam and simdi >= bit:
                k.update(sonuc="SURE", cikis=yol[-1].c, bitis=bit, fiyat_zamani=(yol[-1].t+adim)/1000)
            if tam or k["sonuc"]:
                k["stop"] = stop
        if k["sonuc"]:
            k.pop("veri_bekliyor", None)
            k["getiri"] = round((k["cikis"] - k["giris"]) / k["giris"] * 100, 2)
            k["tespit"] = simdi
            biten.append(k)
        elif not tam and simdi >= k["zaman"] + 7200:
            k["veri_bekliyor"] = True
        elif tam:
            k.pop("veri_bekliyor", None)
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
