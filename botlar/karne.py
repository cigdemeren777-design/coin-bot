"""AL / SAT / BEKLE kararı ve sinyal karnesi.

Karar: botların görüş puanlarından (uyarı 2 puan, sadece görüş 1 puan) çıkarılır.
Karne: her yeni karar o anki fiyatla kaydedilir; 24 saat sonra fiyata bakılıp doğru/yanlış not edilir.
  AL    doğru: 24 saatte fiyat yükseldi
  SAT   doğru: 24 saatte fiyat düştü
  BEKLE doğru: 24 saatte fiyat ±%2'den fazla oynamadı (beklemek kaçırılmış bir şeye mal olmadı)
"""
VADE_SN = 24 * 3600
BEKLE_BANDI = 2.0       # %
EN_AZ_PUAN = 6          # bundan az görüş varsa kesin karar verilmez
AL_ORANI, SAT_ORANI = 0.7, 0.3
KAYIT_SAKLA = 30000
DENETIM_EN_AZ = 20      # isabet denetimi için gereken en az değerlendirilmiş AL/SAT


def karar(gecerli):
    """gecerli: {no: Sonuc} (denetçinin susturduğu botlar çıkarılmış). Dönüş: (karar, yükseliş puanı, düşüş puanı)."""
    puan = {"yukari": 0, "asagi": 0}
    for no, s in gecerli.items():
        if no != 70 and s.gorus:
            puan[s.gorus] += 2 if s.uyari else 1
    y, a = puan["yukari"], puan["asagi"]
    if y + a < EN_AZ_PUAN:
        return "BEKLE", y, a
    oran = y / (y + a)
    if oran >= AL_ORANI:
        return "AL", y, a
    # SAT kararı kullanılmıyor (yalnızca spot alım): düşüş görüşü BEKLE sayılır
    return "BEKLE", y, a


def _dogru_mu(k, degisim):
    if k == "AL":
        return degisim > 0
    if k == "SAT":
        return degisim < 0
    return abs(degisim) <= BEKLE_BANDI


def degerlendir(kayitlar, fiyatlar, simdi):
    """Vadesi dolan kayıtları güncel fiyatla değerlendirir. fiyatlar: {sembol: fiyat}."""
    for k in kayitlar:
        if k.get("sonuc") is not None or simdi - k["zaman"] < VADE_SN:
            continue
        f = fiyatlar.get(k["sembol"])
        if not f:
            continue
        d = (f - k["fiyat"]) / k["fiyat"] * 100
        k["sonuc"] = _dogru_mu(k["karar"], d)
        k["degisim"] = round(d, 2)
        k["bitis_fiyat"] = f


def kaydet(kayitlar, sembol, k, fiyat, simdi, zaman_yazi):
    """Karar değiştiyse ya da son kayıttan 24 saat geçtiyse yeni sinyal kaydeder. Dönüş: önceki karar."""
    son = next((x for x in reversed(kayitlar) if x["sembol"] == sembol), None)
    if son and son["karar"] == k and simdi - son["zaman"] < VADE_SN:
        return son["karar"]
    kayitlar.append({"sembol": sembol, "karar": k, "fiyat": fiyat, "zaman": simdi, "tarih": zaman_yazi,
                     "sonuc": None})
    del kayitlar[:-KAYIT_SAKLA]
    return son["karar"] if son else None


def istatistik(kayitlar):
    biten = [k for k in kayitlar if k.get("sonuc") is not None]

    def ozet(liste):
        n = len(liste)
        dogru = sum(1 for k in liste if k["sonuc"])
        return {"adet": n, "dogru": dogru, "isabet": round(dogru / n * 100, 1) if n else None}
    out = {"toplam": ozet([k for k in biten if k["karar"] != "BEKLE"]), "kararlar": {}, "semboller": {}}
    for kr in ("AL", "SAT", "BEKLE"):
        liste = [k for k in biten if k["karar"] == kr]
        o = ozet(liste)
        if kr != "BEKLE" and liste:  # sinyal yönünde ortalama getiri
            yonlu = [k["degisim"] if kr == "AL" else -k["degisim"] for k in liste]
            o["ort_getiri"] = round(sum(yonlu) / len(yonlu), 2)
        out["kararlar"][kr] = o
    for s in sorted({k["sembol"] for k in biten}):
        out["semboller"][s] = ozet([k for k in biten if k["sembol"] == s and k["karar"] != "BEKLE"])
    out["bekleyen"] = sum(1 for k in kayitlar if k.get("sonuc") is None)
    out["son"] = list(reversed(kayitlar[-30:]))
    return out
