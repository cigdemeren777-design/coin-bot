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
Kâğıt işlemlerde stop mesafesi ve ücret üzerinden işlem başına %1, toplam %2 planlı risk bütçesi kullanılır.
Fiyat boşluğunda gerçekleşen kayıp daha büyük olabilir. Bu kayıtlar günlük stratejinin portföyünden ayrıdır.
"""
import datetime
import math

from .ortak import atr_seri, VeriYok
from .radar import pozitif, net

STOP_ATR = 3.0
EN_FAZLA_STOP = 10.0   # zarar-durdur girişten en fazla %10 aşağıda (oynaklık çok artınca stop uzaklaşmasın)
VADE_SAAT = 24
RISK = 1.0             # stop seviyesinde varsayılan risk, fiyat boşluğunda aşılabilir
TOPLAM_RISK = 2.0      # aynı anda açık kâğıt işlemlerin varsayılan risk bütçesi
EN_FAZLA_POZISYON = 20.0
KOMISYON = 0.2
GECMIS_SAKLA = 2000


def hedef_fiyati(giris, atr_oran, kod):
    """Hedef fiyat: 'y8' → giriş × 1,08; 'a3' → giriş × (1 + 3 × ATR/fiyat). Kod yoksa / tanınmazsa None."""
    if not isinstance(kod, str) or len(kod) < 2 or not pozitif(giris):
        return None
    try:
        k = float(kod[1:])
    except ValueError:
        return None
    if not pozitif(k):
        return None
    if kod[0] == "y":
        return giris * (1 + k / 100)
    if kod[0] == "a" and atr_oran:
        return giris * (1 + k * atr_oran)
    return None


def ayarlar(kural):
    i = (kural or {}).get("islem") or {}
    if not isinstance(i, dict):
        i = {}
    kom = i.get("komisyon", KOMISYON)
    gecerli = (pozitif(i.get("giris_esigi")) and pozitif(i.get("stop_atr", STOP_ATR))
               and i.get("vade_saat", VADE_SAAT) in (24, 72)
               and i.get("cikis", "al") in ("al", "sure")
               and i.get("filtre") in (None, "bt", "ct", "bt+ct")
               and type(kom) in (int, float) and 0 <= kom < 100
               and (not i.get("hedef") or hedef_fiyati(1., .01, i["hedef"]) is not None))
    return {"giris_esigi": i.get("giris_esigi"), "stop_atr": i.get("stop_atr", STOP_ATR),
            "vade_saat": i.get("vade_saat", VADE_SAAT), "komisyon": i.get("komisyon", KOMISYON),
            "cikis": i.get("cikis", "al"), "filtre": i.get("filtre"),
            # kural (geri test sonucu) okunamadıysa yeni işlem AÇILMAZ: eşiksiz her AL işleme dönüşmesin
            "acik": gecerli and i.get("acik", True) is True, "deney": True,
            "secilen": i.get("secilen"), "hedef": i.get("hedef"), "referans": i.get("referans_hedef_yuzde")}


def pozisyon_yuzdesi(giris, stop, komisyon=KOMISYON, risk=RISK):
    """İki tarafın giderini de içerir. Üst sınır aşılmasın diye aşağı yuvarlanır."""
    if not pozitif(giris) or not pozitif(stop) or stop >= giris or risk <= 0:
        return 0.
    mesafe = -net(giris, stop, komisyon / 200)
    return math.floor(10 * min(EN_FAZLA_POZISYON, 100*risk/mesafe)) / 10


def kalan_butce(acik):
    tutar = risk = 0.
    for x in acik.values():
        pay = x.get("pozisyon", EN_FAZLA_POZISYON)
        tutar += pay
        risk += pay * max(0, -net(x["giris"], x["stop"], x.get("komisyon", KOMISYON)/200)) / 100
    return max(0., 100-tutar), max(0., TOPLAM_RISK-risk)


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
    return pozitif(sk) and sk >= a["giris_esigi"]


def _kapat(x, neden, fiyat, simdi, tarih):
    x.update(sonuc=neden, cikis=fiyat, bitis=simdi, bitis_tarih=tarih,
             getiri=round((fiyat / x["giris"] - 1) * 100, 2))
    x["net"] = round(net(x["giris"], fiyat, x.get("komisyon", KOMISYON)/200), 2)
    return x


ADIM = {"15m": 900_000, "1h": 3_600_000}


def yol_mumlari(genel, s, bas_sn, bit_sn):
    """İşlemin girişinden (bas_sn) vade sonuna (bit_sn) kadar TAMAMEN içinde kalan kapanmış mumlar ve adımı (ms).
    Önce 15 dakikalık mumlar denenir (girişten sonraki ilk saat de kontrol edilir, en fazla ~15 dakika kör kalır;
    vade sonrasındaki hareket sayılmaz); 15 dakikalık geçmiş girişe yetişmiyorsa saatlik mumlar."""
    bas, bit = bas_sn*1000, bit_sn*1000
    for aralik in ("15m", "1h"):
        adim = ADIM[aralik]
        ilk = math.ceil(bas/adim)*adim
        son = math.floor(bit/adim)*adim
        if ilk >= son:
            continue
        try:
            m = genel.veri(s).mumlar(aralik)
        except VeriYok:
            continue
        yol = [x for x in (m or []) if ilk <= x.t < son]
        if len(yol) == (son-ilk)//adim and all(x.t == ilk + i*adim for i, x in enumerate(yol)):
            return yol, adim
    return [], None


def guncelle(acik, gecmis, durum, genel, simdi, tarih, kural, btc_trend=None, eksikler=None):
    """acik: {sembol: işlem}; gecmis: kapanan işlemler listesi; durum: {sembol: (karar, fiyat)} bu çalışmanın
    kararları; btc_trend: strateji.btc_trend_durumu sonucu. Dönüş: (açılanlar, kapananlar)."""
    a = ayarlar(kural)
    kapanan, acilan = [], []
    for s in list(acik):
        x = acik[s]
        neden, fiyat, bitis = None, None, simdi
        bit = x["zaman"] + x["vade_saat"] * 3600
        yol, adim = yol_mumlari(genel, s, x["zaman"], min(simdi, bit))
        if not yol and simdi >= x["zaman"] + 1800:
            # İşlem ertelenir. Bugünkü fiyat, geçmişteki vade kapanışı yerine geçmez.
            x["veri_bekliyor"] = True
            if eksikler is not None and simdi > bit + 7*86400:
                eksikler.append({**acik.pop(s), "neden": "yol eksik", "tespit": simdi})
                del eksikler[:-500]
            continue
        x.pop("veri_bekliyor", None)
        for m in yol:
            if m.l <= x["stop"]:  # Aynı mumda hedefe de değse stop. Aşağı boşlukta kötü açılış.
                neden, fiyat = "STOP", min(m.o, x["stop"])
            elif x.get("hedef") and m.h >= x["hedef"]:
                neden, fiyat = "HEDEF", x["hedef"]
            if neden:
                bitis = (m.t + adim) / 1000
                break
        karar, simdi_fiyat = durum.get(s, (None, None))
        if not neden and simdi >= bit and yol:
            neden, fiyat, bitis = "SURE", yol[-1].c, bit
            x["fiyat_zamani"] = (yol[-1].t + adim)/1000
        elif (not neden and simdi < bit and x.get("cikis_kurali", "al") == "al" and karar is not None
              and karar[0] != "AL" and pozitif(simdi_fiyat)):
            neden, fiyat = "AL_BITTI", simdi_fiyat
        if neden:
            x["tespit"] = simdi
            ts = datetime.datetime.fromtimestamp(bitis, datetime.timezone.utc).isoformat(timespec="seconds")
            kapanan.append(_kapat(acik.pop(s), neden, fiyat, bitis, ts))
    kapanan_s = {x["sembol"] for x in kapanan}
    sirali = sorted(durum.items(), key=lambda t: (-(t[1][0][3] or 0), t[0]))
    for s, (karar, fiyat) in sirali:
        if s in acik or s in kapanan_s or not pozitif(fiyat) or not giris_uygun(karar, kural, btc_trend, True):
            continue
        try:
            gunluk = genel.veri(s).mumlar("1d")
            atr = atr_seri(gunluk)[-1] if gunluk else None
        except VeriYok:
            continue
        if "ct" in (a["filtre"] or "").split("+") and not trend_ici(gunluk):
            continue  # coinin kendisi 50 günlük ortalamanın altında
        if not pozitif(atr):
            continue
        stop = fiyat - min(a["stop_atr"] * atr, fiyat * EN_FAZLA_STOP / 100)
        kalan, risk = kalan_butce(acik)
        boyut = min(math.floor(kalan*10)/10, pozisyon_yuzdesi(fiyat, stop, a["komisyon"], min(risk, RISK)))
        if boyut < .1:
            continue
        x = {"sembol": s, "giris": fiyat, "stop": stop, "zaman": simdi, "tarih": tarih, "skor": karar[3],
             "vade_saat": a["vade_saat"], "son_satis": simdi + a["vade_saat"] * 3600, "komisyon": a["komisyon"],
             "stop_yuzde": round((stop / fiyat - 1) * 100, 2), "esik": a["giris_esigi"], "pozisyon": boyut,
             "cikis_kurali": a["cikis"]}
        hf = hedef_fiyati(fiyat, atr / fiyat, a["hedef"])
        if hf:
            x.update(hedef=hf, hedef_yuzde=round((hf / fiyat - 1) * 100, 2))
        elif pozitif(a["referans"]):  # bilgi amaçlı: satışı tetiklemez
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
