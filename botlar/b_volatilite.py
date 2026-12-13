"""Botlar 31-40: Volatilite."""
from .ortak import (bot, uyari, normal, kapanislar, bollinger, atr_seri, ema_seri,
                    stdev, yuzde, para, VeriYok)


@bot(31, "Bollinger Üst Bant Taşması", "Saatlik kapanış Bollinger üst bandının dışına çıkarsa uyarır.")
def bb_ust(v, h):
    d = kapanislar(v.mumlar("1h"))
    _, _, ust = bollinger(d)
    if d[-1] > ust:
        return uyari(f"Kapanış {para(d[-1])} üst bandın ({para(ust)}) dışında", "yukari")
    return normal(f"Üst bant {para(ust)}")


@bot(32, "Bollinger Alt Bant Taşması", "Saatlik kapanış Bollinger alt bandının altına inerse uyarır.")
def bb_alt(v, h):
    d = kapanislar(v.mumlar("1h"))
    alt, _, _ = bollinger(d)
    if d[-1] < alt:
        return uyari(f"Kapanış {para(d[-1])} alt bandın ({para(alt)}) altında", "asagi")
    return normal(f"Alt bant {para(alt)}")


@bot(33, "Bollinger Sıkışması", "Bant genişliği son 5 günün en dar seviyesine inerse uyarır (piyasa sıkıştı; geri testte "
     "sıkışmadan sonraki 24 saat genellikle sakin geçti, kırılım daha uzun vadede gelir).")
def bb_sikisma(v, h):
    d = kapanislar(v.mumlar("1h"))
    gen = []
    for i in range(len(d) - 120, len(d) + 1):
        a, o, u = bollinger(d[:i])
        gen.append((u - a) / o * 100)
    if gen[-1] <= min(gen[:-1]):
        return uyari(f"Bantlar 5 günün en dar seviyesinde (%{gen[-1]:.2f}) — sıkışma sürüyor, yakın saatlerde "
                     "sakin seyir olası; kırılım daha uzun vadede")
    return normal(f"Bant genişliği %{gen[-1]:.2f}")


@bot(34, "ATR Patlaması", "Saatlik ATR son 100 saatin ortalamasının 2 katına çıkarsa uyarır.")
def atr_patlama(v, h):
    a = [x for x in atr_seri(v.mumlar("1h")) if x is not None]
    ort = sum(a[-101:-1]) / 100
    if not ort:
        raise VeriYok("ATR tabanı yok")
    if a[-1] >= 2 * ort:
        return uyari(f"Volatilite patladı: ATR normalin {a[-1] / ort:.1f} katı")
    return normal(f"ATR normalin {a[-1] / ort:.2f} katı")


@bot(35, "Sessizlik Alarmı", "Günlük volatilite son 60 günün en düşüğüne inerse uyarır.")
def sessizlik(v, h):
    g = v.mumlar("1d")
    a = atr_seri(g)
    oran = [a[i] / g[i].c * 100 for i in range(len(g) - 60, len(g)) if a[i] is not None and g[i].c > 0]
    if len(oran) < 60 or not any(oran):
        raise VeriYok("Günlük ATR için veri yetersiz")
    if oran[-1] <= min(oran[:-1]):
        return uyari(f"Günlük ATR %{oran[-1]:.2f} — 60 günün en sakin dönemi")
    return normal(f"Günlük ATR %{oran[-1]:.2f}")


@bot(36, "Keltner Kanalı Kırılımı", "Saatlik kapanış Keltner kanalının dışına çıkarsa uyarır.")
def keltner(v, h):
    m = v.mumlar("1h")
    e = ema_seri(kapanislar(m), 20)[-1]
    a = atr_seri(m, 10)[-1]
    ust, alt = e + 2 * a, e - 2 * a
    c = m[-1].c
    if c > ust:
        return uyari(f"Keltner üst kanalı ({para(ust)}) kırıldı", "yukari")
    if c < alt:
        return uyari(f"Keltner alt kanalı ({para(alt)}) kırıldı", "asagi")
    return normal(f"Kanal {para(alt)} - {para(ust)}")


@bot(37, "Uzun Fitil (Ret Mumu)", "Saatlik mumda gövdenin 2 katından uzun fitil oluşursa (fiyat reddedildi) uyarır.")
def fitil(v, h):
    m = v.mumlar("1h")[-1]
    govde = abs(m.c - m.o)
    ust = m.h - max(m.c, m.o)
    alt = min(m.c, m.o) - m.l
    aralik = yuzde(m.h, m.l)
    if aralik >= 1.5:
        if ust >= 2 * max(govde, 1e-12) and ust > alt:
            return uyari(f"Uzun üst fitil: {para(m.h)} seviyesi reddedildi", "asagi")
        if alt >= 2 * max(govde, 1e-12) and alt > ust:
            return uyari(f"Uzun alt fitil: {para(m.l)} seviyesinden alım geldi", "yukari")
    return normal(f"Mum aralığı %{aralik:.2f}")


@bot(38, "Günlük Aralık Genişlemesi", "Dünkü günlük aralık son 20 günün ortalamasının 2 katıysa uyarır.")
def gun_araligi(v, h):
    g = v.mumlar("1d")
    ar = [x.h - x.l for x in g[-21:]]
    ort = sum(ar[:-1]) / 20
    if not ort:
        raise VeriYok("Aralık tabanı yok")
    if ar[-1] >= 2 * ort:
        yon = "yukari" if g[-1].c > g[-1].o else "asagi"
        return uyari(f"Günlük aralık normalin {ar[-1] / ort:.1f} katı", yon)
    return normal(f"Günlük aralık normalin {ar[-1] / ort:.2f} katı")


@bot(39, "Donchian 20 Gün Kırılımı", "Günlük kapanış 20 günlük kanalın dışına çıkarsa uyarır.")
def donchian(v, h):
    g = v.mumlar("1d")
    tepe = max(x.h for x in g[-21:-1])
    dip = min(x.l for x in g[-21:-1])
    c = g[-1].c
    if c > tepe:
        return uyari(f"20 günlük kanal yukarı kırıldı ({para(tepe)})", "yukari")
    if c < dip:
        return uyari(f"20 günlük kanal aşağı kırıldı ({para(dip)})", "asagi")
    return normal(f"Kanal {para(dip)} - {para(tepe)}")


@bot(40, "Volatilite Rejim Değişimi", "Son 24 saatin oynaklığı haftalık oynaklığın 1.8 katına çıkarsa uyarır.")
def rejim(v, h):
    d = kapanislar(v.mumlar("1h"))
    g = [yuzde(b, a) for a, b in zip(d, d[1:])]
    kisa, uzun = stdev(g[-24:]), stdev(g[-168:])
    if uzun and kisa >= 1.8 * uzun:
        return uyari(f"Oynaklık artıyor: 24s/7g oranı {kisa / uzun:.1f}")
    return normal(f"24s/7g oynaklık oranı {kisa / uzun if uzun else 0:.2f}")
