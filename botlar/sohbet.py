"""Botlar arası sohbet: gözlem paylaşma, katılma/itiraz, birbirine soru sorma ve özet.

Yapay zekâ kullanılmaz; her bot kendi ölçümüne dayanarak konuşur, bu yüzden ücretsizdir.
"""

KATEGORI = ["Fiyat", "Trend", "Momentum", "Volatilite", "Hacim", "Emir defteri", "Piyasa", "Göreli güç", "Vadeli işlem"]
YON_SOZ = {"yukari": "yükseliş", "asagi": "düşüş"}
ZIT = {"yukari": "asagi", "asagi": "yukari"}
EN_FAZLA_CEVAP = 3  # bir bot bir sohbette en fazla kaç kez başkasına cevap verir


def kategori(no):
    """0 fiyat, 1 trend, 2 momentum, 3 volatilite, 4 hacim, 5 emir defteri, 6 piyasa, 7 göreli güç, 8 vadeli işlem."""
    if no == 81:
        return 6  # piyasa genişliği
    return 8 if no >= 76 else (no - 1) // 10


def _msg(no, tur, metin, kime=None):
    return {"no": no, "kime": kime, "tur": tur, "metin": metin}


# (soran botlar, cevaplayan bot, soru, cevabı yorumlayan fonksiyon, cevabın kaynağı "sembol"/"piyasa")
def _hacim_yorum(s):
    if s.uyari:
        return "Evet, hacim normalin çok üstünde — bu hareket güçlü görünüyor."
    return "Hayır, hacim olağan seviyede — sahte kırılım olabilir, teyit bekleyin."


def _adx_yorum(s):
    if s.uyari:
        return "Trend yeni güçleniyor; aşırı bölge uzun sürebilir, erken dönüş beklemeyin."
    return "Yeni bir güçlü trend başlangıcı görmüyorum; aşırı bölgeden dönüş daha olası."


def _gorus_yorum(s):
    g = s.gorus
    if g:
        return f"Benim tarafım {YON_SOZ[g]} yönünde."
    return "Benim tarafımda belirgin bir yön yok."


def _korku_yorum(s):
    return "Piyasa duygusu uç noktada, bu hareket duyguyla büyüyebilir." if s.uyari else "Genel duygu dengeli."


def _btc_yorum(s):
    return "Bu coin BTC'den ayrışıyor, hareket kendine özgü." if s.uyari else "Hareket büyük ölçüde BTC ile birlikte."


SORULAR = [
    ({3, 4, 5, 6, 8, 31, 32, 36, 39}, 41, "Bu kırılımda hacim var mı?", _hacim_yorum, "sembol"),
    ({21, 22, 23, 28, 29, 49}, 16, "Trend ne kadar güçlü? Aşırı bölgeden dönüş bekleyebilir miyiz?", _adx_yorum, "sembol"),
    ({54, 55, 56, 58}, 52, "Emir defteri bu baskıyı destekliyor mu?", _gorus_yorum, "sembol"),
    ({1, 2, 9, 30}, 61, "Genel piyasa duygusu nasıl?", _korku_yorum, "piyasa"),
    ({1, 2, 9}, 65, "Bu hareket BTC kaynaklı mı?", _btc_yorum, "sembol"),
    ({33, 35}, 46, "Sıkışma hangi yöne çözülebilir? Alıcılar mı satıcılar mı baskın?", _gorus_yorum, "sembol"),
]


