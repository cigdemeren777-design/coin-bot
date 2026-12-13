"""Botlar 1-10: Fiyat hareketleri."""
import math
from .ortak import VeriYok
from .ortak import bot, uyari, normal, yuzde, para


@bot(1, "Ani Saatlik Hareket", "Son kapanan saatlik mumda fiyat %3 veya daha fazla oynarsa uyarır.")
def ani_saatlik(v, h):
    m = v.mumlar("1h")[-1]
    d = yuzde(m.c, m.o)
    if abs(d) >= 3:
        return uyari(f"Son 1 saatte %{d:+.2f} hareket", "yukari" if d > 0 else "asagi")
    return normal(f"Son 1 saat: %{d:+.2f}")


@bot(2, "Büyük 24 Saat Hareketi", "24 saatlik değişim %8'i aşarsa uyarır.")
def buyuk_24s(v, h):
    d = float(v.ticker()["priceChangePercent"])
    if abs(d) >= 8:
        return uyari(f"24 saatte %{d:+.2f}", "yukari" if d > 0 else "asagi")
    return normal(f"24 saat: %{d:+.2f}")


@bot(3, "24s Zirve Kırılımı", "Saatlik kapanış son 24 saatin en yükseğini geçerse uyarır.")
def zirve_24s(v, h):
    m = v.mumlar("1h")
    tepe = max(x.h for x in m[-25:-1])
    if m[-1].c > tepe:
        return uyari(f"Kapanış {para(m[-1].c)} > 24s zirve {para(tepe)}", "yukari")
    return normal(f"24s zirve {para(tepe)}, zirveye uzaklık %{yuzde(tepe, m[-1].c):.2f}")


@bot(4, "24s Dip Kırılımı", "Saatlik kapanış son 24 saatin en düşüğünün altına inerse uyarır.")
def dip_24s(v, h):
    m = v.mumlar("1h")
    dip = min(x.l for x in m[-25:-1])
    if m[-1].c < dip:
        return uyari(f"Kapanış {para(m[-1].c)} < 24s dip {para(dip)}", "asagi")
    return normal(f"24s dip {para(dip)}, dibe uzaklık %{yuzde(m[-1].c, dip):.2f}")


@bot(5, "7 Gün Zirve Kırılımı", "Saatlik kapanış son 7 günün en yükseğini geçerse uyarır.")
def zirve_7g(v, h):
    m = v.mumlar("1h")
    tepe = max(x.h for x in m[-169:-1])
    if m[-1].c > tepe:
        return uyari(f"7 günün zirvesi kırıldı: {para(tepe)}", "yukari")
    return normal(f"7g zirve {para(tepe)}")


@bot(6, "7 Gün Dip Kırılımı", "Saatlik kapanış son 7 günün en düşüğünün altına inerse uyarır.")
def dip_7g(v, h):
    m = v.mumlar("1h")
    dip = min(x.l for x in m[-169:-1])
    if m[-1].c < dip:
        return uyari(f"7 günün dibi kırıldı: {para(dip)}", "asagi")
    return normal(f"7g dip {para(dip)}")


@bot(7, "52 Hafta Zirvesine Yakınlık", "Fiyat son 1 yılın zirvesine %3 kadar yaklaşırsa uyarır.")
def yillik_zirve(v, h):
    g = v.mumlar("1d")[-365:]
    if len(g) < 365:
        raise VeriYok("365 kapanmış gün gerekli")
    tepe = max(x.h for x in g)
    f = v.fiyat()
    uzak = yuzde(tepe, f)
    if uzak <= 3:
        return uyari(f"1 yıllık zirveye %{uzak:.2f} uzaklıkta (zirve {para(tepe)})", "yukari")
    return normal(f"1 yıllık zirve {para(tepe)}, uzaklık %{uzak:.1f}")


@bot(8, "Yuvarlak Seviye Geçişi", "Fiyat önemli bir yuvarlak seviyeyi (ör. 100.000, 3.000) geçerse uyarır.")
def yuvarlak(v, h):
    m = v.mumlar("1h")
    once, simdi = m[-2].c, m[-1].c
    taban = 10 ** math.floor(math.log10(simdi))
    adim = taban / 2 if simdi / taban >= 5 else taban / 10  # 97.000->5.000, 110.000->10.000, 3.500->100
    a, b = math.floor(once / adim), math.floor(simdi / adim)
    if a != b:
        seviye = max(a, b) * adim
        yon = "yukari" if b > a else "asagi"
        return uyari(f"{para(seviye)} seviyesi {'yukarı' if yon == 'yukari' else 'aşağı'} geçildi", yon)
    return normal(f"Seviyeler arası: {para(a * adim)} - {para((a + 1) * adim)}")


@bot(9, "15dk Ani Mum", "Tek bir 15 dakikalık mumda %2 veya daha fazla hareket olursa uyarır.")
def ani_15dk(v, h):
    m = v.mumlar("15m")[-1]
    d = yuzde(m.c, m.o)
    if abs(d) >= 2:
        return uyari(f"15 dakikada %{d:+.2f}", "yukari" if d > 0 else "asagi")
    return normal(f"Son 15dk: %{d:+.2f}")


@bot(10, "Mum Serisi", "Art arda 6 aynı renk saatlik mum oluşursa uyarır.")
def mum_serisi(v, h):
    m = v.mumlar("1h")
    yon = 1 if m[-1].c > m[-1].o else -1
    seri = 0
    for x in reversed(m):
        if (x.c > x.o and yon == 1) or (x.c < x.o and yon == -1):
            seri += 1
        else:
            break
    renk = "yeşil" if yon == 1 else "kırmızı"
    if seri >= 6:
        return uyari(f"Art arda {seri} {renk} saatlik mum", "yukari" if yon == 1 else "asagi")
    return normal(f"Seri: {seri} {renk}")
