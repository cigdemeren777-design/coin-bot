"""Botlar 61-70: Piyasa geneli, formasyonlar ve özet."""
import datetime
from .ortak import bot, uyari, normal, kapanislar, yuzde, para, VeriYok


@bot(61, "Korku & Açgözlülük Uç Değer", "Korku-Açgözlülük endeksi 20 altı veya 80 üstüyse uyarır.")
def korku_uc(v, h):
    deger = v.genel.korku()[0][0]
    if deger <= 20:
        return uyari(f"Aşırı korku: {deger}/100 (tarihsel olarak alım fırsatı bölgesi)", "yukari")
    if deger >= 80:
        return uyari(f"Aşırı açgözlülük: {deger}/100 (düzeltme riski)", "asagi")
    return normal(f"Endeks {deger}/100")


@bot(62, "Korku & Açgözlülük Ani Değişim", "Endeks bir günde 15 puandan fazla değişirse uyarır.")
def korku_degisim(v, h):
    k = v.genel.korku()
    if len(k) < 2:
        raise VeriYok("Dünkü endeks yok")
    d = k[0][0] - k[1][0]
    if abs(d) >= 15:
        return uyari(f"Duygu sert değişti: {k[1][0]} → {k[0][0]}", "yukari" if d > 0 else "asagi")
    return normal(f"Dün {k[1][0]} → bugün {k[0][0]}")


@bot(63, "BTC Dominans Değişimi", "Bitcoin'in piyasa payı 24 saatte 1 puandan fazla değişirse uyarır.")
def dominans(v, h):
    dom = v.genel.kuresel()["market_cap_percentage"]["btc"]
    simdi = v.zaman()
    gecmis = [x for x in h.get("dom", []) if simdi - x[1] <= 26 * 3600]
    h["dom"] = gecmis + [(dom, simdi)]
    eski = [x for x in gecmis if simdi - x[1] >= 20 * 3600]
    if not eski:
        return normal(f"BTC dominansı %{dom:.2f} (24s geçmiş toplanıyor)")
    d = dom - eski[0][0]
    if abs(d) >= 1:
        return uyari(f"BTC dominansı 24s'te {d:+.2f} puan (%{dom:.2f}) — "
                     f"{'altcoinlerden BTC’ye kaçış' if d > 0 else 'altcoinlere para akıyor'}")
    return normal(f"BTC dominansı %{dom:.2f} ({d:+.2f})")


@bot(64, "Toplam Piyasa Değeri Hareketi", "Tüm kripto piyasasının değeri 24 saatte %5'ten fazla değişirse uyarır.")
def toplam_piyasa(v, h):
    d = v.genel.kuresel()["market_cap_change_percentage_24h_usd"]
    if abs(d) >= 5:
        return uyari(f"Toplam kripto piyasası 24s'te %{d:+.2f}", "yukari" if d > 0 else "asagi")
    return normal(f"Toplam piyasa 24s %{d:+.2f}")


@bot(65, "BTC'ye Göre Güç", "Coin 24 saatte BTC'den %5 daha iyi veya kötü performans gösterirse uyarır.")
def btc_gore(v, h):
    if v.sembol == "BTCUSDT":
        return normal("Bu bot BTC dışındaki coinler içindir")
    fark = float(v.ticker()["priceChangePercent"]) - float(v.baska("BTCUSDT").ticker()["priceChangePercent"])
    if abs(fark) >= 5:
        return uyari(f"BTC'ye göre %{fark:+.2f} {'güçlü' if fark > 0 else 'zayıf'}", "yukari" if fark > 0 else "asagi")
    return normal(f"BTC'ye göre %{fark:+.2f}")


@bot(66, "BTC Korelasyon Kopması", "Coin'in BTC ile 30 günlük korelasyonu 0.3'ün altına düşerse uyarır.")
def korelasyon(v, h):
    if v.sembol == "BTCUSDT":
        return normal("Bu bot BTC dışındaki coinler içindir")
    a = kapanislar(v.mumlar("1d"))[-31:]
    b = kapanislar(v.baska("BTCUSDT").mumlar("1d"))[-31:]
    ra = [yuzde(y, x) for x, y in zip(a, a[1:])]
    rb = [yuzde(y, x) for x, y in zip(b, b[1:])]
    oa, ob = sum(ra) / len(ra), sum(rb) / len(rb)
    kov = sum((x - oa) * (y - ob) for x, y in zip(ra, rb))
    sa = sum((x - oa) ** 2 for x in ra) ** 0.5
    sb = sum((y - ob) ** 2 for y in rb) ** 0.5
    r = kov / (sa * sb) if sa and sb else 1
    if r < 0.3:
        return uyari(f"BTC'den bağımsız hareket ediyor (korelasyon {r:.2f})")
    return normal(f"BTC korelasyonu {r:.2f}")


