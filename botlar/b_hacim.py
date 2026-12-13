"""Botlar 41-50: Hacim."""
from .ortak import VeriYok, bot, uyari, normal, yon_of, kapanislar, yuzde, para


def _milyon(x):
    return f"{x / 1e6:,.1f}M $".replace(",", ".")


@bot(41, "Saatlik Hacim Patlaması", "Saatlik hacim son 24 saatin ortalamasının 3 katına çıkarsa uyarır.")
def hacim_patlama(v, h):
    m = v.mumlar("1h")
    ort = sum(x.qv for x in m[-25:-1]) / 24
    oran = m[-1].qv / ort if ort else 0
    if oran >= 3:
        yon = "yukari" if m[-1].c > m[-1].o else "asagi"
        return uyari(f"Hacim normalin {oran:.1f} katı ({_milyon(m[-1].qv)})", yon)
    return normal(f"Hacim normalin {oran:.2f} katı")


@bot(42, "Hacimsiz Hareket", "Fiyat 6 saatte %2+ hareket ederken hacim ortalamanın altında kalırsa (zayıf hareket) uyarır.")
def hacimsiz(v, h):
    m = v.mumlar("1h")
    d = yuzde(m[-1].c, m[-7].c)
    son = sum(x.qv for x in m[-6:]) / 6
    ort = sum(x.qv for x in m[-168:]) / 168
    if not ort:
        raise VeriYok("Hacim tabanı yok")
    if abs(d) >= 2 and son < ort:
        return uyari(f"6 saatte %{d:+.2f} ama hacim zayıf — hareket güvenilmez",
                     "asagi" if d > 0 else "yukari")
    return normal(f"6s %{d:+.2f}, hacim normalin {son / ort:.2f} katı")


@bot(43, "Günlük Hacim Patlaması", "Dünkü günlük hacim son 30 günün ortalamasının 2 katıysa uyarır.")
def gunluk_hacim(v, h):
    g = v.mumlar("1d")
    ort = sum(x.qv for x in g[-31:-1]) / 30
    oran = g[-1].qv / ort if ort else 0
    if oran >= 2:
        return uyari(f"Günlük hacim normalin {oran:.1f} katı ({_milyon(g[-1].qv)})",
                     "yukari" if g[-1].c > g[-1].o else "asagi")
    return normal(f"Günlük hacim normalin {oran:.2f} katı")


@bot(44, "OBV Uyumsuzluğu", "Fiyat ile OBV (hacim akışı) 24 saatte zıt yönde giderse uyarır.")
def obv(v, h):
    m = v.mumlar("1h")
    o, seri = 0.0, []
    for a, b in zip(m, m[1:]):
        o += b.v if b.c > a.c else (-b.v if b.c < a.c else 0)
        seri.append(o)
    fiyat_d = yuzde(m[-1].c, m[-25].c)
    obv_d = seri[-1] - seri[-25]
    toplam = sum(x.v for x in m[-24:])
    guc = obv_d / toplam if toplam else 0
    if fiyat_d >= 1.5 and guc <= -0.15:
        return uyari(f"Fiyat %{fiyat_d:+.1f} yükseldi ama hacim akışı satış yönlü", "asagi")
    if fiyat_d <= -1.5 and guc >= 0.15:
        return uyari(f"Fiyat %{fiyat_d:+.1f} düştü ama hacim akışı alış yönlü", "yukari")
    return normal(f"Fiyat %{fiyat_d:+.1f}, OBV gücü {guc:+.2f}")


@bot(45, "24s VWAP Geçişi", "Fiyat son 24 saatin hacim ağırlıklı ortalamasını (VWAP) keserse uyarır.")
def vwap(v, h):
    m = v.mumlar("1h")

    def hesap(p):
        hacim = sum(x.v for x in p)
        if not hacim:
            raise VeriYok("VWAP hacmi yok")
        return sum(x.qv for x in p) / hacim
    once, simdi = hesap(m[-25:-1]), hesap(m[-24:])
    if m[-2].c <= once and m[-1].c > simdi:
        return uyari(f"Fiyat VWAP'ın ({para(simdi)}) üstüne çıktı", "yukari")
    if m[-2].c >= once and m[-1].c < simdi:
        return uyari(f"Fiyat VWAP'ın ({para(simdi)}) altına indi", "asagi")
    return normal(f"VWAP {para(simdi)}, fiyat {'üstünde' if m[-1].c > simdi else 'altında'}", yon_of(m[-1].c > simdi))


