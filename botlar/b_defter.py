"""Botlar 51-60: Emir defteri ve anlık işlemler."""
from .ortak import bot, uyari, normal, yon_of, para

# Tek işlem eşikleri (USD): (balina, büyük). BTC/ETH çok likit olduğu için eşikleri daha yüksek.
ESIKLER = {"BTCUSDT": (2_000_000, 500_000), "ETHUSDT": (1_000_000, 250_000)}
VARSAYILAN_ESIK = (250_000, 100_000)


def _esik(v):
    return ESIKLER.get(v.sembol, VARSAYILAN_ESIK)


def _bant(taraf, fiyat, yuzde_bant):
    alt, ust = fiyat * (1 - yuzde_bant / 100), fiyat * (1 + yuzde_bant / 100)
    return [(p, q) for p, q in taraf if alt <= p <= ust]


def _usd(x):
    return f"{x / 1e6:.2f}M $" if x >= 1e6 else f"{x / 1e3:.0f}K $"


def _en_buyuk_duvar(taraf, fiyat):
    seviyeler = _bant(taraf, fiyat, 2)
    if len(seviyeler) < 10:
        return None, 0
    ort = sum(q for _, q in seviyeler) / len(seviyeler)
    p, q = max(seviyeler, key=lambda x: x[1])
    oran = q / ort if ort else 0
    return ((p, q) if oran >= 8 else None), oran


@bot(51, "Alış/Satış Duvarı", "Fiyatın %2 yakınında ortalamanın 8 katı büyüklüğünde emir duvarı varsa uyarır.")
def duvar(v, h):
    alis, satis = v.defter()
    f = v.fiyat()
    a, _ = _en_buyuk_duvar(alis, f)
    s, _ = _en_buyuk_duvar(satis, f)
    if a and s:
        return uyari(f"Alış duvarı {para(a[0])} ({_usd(a[0] * a[1])}), satış duvarı {para(s[0])} ({_usd(s[0] * s[1])})")
    if a:
        return uyari(f"Alış duvarı (destek): {para(a[0])} — {_usd(a[0] * a[1])}", "yukari")
    if s:
        return uyari(f"Satış duvarı (direnç): {para(s[0])} — {_usd(s[0] * s[1])}", "asagi")
    return normal("Belirgin duvar yok")


@bot(52, "Emir Defteri Dengesizliği", "Fiyatın %1 yakınındaki alış/satış emirleri 2 kat dengesizse uyarır.")
def dengesizlik(v, h):
    alis, satis = v.defter()
    f = v.fiyat()
    a = sum(p * q for p, q in _bant(alis, f, 1))
    s = sum(p * q for p, q in _bant(satis, f, 1))
    if not a or not s:
        return normal("Yakın bantta yeterli emir yok")
    oran = a / s
    if oran >= 2:
        return uyari(f"Alıcılar {oran:.1f} kat daha güçlü ({_usd(a)} / {_usd(s)})", "yukari")
    if oran <= 0.5:
        return uyari(f"Satıcılar {1 / oran:.1f} kat daha güçlü ({_usd(s)} / {_usd(a)})", "asagi")
    return normal(f"Alış/satış oranı {oran:.2f}", None if 0.8 < oran < 1.25 else yon_of(oran > 1))


@bot(53, "Spread Genişlemesi", "Alış-satış fiyat farkı %0.05'i aşarsa (likidite çekildi) uyarır.")
def spread(v, h):
    alis, satis = v.defter()
    if not alis or not satis:
        return normal("Defter boş")
    sp = (satis[0][0] - alis[0][0]) / alis[0][0] * 100
    if sp >= 0.05:
        return uyari(f"Spread %{sp:.3f} — likidite zayıf")
    return normal(f"Spread %{sp:.4f}")


@bot(54, "Balina İşlemi", "Son işlemlerde tek seferde balina büyüklüğünde (BTC 2M $, ETH 1M $, diğer 250K $) işlem varsa uyarır.")
def balina(v, h):
    isl = v.islemler()
    buyuk = [(p * q, alici) for p, q, _, alici in isl if p * q >= _esik(v)[0]]
    if buyuk:
        tutar, alici = max(buyuk)
        return uyari(f"{len(buyuk)} balina işlemi; en büyüğü {_usd(tutar)} {'ALIM' if alici else 'SATIŞ'}",
                     "yukari" if alici else "asagi")
    en = max((p * q for p, q, _, _ in isl), default=0)
    return normal(f"En büyük işlem {_usd(en)}")


