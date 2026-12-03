"""Botlar 21-30: Momentum."""
from .ortak import bot, uyari, normal, yon_of, kapanislar, rsi_seri, macd, kesisim, sma, yuzde


@bot(21, "RSI Aşırı Alım (1s)", "Saatlik RSI 70'in üzerine çıkarsa uyarır.")
def rsi_alim(v, h):
    r = rsi_seri(kapanislar(v.mumlar("1h")))[-1]
    if r >= 70:
        return uyari(f"Saatlik RSI {r:.1f} — aşırı alım", "asagi")
    return normal(f"RSI {r:.1f}")


@bot(22, "RSI Aşırı Satım (1s)", "Saatlik RSI 30'un altına inerse uyarır.")
def rsi_satim(v, h):
    r = rsi_seri(kapanislar(v.mumlar("1h")))[-1]
    if r <= 30:
        return uyari(f"Saatlik RSI {r:.1f} — aşırı satım", "yukari")
    return normal(f"RSI {r:.1f}")


@bot(23, "Günlük RSI Uç Bölge", "Günlük RSI 75 üstü veya 25 altındaysa uyarır.")
def rsi_gunluk(v, h):
    r = rsi_seri(kapanislar(v.mumlar("1d")))[-1]
    if r >= 75:
        return uyari(f"Günlük RSI {r:.1f} — aşırı ısınma", "asagi")
    if r <= 25:
        return uyari(f"Günlük RSI {r:.1f} — aşırı satılmış", "yukari")
    return normal(f"Günlük RSI {r:.1f}")


@bot(24, "MACD Kesişimi (1s)", "Saatlik MACD çizgisi sinyal çizgisini keserse uyarır.")
def macd_kesisim(v, h):
    c, s = macd(kapanislar(v.mumlar("1h")))
    k = kesisim(c[-2], c[-1], s[-2], s[-1])
    if k:
        return uyari(f"MACD {'AL' if k == 'yukari' else 'SAT'} kesişimi", k)
    return normal(f"MACD {'sinyalin üstünde' if c[-1] > s[-1] else 'sinyalin altında'}", yon_of(c[-1] > s[-1]))


@bot(25, "MACD Sıfır Geçişi (1s)", "Saatlik MACD çizgisi sıfırı geçerse uyarır.")
def macd_sifir(v, h):
    c, _ = macd(kapanislar(v.mumlar("1h")))
    k = kesisim(c[-2], c[-1], 0, 0)
    if k:
        return uyari(f"MACD sıfırın {'üstüne çıktı' if k == 'yukari' else 'altına indi'}", k)
    return normal(f"MACD {c[-1]:+.4g}", yon_of(c[-1] > 0))


@bot(26, "Stokastik RSI Dönüşü", "Stokastik RSI aşırı bölgede yön değiştirirse uyarır.")
def stoch_rsi(v, h):
    r = [x for x in rsi_seri(kapanislar(v.mumlar("1h"))) if x is not None]
    st = []
    for i in range(14, len(r) + 1):
        p = r[i - 14:i]
        aralik = max(p) - min(p)
        st.append((p[-1] - min(p)) / aralik * 100 if aralik else 50)
    k = [sum(st[i - 3:i]) / 3 for i in range(3, len(st) + 1)]
    d = [sum(k[i - 3:i]) / 3 for i in range(3, len(k) + 1)]
    k = k[-len(d):]
    x = kesisim(k[-2], k[-1], d[-2], d[-1])
    if x == "yukari" and k[-1] < 20:
        return uyari(f"Stok. RSI aşırı satımda yukarı döndü (K {k[-1]:.0f})", "yukari")
    if x == "asagi" and k[-1] > 80:
        return uyari(f"Stok. RSI aşırı alımda aşağı döndü (K {k[-1]:.0f})", "asagi")
    return normal(f"Stok. RSI K {k[-1]:.0f} / D {d[-1]:.0f}")


@bot(27, "RSI Uyumsuzluğu", "Fiyat yeni zirve/dip yaparken RSI onaylamazsa (uyumsuzluk) uyarır.")
def uyumsuzluk(v, h):
    d = kapanislar(v.mumlar("1h"))
    r = rsi_seri(d)
    son, once = slice(-12, None), slice(-48, -12)
    f_son, f_once = max(d[son]), max(d[once])
    if f_son > f_once and max(r[son]) < max(r[once]) - 3 and d[-1] >= f_son * 0.995:
        return uyari("Negatif uyumsuzluk: fiyat yeni zirvede, RSI zayıf", "asagi")
    f_son, f_once = min(d[son]), min(d[once])
    if f_son < f_once and min(r[son]) > min(r[once]) + 3 and d[-1] <= f_son * 1.005:
        return uyari("Pozitif uyumsuzluk: fiyat yeni dipte, RSI güçlü", "yukari")
    return normal("Uyumsuzluk yok")


@bot(28, "Williams %R Uç Bölge", "Saatlik Williams %R -5 üstü veya -95 altındaysa uyarır.")
def williams(v, h):
    m = v.mumlar("1h")[-14:]
    tepe, dip = max(x.h for x in m), min(x.l for x in m)
    w = (tepe - m[-1].c) / (tepe - dip) * -100 if tepe > dip else -50
    if w >= -5:
        return uyari(f"Williams %R {w:.0f} — aşırı alım", "asagi")
    if w <= -95:
        return uyari(f"Williams %R {w:.0f} — aşırı satım", "yukari")
    return normal(f"Williams %R {w:.0f}")


@bot(29, "CCI Uç Bölge", "Saatlik CCI ±200'ü aşarsa uyarır.")
def cci(v, h):
    tp = [(x.h + x.l + x.c) / 3 for x in v.mumlar("1h")]
    p = tp[-20:]
    o = sum(p) / 20
    sapma = sum(abs(x - o) for x in p) / 20
    c = (tp[-1] - o) / (0.015 * sapma) if sapma else 0
    if c >= 200:
        return uyari(f"CCI {c:.0f} — aşırı yükseliş", "asagi")
    if c <= -200:
        return uyari(f"CCI {c:.0f} — aşırı düşüş", "yukari")
    return normal(f"CCI {c:.0f}")


@bot(30, "Momentum (ROC) Patlaması", "12 saatlik değişim hızı %5'i aşarsa uyarır.")
def roc(v, h):
    d = kapanislar(v.mumlar("1h"))
    r = yuzde(d[-1], d[-13])
    ort = sma([abs(yuzde(d[i], d[i - 12])) for i in range(len(d) - 200, len(d))], 200)
    if abs(r) >= max(5, 3 * ort):
        return uyari(f"12 saatte %{r:+.2f} (normalde ±%{ort:.1f})", "yukari" if r > 0 else "asagi")
    return normal(f"12s ROC %{r:+.2f}")