@bot(46, "Alıcı/Satıcı Baskın Hacim", "Son 6 saatte piyasa alımlarının oranı %60 üstü veya %40 altıysa uyarır.")
def taker_oran(v, h):
    m = v.mumlar("1h")[-6:]
    toplam = sum(x.v for x in m)
    oran = sum(x.tb for x in m) / toplam if toplam else 0.5
    if oran >= 0.6:
        return uyari(f"Alıcılar baskın: hacmin %{oran * 100:.0f}'i agresif alım", "yukari")
    if oran <= 0.4:
        return uyari(f"Satıcılar baskın: hacmin %{(1 - oran) * 100:.0f}'i agresif satış", "asagi")
    return normal(f"Agresif alım oranı %{oran * 100:.0f}",
                  None if abs(oran - 0.5) < 0.03 else yon_of(oran > 0.5))


@bot(47, "İşlem Sayısı Patlaması", "Saatlik işlem adedi son 24 saatin ortalamasının 3 katına çıkarsa uyarır.")
def islem_sayisi(v, h):
    m = v.mumlar("1h")
    ort = sum(x.n for x in m[-25:-1]) / 24
    oran = m[-1].n / ort if ort else 0
    if oran >= 3:
        return uyari(f"İşlem sayısı normalin {oran:.1f} katı ({m[-1].n:,} işlem)".replace(",", "."))
    return normal(f"İşlem sayısı normalin {oran:.2f} katı")


@bot(48, "Hacim Kuruması", "Son 6 saatin hacmi haftalık ortalamanın %40'ının altına düşerse uyarır.")
def hacim_kuruma(v, h):
    m = v.mumlar("1h")
    son = sum(x.qv for x in m[-6:]) / 6
    ort = sum(x.qv for x in m[-168:]) / 168
    oran = son / ort if ort else 1
    if oran < 0.4:
        return uyari(f"Piyasa durgun: hacim normalin %{oran * 100:.0f}'i")
    return normal(f"Hacim normalin %{oran * 100:.0f}'i")


@bot(49, "MFI Uç Bölge", "Saatlik Para Akışı Endeksi (MFI) 80 üstü veya 20 altıysa uyarır.")
def mfi(v, h):
    m = v.mumlar("1h")[-15:]
    poz = neg = 0.0
    for a, b in zip(m, m[1:]):
        tp_a, tp_b = (a.h + a.l + a.c) / 3, (b.h + b.l + b.c) / 3
        akis = tp_b * b.v
        if tp_b > tp_a:
            poz += akis
        elif tp_b < tp_a:
            neg += akis
    if not poz and not neg:
        return normal("MFI yönlü akış yok")
    deger = 100 - 100 / (1 + poz / neg) if neg else 100
    if deger >= 80:
        return uyari(f"MFI {deger:.0f} — aşırı para girişi", "asagi")
    if deger <= 20:
        return uyari(f"MFI {deger:.0f} — aşırı para çıkışı", "yukari")
    return normal(f"MFI {deger:.0f}")


@bot(50, "Chaikin Para Akışı", "20 saatlik Chaikin Para Akışı ±0.25'i aşarsa uyarır.")
def cmf(v, h):
    m = v.mumlar("1h")[-20:]
    pay = sum(((x.c - x.l) - (x.h - x.c)) / (x.h - x.l) * x.v for x in m if x.h > x.l)
    toplam = sum(x.v for x in m)
    c = pay / toplam if toplam else 0
    if c >= 0.25:
        return uyari(f"CMF {c:+.2f} — güçlü birikim (alım)", "yukari")
    if c <= -0.25:
        return uyari(f"CMF {c:+.2f} — güçlü dağıtım (satış)", "asagi")
    return normal(f"CMF {c:+.2f}", None if abs(c) < 0.05 else yon_of(c > 0))
