"""Botlar 11-20: Trend."""
from .ortak import (bot, uyari, normal, yon_of, kapanislar, ema_seri, sma_seri, atr_seri,
                    kesisim, para, VeriYok)

YON_YAZI = {"yukari": "yukarı", "asagi": "aşağı"}


def _ortalama_kesisim(d, a, b, tur="ema"):
    f = ema_seri if tur == "ema" else sma_seri
    x, y = f(d, a), f(d, b)
    if x[-2] is None or y[-2] is None:
        raise VeriYok("Ortalama için veri yetersiz")
    return kesisim(x[-2], x[-1], y[-2], y[-1]), x[-1], y[-1]


@bot(11, "EMA20/50 Kesişimi (1s)", "Saatlik grafikte EMA20, EMA50'yi keserse uyarır.")
def ema20_50(v, h):
    k, a, b = _ortalama_kesisim(kapanislar(v.mumlar("1h")), 20, 50)
    if k:
        return uyari(f"EMA20 EMA50'yi {YON_YAZI[k]} kesti", k)
    return normal(f"EMA20 {'üstte' if a > b else 'altta'}", yon_of(a > b))


@bot(12, "EMA50/200 Kesişimi (1s)", "Saatlik grafikte EMA50, EMA200'ü keserse uyarır.")
def ema50_200(v, h):
    k, a, b = _ortalama_kesisim(kapanislar(v.mumlar("1h")), 50, 200)
    if k:
        return uyari(f"Saatlik {'altın' if k == 'yukari' else 'ölüm'} kesişimi (EMA50/200)", k)
    return normal(f"EMA50 {'üstte' if a > b else 'altta'}", yon_of(a > b))


@bot(13, "Günlük Altın/Ölüm Kesişimi", "Günlük SMA50, SMA200'ü keserse uyarır.")
def gunluk_kesisim(v, h):
    k, a, b = _ortalama_kesisim(kapanislar(v.mumlar("1d")), 50, 200, "sma")
    if k:
        return uyari(f"Günlük {'ALTIN' if k == 'yukari' else 'ÖLÜM'} kesişimi", k)
    return normal(f"SMA50 {para(a)} / SMA200 {para(b)}", yon_of(a > b))


def _fiyat_ortalama(v, n):
    d = kapanislar(v.mumlar("1d"))
    s = sma_seri(d, n)
    if s[-2] is None:
        raise VeriYok("Ortalama için veri yetersiz")
    return kesisim(d[-2], d[-1], s[-2], s[-1]), d[-1], s[-1]


@bot(14, "Günlük MA200 Geçişi", "Günlük kapanış 200 günlük ortalamayı keserse uyarır.")
def ma200(v, h):
    k, f, s = _fiyat_ortalama(v, 200)
    if k:
        return uyari(f"Fiyat MA200'ü ({para(s)}) {YON_YAZI[k]} kesti", k)
    return normal(f"Fiyat MA200'ün {'üstünde' if f > s else 'altında'} ({para(s)})", yon_of(f > s))


@bot(15, "Günlük MA50 Geçişi", "Günlük kapanış 50 günlük ortalamayı keserse uyarır.")
def ma50(v, h):
    k, f, s = _fiyat_ortalama(v, 50)
    if k:
        return uyari(f"Fiyat MA50'yi ({para(s)}) {YON_YAZI[k]} kesti", k)
    return normal(f"Fiyat MA50'nin {'üstünde' if f > s else 'altında'} ({para(s)})", yon_of(f > s))


def adx(m, n=14):
    if n <= 0 or len(m) < 2 * n:
        raise VeriYok("ADX geçmişi kısa")
    pdm, ndm, tr = [], [], []
    for a, b in zip(m, m[1:]):
        yukari, asagi = b.h - a.h, a.l - b.l
        pdm.append(yukari if yukari > asagi and yukari > 0 else 0)
        ndm.append(asagi if asagi > yukari and asagi > 0 else 0)
        tr.append(max(b.h - b.l, abs(b.h - a.c), abs(b.l - a.c)))

    def wilder(x):
        out, s = [], sum(x[:n])
        out.append(s)
        for v in x[n:]:
            s = s - s / n + v
            out.append(s)
        return out
    trs, ps, ns = wilder(tr), wilder(pdm), wilder(ndm)
    dx = []
    pdi_son = ndi_son = 0
    for t, p, q in zip(trs, ps, ns):
        pdi, ndi = (100 * p / t, 100 * q / t) if t else (0, 0)
        dx.append(100 * abs(pdi - ndi) / (pdi + ndi) if pdi + ndi else 0)
        pdi_son, ndi_son = pdi, ndi
    out, a = [], sum(dx[:n]) / n
    out.append(a)
    for x in dx[n:]:
        a = (a * (n - 1) + x) / n
        out.append(a)
    return out, pdi_son, ndi_son


@bot(16, "ADX Güçlü Trend Başlangıcı", "Saatlik ADX 25'in üzerine çıkarsa (trend güçleniyor) uyarır.")
def adx_bot(v, h):
    a, pdi, ndi = adx(v.mumlar("1h"))
    yon = "yukari" if pdi > ndi else "asagi"
    if a[-2] < 25 <= a[-1]:
        return uyari(f"ADX {a[-1]:.1f}: güçlü {'yükseliş' if yon == 'yukari' else 'düşüş'} trendi başlıyor", yon)
    return normal(f"ADX {a[-1]:.1f}")


