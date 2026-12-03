"""AL / BEKLE kararı ve sinyal karnesi.

Karar: botların görüşlerinden çıkarılır — eşit kural (uyarı 2, görüş 1 puan) ya da geri testte ölçülen
ağırlıklar (geritest.py hangisi geçmişte daha iyiyse onu seçer).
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


def kod(s):
    """Botun görüşünü tek harfe çevirir: U/D = yükseliş/düşüş uyarısı, u/d = yalnızca görüş, None = görüş yok."""
    g = s.gorus
    if not g:
        return None
    k = "U" if g == "yukari" else "D"
    return k if s.uyari else k.lower()


def skor(sonuclar, agirlik):
    """Geri testte ölçülen ağırlıklarla toplam puan (yükseliş olasılığına katkıların toplamı, yüzde puan)."""
    t = 0.0
    for no, s in sonuclar.items():
        k = kod(s) if no != 70 else None
        if k:
            t += agirlik.get(str(no), {}).get(k, 0.0)
    return t


def esit_puan(gecerli):
    puan = {"yukari": 0, "asagi": 0}
    for no, s in gecerli.items():
        if no != 70 and s.gorus:
            puan[s.gorus] += 2 if s.uyari else 1
    return puan["yukari"], puan["asagi"]


def esit_al(y, a):
    return y + a >= EN_AZ_PUAN and y / (y + a) >= AL_ORANI


def karar(gecerli, kural=None, piyasa=None):
    """
    gecerli: {no: Sonuc} coin botları (denetçinin susturduğu botlar çıkarılmış); piyasa: genel botlar.
    kural: geri testin seçtiği kural (geritest.json). Yoksa ya da 'esit' seçildiyse eski kural: uyarı 2, görüş 1 puan,
    yükseliş payı %70 ve en az 6 puan → AL. 'agirlikli' seçildiyse geçmişte işe yarayan botların ağırlıklı puanı eşiği
    geçerse AL. SAT kararı kullanılmıyor (yalnızca spot alım): düşüş görüşü BEKLE sayılır.
    Dönüş: (karar, yükseliş puanı, düşüş puanı, ağırlıklı skor veya None)
    """
    y, a = esit_puan(gecerli)
    agirlik = (kural or {}).get("agirlik")
    sk = round(skor({**(piyasa or {}), **gecerli}, agirlik), 2) if agirlik else None
    al = (kural or {}).get("al") or {}
    if sk is not None and al.get("secilen") == "agirlikli":
        return ("AL" if sk >= al["esik"] else "BEKLE"), y, a, sk
    return ("AL" if esit_al(y, a) else "BEKLE"), y, a, sk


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


def kaydet(kayitlar, sembol, k, fiyat, simdi, zaman_yazi, kural_adi="esit"):
    """Karar değiştiyse ya da son kayıttan 24 saat geçtiyse yeni sinyal kaydeder. Dönüş: önceki karar.
    kural_adi: kararı veren kural (esit/agirlikli) — karne her kuralı ayrı ölçebilsin diye saklanır."""
    son = next((x for x in reversed(kayitlar) if x["sembol"] == sembol), None)
    if son and son["karar"] == k and simdi - son["zaman"] < VADE_SN and son.get("kural", "esit") == kural_adi:
        return son["karar"]
    kayitlar.append({"sembol": sembol, "karar": k, "fiyat": fiyat, "zaman": simdi, "tarih": zaman_yazi,
                     "sonuc": None, "kural": kural_adi})
    del kayitlar[:-KAYIT_SAKLA]
    return son["karar"] if son else None


def istatistik(kayitlar, kural_adi=None):
    """kural_adi verilirse yalnızca o kuralın kararları sayılır (kural değişince eski kararlar karışmasın)."""
    if kural_adi:
        kayitlar = [k for k in kayitlar if k.get("kural", "esit") == kural_adi]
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
    out["kural"] = kural_adi
    return out