def sohbet(sonuclar, piyasa, adlar, susturulan, denetci_notlari=(), sembol="", kural=None):
    """
    sonuclar: {no: Sonuc} bu sembol için; piyasa: {no: Sonuc} genel botlar
    susturulan: denetçinin güvenilmez bulduğu bot numaraları; kural: geri testin seçtiği karar kuralı
    Dönüş: mesaj listesi.
    """
    mesajlar = []
    for metin in denetci_notlari:
        mesajlar.append(_msg("D", "denetim", metin))

    gecerli = {n: s for n, s in sonuclar.items() if n not in susturulan and n != 70}
    uyaranlar = sorted(n for n, s in gecerli.items() if s.uyari)
    cevap_sayisi = {}

    def cevaplayabilir(n):
        return cevap_sayisi.get(n, 0) < EN_FAZLA_CEVAP

    for n in uyaranlar:
        s = gecerli[n]
        if s.yon:
            ek = f" Bence bu bir {YON_SOZ[s.yon]} işareti."
        else:
            ek = " Yön söylemiyorum ama dikkat edilmeli."
        mesajlar.append(_msg(n, "gozlem", s.mesaj + "." + ek))

        # Katılan / itiraz eden: farklı kategoriden, görüşü olan botlar
        if s.yon:
            adaylar = sorted(
                (m for m, t in gecerli.items() if m != n and t.gorus and kategori(m) != kategori(n)),
                key=lambda m: (cevap_sayisi.get(m, 0), abs(kategori(m) - kategori(n)), m))
            katilan = next((m for m in adaylar if gecerli[m].gorus == s.yon and cevaplayabilir(m)), None)
            itiraz = next((m for m in adaylar if gecerli[m].gorus == ZIT[s.yon] and cevaplayabilir(m)), None)
            if katilan:
                cevap_sayisi[katilan] = cevap_sayisi.get(katilan, 0) + 1
                mesajlar.append(_msg(katilan, "katiliyorum",
                                     f"Katılıyorum. {gecerli[katilan].mesaj} — bu {YON_SOZ[s.yon]} görüşünü destekliyor.", n))
            if itiraz:
                cevap_sayisi[itiraz] = cevap_sayisi.get(itiraz, 0) + 1
                mesajlar.append(_msg(itiraz, "itiraz",
                                     f"Katılmıyorum. {gecerli[itiraz].mesaj} — bu {YON_SOZ[ZIT[s.yon]]} yönünü gösteriyor.", n))

        # Bilgi alışverişi: ilgili uzmana soru
        for soranlar, cevaplayan, soru, yorum, kaynak in SORULAR:
            if n not in soranlar or cevaplayan in susturulan:
                continue
            if cevaplayan in (65, 66) and sembol == "BTCUSDT":  # BTC kendisine "BTC kaynaklı mı" diye soramaz
                continue
            havuz = piyasa if kaynak == "piyasa" else sonuclar
            c = havuz.get(cevaplayan)
            if c is None:
                continue
            mesajlar.append(_msg(n, "soru", soru, cevaplayan))
            mesajlar.append(_msg(cevaplayan, "cevap", f"{c.mesaj}. {yorum(c)}", n))

    mesajlar.append(_msg(70, "ozet", ozet(gecerli, piyasa, susturulan, mesajlar, kural)))
    return mesajlar


def ozet(gecerli, piyasa, susturulan, mesajlar, kural=None):
    """Konsensüs botunun tartışma özeti. Uyarılar 2, sadece görüşler 1 puan sayılır."""
    from .karne import karar, agirlikli_mi, rejim
    piyasa_gecerli = {n: s for n, s in piyasa.items() if n not in susturulan}
    k, y, a, sk = karar(gecerli, kural, piyasa_gecerli)
    agirlikli = sk is not None and agirlikli_mi(kural)
    rejimli = agirlikli and kural["al"]["secilen"] == "rejimli"
    puan = {"yukari": y, "asagi": a}
    itiraz = sum(1 for m in mesajlar if m["tur"] == "itiraz")
    hacim = next((m for m in mesajlar if m["tur"] == "cevap" and m["no"] == 41), None)
    toplam = puan["yukari"] + puan["asagi"]
    parcalar = [f"Tartışma özeti: yükseliş puanı {puan['yukari']}, düşüş puanı {puan['asagi']}, {itiraz} itiraz."]
    if hacim:
        parcalar.append("Hacim teyidi " + ("var." if "Evet" in hacim["metin"] else "yok."))
    if susturulan:
        parcalar.append(f"Denetçinin güvenilmez bulduğu {len(susturulan)} bot hesaba katılmadı.")
    oran_d = puan["asagi"] / toplam if toplam else 0
    if agirlikli:
        esik = kural["al"]["esik"]
        ad = {"yukari": "boğa", "asagi": "ayı"}.get(rejim(gecerli), "kararsız")
        parcalar.append(f"Geçmişte işe yarayan botların ağırlıklı skoru {sk:+.1f} (AL eşiği {esik:+.1f})"
                        + (f"; ağırlıklar BTC'nin {ad} rejimine göre." if rejimli else
                           "; ağırlıklar tüm botlar birlikte öğrenilerek (aynı şeyi söyleyen botlar iki kez sayılmadan)."
                           if kural["al"]["secilen"] == "ortak" else "."))
        if k == "AL":
            parcalar.append("Sonuç: geçmişte isabetli çıkan botlar yükseliş tarafında → KARAR: AL.")
        else:
            parcalar.append("Sonuç: geçmişte isabetli çıkan botlar yeterince yükseliş demiyor → KARAR: BEKLE.")
    elif k == "BEKLE" and oran_d >= 0.7:
        parcalar.append("Sonuç: botların çoğunluğu DÜŞÜŞ görüşünde → KARAR: BEKLE (alım için uygun değil).")
    elif k == "AL":
        parcalar.append("Sonuç: botların çoğunluğu YÜKSELİŞ görüşünde → KARAR: AL.")
    elif toplam < 6:
        parcalar.append("Sonuç: botlar belirgin bir yön görmüyor → KARAR: BEKLE.")
    else:
        parcalar.append("Sonuç: görüşler bölünmüş, net bir uzlaşma yok → KARAR: BEKLE.")
    return " ".join(parcalar)
