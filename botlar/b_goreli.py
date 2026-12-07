"""Botlar 71-75 ve 81: Göreli güç, piyasa rejimi ve piyasa genişliği.

Kripto araştırmalarında incelenmiş etkilere dayanır (kesitsel momentum, zaman serisi momentumu,
piyasa rejimi, trend verimliliği, "piyango" etkisi). Hiçbiri garanti değildir; geri test her birinin
geçmişte gerçekten işe yarayıp yaramadığını ölçer ve karardaki ağırlığını buna göre belirler.
"""
from .ortak import bot, uyari, normal, kapanislar, sma, stdev, yuzde, VeriYok

EN_AZ_COIN = 10


@bot(71, "Haftalık Göreli Güç",
     "Coinin 7 günlük getirisi tüm coinlerin en iyi %10'undaysa (güçlü) ya da en kötü %10'undaysa (zayıf) uyarır.")
def haftalik_goreli(v, h):
    g = v.genel.goreli()
    if v.sembol not in g or len(g) < EN_AZ_COIN:
        raise VeriYok(f"kıyas için en az {EN_AZ_COIN} coin gerekir ({len(g)} var)")
    r = g[v.sembol][0]
    dilim = sum(1 for x in g.values() if x[0] < r) / (len(g) - 1) * 100
    metin = f"7 günde %{r:+.1f}; coinlerin %{dilim:.0f}'inden iyi"
    if dilim >= 90:
        return uyari(metin + " (haftanın en güçlülerinden)", "yukari")
    if dilim <= 10:
        return uyari(metin + " (haftanın en zayıflarından)", "asagi")
    return normal(metin, "yukari" if dilim >= 70 else "asagi" if dilim <= 30 else None)


@bot(72, "Aylık Trend Momentumu",
     "30 günlük getiri, coinin kendi oynaklığına göre belirgin şekilde pozitif veya negatifse uyarır.")
def aylik_momentum(v, h):
    c = kapanislar(v.mumlar("1d"))[-31:]
    getiriler = [yuzde(b, a) for a, b in zip(c, c[1:])]
    sd = max(stdev(getiriler), 0.1) * 30 ** 0.5  # 30 günlük oynaklık (%)
    r = yuzde(c[-1], c[0])
    z = r / sd
    metin = f"30 günde %{r:+.1f}, oynaklığa göre {z:+.1f} birim"
    if z >= 1.5:
        return uyari(metin + " (güçlü yükseliş trendi)", "yukari")
    if z <= -1.5:
        return uyari(metin + " (güçlü düşüş trendi)", "asagi")
    return normal(metin, "yukari" if z >= 0.5 else "asagi" if z <= -0.5 else None)


def _rejim(c):
    s20, s50 = sma(c, 20), sma(c, 50)
    if c[-1] > s50 and s20 > s50:
        return "yukari"
    if c[-1] < s50 and s20 < s50:
        return "asagi"
    return None


@bot(73, "BTC Piyasa Rejimi",
     "BTC'nin günlük grafikte boğa (50 günlük ortalamanın üstü) ya da ayı rejimine geçtiği gün uyarır; "
     "rejim sürdükçe görüşünü bildirir.")
def btc_rejim(v, h):
    c = kapanislar(v.baska("BTCUSDT").mumlar("1d"))
    simdi, dun = _rejim(c), _rejim(c[:-1])
    ad = {"yukari": "boğa", "asagi": "ayı", None: "kararsız"}
    if simdi and simdi != dun:
        return uyari(f"BTC {ad[simdi]} rejimine geçti (önceki gün {ad[dun]})", simdi)
    return normal(f"BTC rejimi: {ad[simdi]}", simdi)


@bot(74, "Trend Verimliliği",
     "Son 48 saatte fiyat neredeyse düz bir çizgide (verimlilik ≥ 0.5) ve en az %3 ilerlediyse uyarır.")
def trend_verimi(v, h):
    c = kapanislar(v.mumlar("1h"))[-49:]
    yol = sum(abs(b - a) for a, b in zip(c, c[1:]))
    er = abs(c[-1] - c[0]) / yol if yol else 0
    r = yuzde(c[-1], c[0])
    yon = "yukari" if r > 0 else "asagi"
    metin = f"48 saatte %{r:+.1f}, verimlilik {er:.2f}"
    if er >= 0.5 and abs(r) >= 3:
        return uyari(metin + " (temiz, kararlı trend)", yon)
    return normal(metin, yon if er >= 0.3 and abs(r) >= 1.5 else None)


@bot(75, "Piyango Etkisi",
     "Son 30 günde tek günde %25'ten fazla yükselmiş coinler için uyarır (bu tür coinler sonrasında "
     "genellikle zayıf seyreder).")
def piyango(v, h):
    c = kapanislar(v.mumlar("1d"))[-31:]
    en_cok = max(yuzde(b, a) for a, b in zip(c, c[1:]))
    if en_cok >= 25:
        return uyari(f"30 gün içinde bir günde %{en_cok:+.0f} — aşırı ilgi sonrası zayıflama riski", "asagi")
    return normal(f"30 günün en iyi günü %{en_cok:+.1f}", "asagi" if en_cok >= 15 else None)


GENIS_DUSUK, GENIS_YUKSEK = 15, 85  # 7 günde artıda olan coinlerin yüzdesi


@bot(81, "Piyasa Genişliği",
     "Piyasa geneli bot: coinlerin kaçının son 7 günde artıda olduğunu ölçer. Çok azı artıdaysa (%15 ve altı) "
     "piyasa geneli aşırı satımda (toparlanma ihtimali), neredeyse hepsi artıdaysa (%85 ve üstü) coşku var "
     "(geri çekilme ihtimali). Hangi yönün gerçekten işe yaradığını geri test ölçer.")
def piyasa_genisligi(v, h):
    g = v.genel.goreli()
    if len(g) < EN_AZ_COIN:
        raise VeriYok(f"kıyas için en az {EN_AZ_COIN} coin gerekir ({len(g)} var)")
    pay = sum(1 for x in g.values() if x[0] > 0) / len(g) * 100
    pay24 = sum(1 for x in g.values() if x[1] > 0) / len(g) * 100
    metin = f"Coinlerin %{pay:.0f}'i 7 günde, %{pay24:.0f}'i 24 saatte artıda"
    if pay <= GENIS_DUSUK:
        return uyari(metin + " — piyasa geneli aşırı satımda (toparlanma ihtimali)", "yukari")
    if pay >= GENIS_YUKSEK:
        return uyari(metin + " — piyasa geneli coşkuda (geri çekilme ihtimali)", "asagi")
    return normal(metin, "yukari" if pay >= 60 else "asagi" if pay <= 40 else None)
