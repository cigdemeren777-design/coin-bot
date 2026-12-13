"""AL işlem takibi: güçlü AL çıkan coin için alış, satış ve acil zarar-durdur (gerçek işlem yapılmaz, yalnızca bilgi).

Kural, geri testte hiç görülmemiş dönemlerde yarışan işlem kurallarından kazananıdır (geritest.ISLEM_ADAYLARI,
geritest.islem_simulasyonu); ayrıntılar geritest.json → kural.islem:
  Alış          karar AL ve skor giriş eşiğinin üstünde (ör. AL kararlarının en güçlü %30'u); kural isterse yalnızca
                BTC'nin ('bt') ve/veya coinin kendisinin ('ct') günlük kapanışı 50 günlük ortalamanın üstündeyken
  Satış         cikis 'al': karar AL'dan çıkınca ya da en geç vade_saat sonra; cikis 'sure': AL bitse de vade_saat
                dolunca
  Zarar-durdur  giriş − 3 × günlük ATR, ama en fazla %10 aşağıda (acil durum; fiyat buraya inerse hemen sat)
  Hedef         kural hedefliyse (ör. 'y8': +%8, 'a3': giriş + 3 × günlük ATR) fiyat buraya çıkınca sat. Hedefsiz
                kurallarda yalnızca bilgi amaçlı "referans hedef" gösterilir: geri testte bu kuralla kârla kapanan
                işlemlerin ortanca kazancı (satışı tetiklemez)
Hiçbir kural geri testte kârlı çıkmadıysa (kural.islem.acik false) yeni işlem açılmaz; açık olanlar kuralına göre kapanır.
Bir coinde aynı anda tek işlem; bir işlemin kapandığı çalışmada aynı coin için yenisi açılmaz.
Risk yönetimi: her işlemde sermayenin en fazla %1'i riske atılır → önerilen işlem büyüklüğü
  = sermaye × %1 / (giriş − zarar-durdur) mesafesi (en fazla sermayenin %20'si).
"""
from .ortak import atr_seri, VeriYok

STOP_ATR = 3.0
EN_FAZLA_STOP = 10.0   # zarar-durdur girişten en fazla %10 aşağıda (oynaklık çok artınca stop uzaklaşmasın)
VADE_SAAT = 24
RISK = 1.0             # işlem başına sermayenin en fazla %1'i
EN_FAZLA_POZISYON = 20.0
KOMISYON = 0.2
GECMIS_SAKLA = 2000


def hedef_fiyati(giris, atr_oran, kod):
    """Hedef fiyat: 'y8' → giriş × 1,08; 'a3' → giriş × (1 + 3 × ATR/fiyat). Kod yoksa / tanınmazsa None."""
    if not kod:
        return None
    try:
        k = float(kod[1:])
    except ValueError:
        return None
    if kod[0] == "y":
        return giris * (1 + k / 100)
    if kod[0] == "a" and atr_oran:
        return giris * (1 + k * atr_oran)
    return None


def ayarlar(kural):
    i = (kural or {}).get("islem") or {}
    return {"giris_esigi": i.get("giris_esigi"), "stop_atr": i.get("stop_atr", STOP_ATR),
            "vade_saat": i.get("vade_saat", VADE_SAAT), "komisyon": i.get("komisyon", KOMISYON),
            "cikis": i.get("cikis", "al"), "filtre": i.get("filtre"),
            # kural (geri test sonucu) okunamadıysa yeni işlem AÇILMAZ: eşiksiz her AL işleme dönüşmesin
            "acik": bool(i) and i.get("acik", True),
            "secilen": i.get("secilen"), "hedef": i.get("hedef"), "referans": i.get("referans_hedef_yuzde")}


def pozisyon_yuzdesi(giris, stop):
    """Zarar-durdura değerse sermayenin %1'i kaybedilecek işlem büyüklüğü (sermayenin yüzdesi)."""
    mesafe = (giris - stop) / giris * 100
    return round(min(EN_FAZLA_POZISYON, RISK / mesafe * 100), 1) if mesafe > 0 else 0.0


def trend_ici(gunluk, n=50):
    """Son kapanmış günlük mumun kapanışı n günlük ortalamanın üstünde mi (strateji.btc_trend_durumu ile aynı ölçü)."""
    if len(gunluk) < n:
        return None
    son = [m.c for m in gunluk[-n:]]
    return son[-1] > sum(son) / n


def giris_uygun(karar, kural, btc_trend=None, coin_trend=None):
    """Karar AL, (giriş eşiği varsa) skor en az o kadar ve kuralın istediği trend filtreleri sağlanıyor mu?
    btc_trend: strateji.btc_trend_durumu sonucu ya da None; coin_trend: coin için trend_ici sonucu."""
    k, _, _, sk = karar
    a = ayarlar(kural)
    if not a["acik"] or k != "AL":
        return False
    filtre = (a["filtre"] or "").split("+")
    if "bt" in filtre and not (btc_trend and btc_trend.get("ici")):
        return False
    if "ct" in filtre and not coin_trend:
        return False
    return a["giris_esigi"] is None or (sk is not None and sk >= a["giris_esigi"])


def _kapat(x, neden, fiyat, simdi, tarih):
    x.update(sonuc=neden, cikis=fiyat, bitis=simdi, bitis_tarih=tarih,
             getiri=round((fiyat / x["giris"] - 1) * 100, 2))
    x["net"] = round(x["getiri"] - x.get("komisyon", KOMISYON), 2)
    return x


