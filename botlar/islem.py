"""AL işlem takibi: güçlü AL çıkan coin için alış, satış ve acil zarar-durdur (gerçek işlem yapılmaz, yalnızca bilgi).

Kural geri testteki işlem simülasyonuyla aynıdır (geritest.islem_simulasyonu):
  Alış          karar AL ve skor, AL kararlarının en güçlü %30'unda (geri testte öğrenilen giriş eşiği)
  Satış         karar AL'dan çıkınca, ya da en geç 24 saat sonra
  Zarar-durdur  giriş − 3 × günlük ATR, ama en fazla %10 aşağıda (acil durum; fiyat buraya inerse hemen sat)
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


def ayarlar(kural):
    i = (kural or {}).get("islem") or {}
    return {"giris_esigi": i.get("giris_esigi"), "stop_atr": i.get("stop_atr", STOP_ATR),
            "vade_saat": i.get("vade_saat", VADE_SAAT), "komisyon": i.get("komisyon", KOMISYON)}


def pozisyon_yuzdesi(giris, stop):
    """Zarar-durdura değerse sermayenin %1'i kaybedilecek işlem büyüklüğü (sermayenin yüzdesi)."""
    mesafe = (giris - stop) / giris * 100
    return round(min(EN_FAZLA_POZISYON, RISK / mesafe * 100), 1) if mesafe > 0 else 0.0


def giris_uygun(karar, kural):
    """Karar AL ve (giriş eşiği varsa) skor en az o kadar mı?"""
    k, _, _, sk = karar
    esik = ayarlar(kural)["giris_esigi"]
    return k == "AL" and (esik is None or (sk is not None and sk >= esik))


def _kapat(x, neden, fiyat, simdi, tarih):
    x.update(sonuc=neden, cikis=fiyat, bitis=simdi, bitis_tarih=tarih,
             getiri=round((fiyat / x["giris"] - 1) * 100, 2))
    x["net"] = round(x["getiri"] - x.get("komisyon", KOMISYON), 2)
    return x


def guncelle(acik, gecmis, durum, genel, simdi, tarih, kural):
    """acik: {sembol: işlem}; gecmis: kapanan işlemler listesi; durum: {sembol: (karar, fiyat)} bu çalışmanın
    kararları. Dönüş: (açılanlar, kapananlar)."""
    a = ayarlar(kural)
    kapanan, acilan = [], []
    for s in [s for s, x in acik.items() if "esik" not in x and a["giris_esigi"] is not None]:
        del acik[s]  # giriş eşiği yokken (seçici olmadan) açılmış işlemler sayılmaz
    for s in list(acik):
        x = acik[s]
        neden, fiyat = None, None
        try:
            for m in genel.veri(s).mumlar("1h"):
                if m.t >= x["zaman"] * 1000 and m.t < (x["zaman"] + x["vade_saat"] * 3600) * 1000 and m.l <= x["stop"]:
                    neden, fiyat = "STOP", x["stop"]
                    break
        except VeriYok:
            pass
        karar, simdi_fiyat = durum.get(s, (None, None))
        if not neden and simdi - x["zaman"] >= x["vade_saat"] * 3600:
            neden = "SURE"
        elif not neden and karar is not None and karar[0] != "AL":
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
        if s in acik or s in kapanan_s or not fiyat or not giris_uygun(karar, kural):
            continue
        try:
            atr = atr_seri(genel.veri(s).mumlar("1d"))[-1]
        except VeriYok:
            continue
        if not atr:
            continue
        stop = fiyat - min(a["stop_atr"] * atr, fiyat * EN_FAZLA_STOP / 100)
        if stop <= 0:
            continue
        x = {"sembol": s, "giris": fiyat, "stop": stop, "zaman": simdi, "tarih": tarih, "skor": karar[3],
             "vade_saat": a["vade_saat"], "son_satis": simdi + a["vade_saat"] * 3600, "komisyon": a["komisyon"],
             "stop_yuzde": round((stop / fiyat - 1) * 100, 2), "esik": a["giris_esigi"], "pozisyon": pozisyon_yuzdesi(fiyat, stop)}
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