@bot(67, "Günlük Yutan Mum", "Günlük grafikte yutan (engulfing) mum formasyonu oluşursa uyarır.")
def yutan(v, h):
    g = v.mumlar("1d")
    a, b = g[-2], g[-1]
    if abs(b.c - b.o) <= abs(a.c - a.o) * 1.05:  # yutan mumun gövdesi belirgin şekilde büyük olmalı
        return normal("Yutan formasyon yok")
    if a.c < a.o and b.c > b.o and b.o <= a.c and b.c >= a.o:
        return uyari(f"Boğa yutan mumu (kapanış {para(b.c)})", "yukari")
    if a.c > a.o and b.c < b.o and b.o >= a.c and b.c <= a.o:
        return uyari(f"Ayı yutan mumu (kapanış {para(b.c)})", "asagi")
    return normal("Yutan formasyon yok")


def _simdi(v):
    return datetime.datetime.fromtimestamp(v.zaman(), datetime.timezone.utc)


def _acilis_gecisi(v, baslangic):
    g = v.mumlar("1d")
    m = v.mumlar("1h")
    acilis = next((x.o for x in g if x.t >= baslangic), None)
    if acilis is None:  # haftanın / ayın ilk günü: günlük mum henüz kapanmadı, açılışı saatlik mumdan al
        acilis = next((x.o for x in m if x.t >= baslangic), None)
    if acilis is None:
        raise VeriYok("Açılış mumu bulunamadı")
    if m[-2].c <= acilis < m[-1].c:
        return "yukari", acilis
    if m[-2].c >= acilis > m[-1].c:
        return "asagi", acilis
    return None, acilis


@bot(68, "Haftalık Açılış Geçişi", "Fiyat bu haftanın açılış fiyatını keserse uyarır.")
def haftalik_acilis(v, h):
    bugun = _simdi(v).replace(hour=0, minute=0, second=0, microsecond=0)
    pazartesi = bugun - datetime.timedelta(days=bugun.weekday())
    yon, acilis = _acilis_gecisi(v, int(pazartesi.timestamp() * 1000))
    if yon:
        return uyari(f"Haftalık açılış ({para(acilis)}) {'yukarı' if yon == 'yukari' else 'aşağı'} geçildi", yon)
    return normal(f"Haftalık açılış {para(acilis)}")


@bot(69, "Aylık Açılış Geçişi", "Fiyat bu ayın açılış fiyatını keserse uyarır.")
def aylik_acilis(v, h):
    ay = _simdi(v).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    yon, acilis = _acilis_gecisi(v, int(ay.timestamp() * 1000))
    if yon:
        return uyari(f"Aylık açılış ({para(acilis)}) {'yukarı' if yon == 'yukari' else 'aşağı'} geçildi", yon)
    return normal(f"Aylık açılış {para(acilis)}")


@bot(70, "Uyarı Konsensüsü", "Diğer botlardan en az 6'sı aynı yönde uyarı verirse güçlü sinyal olarak bildirir.")
def konsensus(v, h):
    sonuclar = getattr(v, "sonuclar", {})
    yukari = [n for n, s in sonuclar.items() if s.uyari and s.yon == "yukari"]
    asagi = [n for n, s in sonuclar.items() if s.uyari and s.yon == "asagi"]
    if len(yukari) >= 6 and len(yukari) >= 2 * len(asagi):
        return uyari(f"GÜÇLÜ YÜKSELİŞ SİNYALİ: {len(yukari)} bot yukarı diyor (botlar {', '.join(map(str, yukari))})", "yukari")
    if len(asagi) >= 6 and len(asagi) >= 2 * len(yukari):
        return uyari(f"GÜÇLÜ DÜŞÜŞ SİNYALİ: {len(asagi)} bot aşağı diyor (botlar {', '.join(map(str, asagi))})", "asagi")
    return normal(f"Yukarı {len(yukari)} / aşağı {len(asagi)} bot")