ADIM = {"15m": 900_000, "1h": 3_600_000}


def yol_mumlari(genel, s, bas_sn, bit_sn):
    """İşlemin girişinden (bas_sn) vade sonuna (bit_sn) kadar TAMAMEN içinde kalan kapanmış mumlar ve adımı (ms).
    Önce 15 dakikalık mumlar denenir (girişten sonraki ilk saat de kontrol edilir, en fazla ~15 dakika kör kalır;
    vade sonrasındaki hareket sayılmaz); 15 dakikalık geçmiş girişe yetişmiyorsa saatlik mumlar."""
    bas, bit = bas_sn * 1000, bit_sn * 1000
    for aralik in ("15m", "1h"):
        try:
            m = genel.veri(s).mumlar(aralik)
        except VeriYok:
            continue
        if not m or (aralik == "15m" and m[0].t > bas):
            continue  # 15 dakikalık geçmiş (~75 saat) girişe yetişmiyor: saatliğe geç
        adim = ADIM[aralik]
        return [x for x in m if x.t >= bas and x.t + adim <= bit], adim
    return [], None


def guncelle(acik, gecmis, durum, genel, simdi, tarih, kural, btc_trend=None):
    """acik: {sembol: işlem}; gecmis: kapanan işlemler listesi; durum: {sembol: (karar, fiyat)} bu çalışmanın
    kararları; btc_trend: strateji.btc_trend_durumu sonucu. Dönüş: (açılanlar, kapananlar)."""
    a = ayarlar(kural)
    kapanan, acilan = [], []
    for s in [s for s, x in acik.items() if "esik" not in x and a["giris_esigi"] is not None]:
        del acik[s]  # giriş eşiği yokken (seçici olmadan) açılmış işlemler sayılmaz
    for s in list(acik):
        x = acik[s]
        neden, fiyat = None, None
        bit = x["zaman"] + x["vade_saat"] * 3600
        yol, adim = yol_mumlari(genel, s, x["zaman"], bit)
        for m in yol:
            if m.l <= x["stop"]:  # aynı mumda ikisi de görüldüyse stop (temkinli, geri testteki gibi)
                neden, fiyat = "STOP", x["stop"]
                break
            if x.get("hedef") and m.h >= x["hedef"]:
                neden, fiyat = "HEDEF", x["hedef"]
                break
        karar, simdi_fiyat = durum.get(s, (None, None))
        if not neden and simdi >= bit:
            neden = "SURE"
            if yol and yol[-1].t + adim > bit - adim:  # vadenin son mumu kapanmışsa onun kapanışı (çalışma gecikse de)
                fiyat = yol[-1].c
        elif not neden and x.get("cikis_kurali", "al") == "al" and karar is not None and karar[0] != "AL":
            neden = "AL_BITTI"
        if neden:
            fiyat = fiyat or simdi_fiyat
            if fiyat is None:
                try:
                    fiyat = genel.veri(s).fiyat()
                except VeriYok:
                    continue  # fiyat yok: bir sonraki çalışmada dene
            kapanan.append(_kapat(acik.pop(s), neden, fiyat, simdi, tarih))
    kapanan_s = {x["sembol"] for x in kapanan}
    for s, (karar, fiyat) in durum.items():
        if s in acik or s in kapanan_s or not fiyat or not giris_uygun(karar, kural, btc_trend, True):
            continue
        try:
            gunluk = genel.veri(s).mumlar("1d")
            atr = atr_seri(gunluk)[-1]
        except VeriYok:
            continue
        if "ct" in (a["filtre"] or "").split("+") and not trend_ici(gunluk):
            continue  # coinin kendisi 50 günlük ortalamanın altında
        if not atr:
            continue
        stop = fiyat - min(a["stop_atr"] * atr, fiyat * EN_FAZLA_STOP / 100)
        if stop <= 0:
            continue
        x = {"sembol": s, "giris": fiyat, "stop": stop, "zaman": simdi, "tarih": tarih, "skor": karar[3],
             "vade_saat": a["vade_saat"], "son_satis": simdi + a["vade_saat"] * 3600, "komisyon": a["komisyon"],
             "stop_yuzde": round((stop / fiyat - 1) * 100, 2), "esik": a["giris_esigi"], "pozisyon": pozisyon_yuzdesi(fiyat, stop),
             "cikis_kurali": a["cikis"]}
        hf = hedef_fiyati(fiyat, atr / fiyat, a["hedef"])
        if hf:
            x.update(hedef=hf, hedef_yuzde=round((hf / fiyat - 1) * 100, 2))
        elif a["referans"]:  # bilgi amaçlı: satışı tetiklemez
            x.update(ref_hedef=fiyat * (1 + a["referans"] / 100), ref_hedef_yuzde=a["referans"])
        acik[s] = x
        acilan.append(x)
    gecmis.extend(kapanan)
    del gecmis[:-GECMIS_SAKLA]
    return acilan, kapanan


def istatistik(gecmis):
    if not gecmis:
        return {"adet": 0}
    n = len(gecmis)
    return {"adet": n, "kazanan": round(sum(1 for x in gecmis if x["net"] > 0) / n * 100, 1),
            "ort_net": round(sum(x["net"] for x in gecmis) / n, 2),
            "toplam_net": round(sum(x["net"] for x in gecmis), 2),
            "stop": sum(1 for x in gecmis if x["sonuc"] == "STOP")}
