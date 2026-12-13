"""AL / BEKLE kararı ve sinyal karnesi.

Karar: botların görüşlerinden çıkarılır — eşit kural (uyarı 2, görüş 1 puan), geri testte ölçülen ağırlıklar,
BTC rejimine (boğa / ayı) göre ayrı öğrenilmiş ağırlıklar ya da tüm botları birlikte öğrenen ortak model
(geritest.py dönem dönem sınayıp en iyisini seçer).
Karne: her yeni karar o anki fiyatla kaydedilir; 24 saat sonra fiyata bakılıp doğru/yanlış not edilir.
  AL    doğru: 24 saatte fiyat yükseldi
  SAT   doğru: 24 saatte fiyat düştü
  BEKLE doğru: 24 saatte fiyat ±%2'den fazla oynamadı (beklemek kaçırılmış bir şeye mal olmadı)
"""
import math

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
    katkilar = []
    for no, s in sonuclar.items():
        k = kod(s) if no != 70 else None
        if k:
            katkilar.append(agirlik.get(str(no), {}).get(k, 0.0))
    return math.fsum(katkilar)


def esit_puan(gecerli):
    puan = {"yukari": 0, "asagi": 0}
    for no, s in gecerli.items():
        if no != 70 and s.gorus:
            puan[s.gorus] += 2 if s.uyari else 1
    return puan["yukari"], puan["asagi"]


def esit_al(y, a):
    return y + a >= EN_AZ_PUAN and y / (y + a) >= AL_ORANI


REJIM_BOTU = 73  # BTC piyasa rejimi (boğa / ayı)


def rejim(gecerli):
    """BTC piyasa rejimi botunun görüşü: 'yukari' (boğa), 'asagi' (ayı) ya da 'yok' (kararsız / veri yok)."""
    s = gecerli.get(REJIM_BOTU)
    return (s.gorus if s else None) or "yok"


def rejimli_skor(sonuclar, kural, rj):
    """Rejime göre ağırlıklı skor: o rejim için ayrı öğrenilmiş ağırlıklar + rejimin kendi etkisi.
    Rejim için yeterli geçmiş yoksa genel ağırlıklar kullanılır."""
    r = kural.get("rejim") or {}
    agirlik = (r.get("agirlik") or {}).get(rj)
    if agirlik is None:
        return skor(sonuclar, kural.get("agirlik") or {})
    return (r.get("taban") or {}).get(rj, 0.0) + skor(sonuclar, agirlik)


def karar(gecerli, kural=None, piyasa=None):
    """
    gecerli: {no: Sonuc} coin botları (denetçinin susturduğu botlar çıkarılmış); piyasa: genel botlar.
    kural: geri testin seçtiği kural (geritest.json). Yoksa ya da 'esit' seçildiyse eski kural: uyarı 2, görüş 1 puan,
    yükseliş payı %70 ve en az 6 puan → AL. 'agirlikli' seçildiyse geçmişte işe yarayan botların ağırlıklı puanı eşiği
    geçerse AL. 'rejimli' seçildiyse ağırlıklar BTC'nin boğa / ayı rejimine göre ayrı öğrenilmiştir.
    SAT kararı kullanılmıyor (yalnızca spot alım): düşüş görüşü BEKLE sayılır.
    Dönüş: (karar, yükseliş puanı, düşüş puanı, skor veya None) — skor, kullanılan kuralın skorudur
    (eşit kuralda bilgi için genel ağırlıklı skor).
    """
    y, a = esit_puan(gecerli)
    kural = kural or {}
    al = kural.get("al") or {}
    tum = {**(piyasa or {}), **gecerli}
    if al.get("secilen") == "rejimli" and kural.get("rejim"):
        sk = round(rejimli_skor(tum, kural, rejim(gecerli)), 2)
        return ("AL" if sk >= al["esik"] else "BEKLE"), y, a, sk
    if al.get("secilen") == "ortak" and kural.get("ortak"):
        o = kural["ortak"]
        sk = round(o.get("taban", 0.0) + skor(tum, o.get("agirlik") or {}), 2)
        return ("AL" if sk >= al["esik"] else "BEKLE"), y, a, sk
    agirlik = kural.get("agirlik")
    sk = round(skor(tum, agirlik), 2) if agirlik else None
    if sk is not None and al.get("secilen") == "agirlikli":
        return ("AL" if sk >= al["esik"] else "BEKLE"), y, a, sk
    return ("AL" if esit_al(y, a) else "BEKLE"), y, a, sk


def agirlikli_mi(kural):
    """AL kararı geri testte öğrenilmiş bir skorla mı veriliyor (ağırlıklı ya da rejime göre ağırlıklı)?"""
    return ((kural or {}).get("al") or {}).get("secilen") in ("agirlikli", "rejimli", "ortak")


def katkilar(gecerli, kural=None, piyasa=None):
    """Ağırlıklı skorun dökümü: (rejimin kendi etkisi, [{"no", "kod", "agirlik"}] — yalnız sıfırdan farklı katkılar,
    etkisi büyükten küçüğe). Toplamları karar()'daki skora eşittir. Skor kullanılmıyorsa (0.0, [])."""
    kural = kural or {}
    tum = {**(piyasa or {}), **gecerli}
    taban, agirlik = 0.0, kural.get("agirlik") or {}
    secilen = (kural.get("al") or {}).get("secilen")
    if secilen == "ortak" and kural.get("ortak"):
        taban, agirlik = kural["ortak"].get("taban", 0.0), kural["ortak"].get("agirlik") or {}
    elif secilen == "rejimli" and kural.get("rejim"):
        r, rj = kural["rejim"], rejim(gecerli)
        if (r.get("agirlik") or {}).get(rj) is not None:
            taban, agirlik = (r.get("taban") or {}).get(rj, 0.0), r["agirlik"][rj]
    out = []
    for no, s in tum.items():
        k = kod(s) if no != 70 else None
        w = agirlik.get(str(no), {}).get(k, 0.0) if k else 0.0
        if w:
            out.append({"no": no, "kod": k, "agirlik": round(w, 2)})
    out.sort(key=lambda x: (-abs(x["agirlik"]), x["no"]))
    return round(taban, 2), out


def _dogru_mu(k, degisim):
    if k == "AL":
        return degisim > 0
    if k == "SAT":
        return degisim < 0
    return abs(degisim) <= BEKLE_BANDI


def degerlendir(kayitlar, fiyatlar, simdi, vade_fiyati=None):
    """Vadesi dolan kayıtları güncel fiyatla değerlendirir. fiyatlar: {sembol: fiyat}."""
    for k in kayitlar:
        if k.get("sonuc") is not None or simdi - k["zaman"] < VADE_SN:
            continue
        if vade_fiyati is not None:
            fiyat = vade_fiyati(k["sembol"], k["zaman"] + VADE_SN)
            if not fiyat:
                continue
            f, an = fiyat
            k["olcum_sn"] = an
        else:
            f = fiyatlar.get(k["sembol"])
        if not f or not k.get("fiyat"):
            continue
        d = (f - k["fiyat"]) / k["fiyat"] * 100
        k["sonuc"] = _dogru_mu(k["karar"], d)
        k["degisim"] = round(d, 2)
        k["bitis_fiyat"] = f


def kaydet(kayitlar, sembol, k, fiyat, simdi, zaman_yazi, kural_adi="esit"):
    """Karar değiştiyse ya da son kayıttan 24 saat geçtiyse yeni sinyal kaydeder. Dönüş: önceki karar.
    kural_adi: kararı veren kural (esit/agirlikli/rejimli) — karne her kuralı ayrı ölçebilsin diye saklanır."""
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