def _taker_payi(v):
    isl = v.islemler()
    al = sum(p * q for p, q, _, a in isl if a)
    sat = sum(p * q for p, q, _, a in isl if not a)
    return al / (al + sat) if al + sat else 0.5, al + sat


@bot(55, "Agresif Satış Baskısı", "Son 1000 işlemde piyasa satışlarının payı %65'i aşarsa uyarır.")
def satis_baskisi(v, h):
    pay, toplam = _taker_payi(v)
    if 1 - pay >= 0.65:
        return uyari(f"Son işlemlerin %{(1 - pay) * 100:.0f}'i agresif satış ({_usd(toplam)})", "asagi")
    return normal(f"Satış payı %{(1 - pay) * 100:.0f}")


@bot(56, "Agresif Alış Baskısı", "Son 1000 işlemde piyasa alımlarının payı %65'i aşarsa uyarır.")
def alis_baskisi(v, h):
    pay, toplam = _taker_payi(v)
    if pay >= 0.65:
        return uyari(f"Son işlemlerin %{pay * 100:.0f}'i agresif alım ({_usd(toplam)})", "yukari")
    return normal(f"Alış payı %{pay * 100:.0f}")


@bot(57, "Likidite Çekilmesi", "Fiyatın %1 yakınındaki toplam emir miktarı önceki ölçümlere göre yarıya inerse uyarır.")
def likidite(v, h):
    alis, satis = v.defter()
    f = v.fiyat()
    derinlik = sum(p * q for p, q in _bant(alis, f, 1) + _bant(satis, f, 1))
    gecmis = h.get("derinlik", [])
    h["derinlik"] = (gecmis + [derinlik])[-24:]
    if len(gecmis) < 3:
        return normal(f"Derinlik {_usd(derinlik)} (geçmiş toplanıyor)")
    ort = sum(gecmis) / len(gecmis)
    if derinlik < 0.5 * ort:
        return uyari(f"Likidite çekildi: {_usd(derinlik)} (ortalama {_usd(ort)})")
    return normal(f"Derinlik {_usd(derinlik)}, ortalamanın {derinlik / ort:.2f} katı")


@bot(58, "Balina Kümesi", "Son işlemlerde 10'dan fazla büyük işlem (BTC 500K $, ETH 250K $, diğer 100K $) varsa uyarır.")
def balina_kumesi(v, h):
    isl = [(p * q, a) for p, q, _, a in v.islemler() if p * q >= _esik(v)[1]]
    if len(isl) >= 10:
        al = sum(t for t, a in isl if a)
        sat = sum(t for t, a in isl if not a)
        yon = "yukari" if al > sat else "asagi"
        return uyari(f"{len(isl)} büyük işlem: alım {_usd(al)} / satış {_usd(sat)}", yon)
    return normal(f"{len(isl)} büyük işlem")


@bot(59, "İşlem Hızı Patlaması", "Son 1000 işlem, önceki ölçümlerin ortalamasından 3 kat hızlı gerçekleştiyse (panik/coşku) uyarır.")
def islem_hizi(v, h):
    isl = v.islemler()
    if len(isl) < 1000:
        return normal(f"{len(isl)} işlem")
    sure = max((isl[-1][2] - isl[0][2]) / 1000, 0.1)
    gecmis = h.get("sure", [])
    h["sure"] = (gecmis + [sure])[-24:]
    if len(gecmis) < 3:
        return normal(f"1000 işlem {sure:.0f} sn'de (geçmiş toplanıyor)")
    ort = sum(gecmis) / len(gecmis)
    if sure * 3 <= ort:
        return uyari(f"İşlem hızı normalin {ort / sure:.1f} katı — piyasa çok hareketli")
    return normal(f"1000 işlem {sure:.0f} sn'de (normal {ort:.0f} sn)")


@bot(60, "Destek Duvarı Kırıldı", "Önceki ölçümdeki en büyük alış duvarının altına inilirse uyarır.")
def duvar_kirildi(v, h):
    alis, _ = v.defter()
    f = v.fiyat()
    onceki = h.get("duvar")
    seviyeler = _bant(alis, f, 3)
    h["duvar"] = max(seviyeler, key=lambda x: x[1])[0] if seviyeler else None
    if onceki and f < onceki * 0.998:
        return uyari(f"Önceki destek duvarı {para(onceki)} kırıldı, fiyat {para(f)}", "asagi")
    return normal(f"Takip edilen duvar {para(h['duvar']) if h['duvar'] else '-'}")
