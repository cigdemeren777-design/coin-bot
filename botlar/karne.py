"""AL / BEKLE kararı ve sinyal karnesi.

Karar: botların görüşlerinden çıkarılır — eşit kural (uyarı 2, görüş 1 puan), geri testte ölçülen ağırlıklar ya da
BTC rejimine (boğa / ayı) göre ayrı öğrenilmiş ağırlıklar (geritest.py dönem dönem sınayıp en iyisini seçer).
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
    agirlik = kural.get("agirlik")
    sk = round(skor(tum, agirlik), 2) if agirlik else None
    if sk is not None and al.get("secilen") == "agirlikli":
        return ("AL" if sk >= al["esik"] else "BEKLE"), y, a, sk
    return ("AL" if esit_al(y, a) else "BEKLE"), y, a, sk


def agirlikli_mi(kural):
    """AL kararı geri testte öğrenilmiş bir skorla mı veriliyor (ağırlıklı ya da rejime göre ağırlıklı)?"""
    return ((kural or {}).get("al") or {}).get("secilen") in ("agirlikli", "rejimli")


def katkilar(gecerli, kural=None, piyasa=None):
    """Ağırlıklı skorun dökümü: (rejimin kendi etkisi, [{"no", "kod", "agirlik"}] — yalnız sıfırdan farklı katkılar,
    etkisi büyükten küçüğe). Toplamları karar()'daki skora eşittir. Skor kullanılmıyorsa (0.0, [])."""
    kural = kural or {}
    tum = {**(piyasa or {}), **gecerli}
    taban, agirlik = 0.0, kural.get("agirlik") or {}
    if (kural.get("al") or {}).get("secilen") == "rejimli" and kural.get("rejim"):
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


MODEL_SURUMU = "pr53-v2"


def kimlik(kural):
    import hashlib
    import json
    kural = kural or {}
    model = kural.get("model_surumu", "legacy")
    icerik = {k: v for k, v in kural.items() if k != "kural_id"}
    ozet = hashlib.sha256(json.dumps(icerik, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {"model_surumu": model, "kural_id": ozet}


def grup(k):
    return (k.get("model_surumu", "legacy"), k.get("kural_id", "legacy"),
            k.get("hedef_atr"), k.get("stop_atr"))


def grupla(kayitlar, hesapla):
    gruplar = {}
    for k in kayitlar:
        gruplar.setdefault(grup(k), []).append(k)
    anahtarlar = ("model_surumu", "kural_id", "hedef_atr", "stop_atr")
    sonuc = []
    for anahtar, liste in sorted(gruplar.items(), key=lambda a: a[1][-1]["zaman"], reverse=True):
        ozet = hesapla(liste)
        ozet.pop("son", None)
        ozet.pop("semboller", None)
        sonuc.append({**dict(zip(anahtarlar, anahtar)), **ozet})
    return sonuc


def tekrar(son, karar, simdi, kimlik, vade=VADE_SN):
    return (son is not None and son["karar"] == karar and simdi - son["zaman"] < vade
            and grup(son) == grup(kimlik))


def _dogru_mu(k, degisim):
    if k == "AL":
        return degisim > 0
    if k == "SAT":
        return degisim < 0
    return abs(degisim) <= BEKLE_BANDI


def degerlendir(kayitlar, fiyatlar, simdi, genel=None):
    """Vadesi dolan kayıtları güncel fiyatla değerlendirir. fiyatlar: {sembol: fiyat}."""
    for k in kayitlar:
        if k.get("sonuc") is not None or simdi - k["zaman"] < VADE_SN:
            continue
        if genel is None or k.get("model_surumu") != MODEL_SURUMU:
            f = fiyatlar.get(k["sembol"])
        else:
            from .ortak import VeriYok
            hedef = int((k["zaman"] + VADE_SN - 3600) * 1000)
            try:
                f = next((m.c for m in genel.veri(k["sembol"]).mumlar("1h") if m.t == hedef), None)
            except VeriYok:
                f = None
        if not f:
            continue
        d = (f - k["fiyat"]) / k["fiyat"] * 100
        k["sonuc"] = _dogru_mu(k["karar"], d)
        k["degisim"] = round(d, 2)
        k["bitis_fiyat"] = f
        if k.get("model_surumu") == MODEL_SURUMU and k["karar"] == "AL":
            from .icra import Kosullar
            k["net_getiri"] = Kosullar(**k.get("maliyet", {})).net(k["fiyat"], f)


def kaydet(kayitlar, sembol, k, fiyat, simdi, zaman_yazi, kural_adi="esit", model=None):
    """Karar değiştiyse ya da son kayıttan 24 saat geçtiyse yeni sinyal kaydeder. Dönüş: önceki karar.
    kural_adi: kararı veren kural (esit/agirlikli/rejimli) — karne her kuralı ayrı ölçebilsin diye saklanır."""
    son = next((x for x in reversed(kayitlar) if x["sembol"] == sembol), None)
    if tekrar(son, k, simdi, model or {}) and son.get("kural", "esit") == kural_adi:
        return son["karar"]
    kayitlar.append({"sembol": sembol, "karar": k, "fiyat": fiyat, "zaman": simdi, "tarih": zaman_yazi,
                     "sonuc": None, "kural": kural_adi, **(model or {})})
    del kayitlar[:-KAYIT_SAKLA]
    return son["karar"] if son else None


def istatistik(kayitlar, kural_adi=None, model=None):
    """kural_adi verilirse yalnızca o kuralın kararları sayılır (kural değişince eski kararlar karışmasın)."""
    if kural_adi:
        kayitlar = [k for k in kayitlar if k.get("kural", "esit") == kural_adi]
    if model is not None:
        kayitlar = [k for k in kayitlar if grup(k) == grup(model)]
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
            net = [x["net_getiri"] for x in liste if "net_getiri" in x]
            o["ort_net_getiri"] = round(sum(net) / len(net), 4) if net else None
        out["kararlar"][kr] = o
    for s in sorted({k["sembol"] for k in biten}):
        out["semboller"][s] = ozet([k for k in biten if k["sembol"] == s and k["karar"] != "BEKLE"])
    out["bekleyen"] = sum(1 for k in kayitlar if k.get("sonuc") is None)
    out["son"] = list(reversed(kayitlar[-30:]))
    out["kural"] = kural_adi
    return out