def supertrend(m, n=10, k=3.0):
    atr = atr_seri(m, n)
    yon, ust_s, alt_s = 1, None, None
    yonler = []
    for i, x in enumerate(m):
        if atr[i] is None:
            yonler.append(None)
            continue
        orta = (x.h + x.l) / 2
        ust, alt = orta + k * atr[i], orta - k * atr[i]
        if ust_s is not None:
            if m[i - 1].c <= ust_s:
                ust = min(ust, ust_s)
            if m[i - 1].c >= alt_s:
                alt = max(alt, alt_s)
            if yon == 1 and x.c < alt_s:
                yon = -1
            elif yon == -1 and x.c > ust_s:
                yon = 1
        ust_s, alt_s = ust, alt
        yonler.append(yon)
    return yonler


@bot(17, "Supertrend Dönüşü (1s)", "Saatlik Supertrend yön değiştirirse uyarır.")
def supertrend_bot(v, h):
    y = supertrend(v.mumlar("1h"))
    if y[-2] != y[-1]:
        yon = "yukari" if y[-1] == 1 else "asagi"
        return uyari(f"Supertrend {'AL' if yon == 'yukari' else 'SAT'} yönüne döndü", yon)
    return normal(f"Supertrend {'yükseliş' if y[-1] == 1 else 'düşüş'} yönünde", yon_of(y[-1] == 1))


@bot(18, "Ichimoku Bulut Kırılımı (1s)", "Saatlik kapanış Ichimoku bulutunun üstüne/altına çıkarsa uyarır.")
def ichimoku(v, h):
    m = v.mumlar("1h")

    def bulut(son):  # son: dahil edilecek son indeks + 1
        p = m[:son]

        def orta(k):
            return (max(x.h for x in p[-k:]) + min(x.l for x in p[-k:])) / 2
        # Bulut 26 mum ileri kaydırılır: bugünkü bulut 26 mum önceki verilerle hesaplanır
        q = m[:son - 26]

        def orta_q(k):
            return (max(x.h for x in q[-k:]) + min(x.l for x in q[-k:])) / 2
        a = (orta_q(9) + orta_q(26)) / 2
        b = orta_q(52)
        return max(a, b), min(a, b)

    def konum(i):
        tepe, dip = bulut(len(m) + i + 1)
        c = m[i].c
        return 1 if c > tepe else (-1 if c < dip else 0)
    once, simdi = konum(-2), konum(-1)
    if simdi != once and simdi != 0:
        yon = "yukari" if simdi == 1 else "asagi"
        return uyari(f"Fiyat bulutun {'üstüne çıktı' if simdi == 1 else 'altına indi'}", yon)
    return normal({1: "Bulutun üstünde", -1: "Bulutun altında", 0: "Bulutun içinde"}[simdi],
                  {1: "yukari", -1: "asagi", 0: None}[simdi])


def parabolik_sar(m, adim=0.02, azami=0.2):
    yukari, af = True, adim
    ep, sar = m[0].h, m[0].l
    yonler = [yukari]
    for i in range(1, len(m)):
        sar = sar + af * (ep - sar)
        x = m[i]
        if yukari:
            sar = min(sar, m[i - 1].l, m[i - 2].l if i > 1 else m[i - 1].l)
            if x.l < sar:
                yukari, sar, ep, af = False, ep, x.l, adim
            elif x.h > ep:
                ep, af = x.h, min(af + adim, azami)
        else:
            sar = max(sar, m[i - 1].h, m[i - 2].h if i > 1 else m[i - 1].h)
            if x.h > sar:
                yukari, sar, ep, af = True, ep, x.h, adim
            elif x.l < ep:
                ep, af = x.l, min(af + adim, azami)
        yonler.append(yukari)
    return yonler, sar


@bot(19, "Parabolik SAR Dönüşü (1s)", "Saatlik Parabolik SAR yön değiştirirse uyarır.")
def psar(v, h):
    y, sar = parabolik_sar(v.mumlar("1h"))
    if y[-1] != y[-2]:
        yon = "yukari" if y[-1] else "asagi"
        return uyari(f"Parabolik SAR {'yükselişe' if y[-1] else 'düşüşe'} döndü (SAR {para(sar)})", yon)
    return normal(f"SAR {'yükseliş' if y[-1] else 'düşüş'} modunda", yon_of(y[-1]))


def egim(d):
    n = len(d)
    xo = (n - 1) / 2
    yo = sum(d) / n
    pay = sum((i - xo) * (y - yo) for i, y in enumerate(d))
    payda = sum((i - xo) ** 2 for i in range(n))
    return pay / payda / yo * 100  # mum başına % eğim


@bot(20, "Regresyon Eğimi Dönüşü", "Son 24 saatlik doğrusal trend eğimi yön değiştirirse uyarır.")
def egim_bot(v, h):
    d = kapanislar(v.mumlar("1h"))
    once, simdi = egim(d[-25:-1]), egim(d[-24:])
    if (once <= 0 < simdi) or (once >= 0 > simdi):
        yon = "yukari" if simdi > 0 else "asagi"
        return uyari(f"24s trend eğimi {'pozitife' if simdi > 0 else 'negatife'} döndü", yon)
    return normal(f"Eğim saatte %{simdi:+.3f}", yon_of(simdi > 0))
