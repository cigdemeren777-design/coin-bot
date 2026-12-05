"""Botlar 76-80: Vadeli işlem verisi (fonlama oranı, açık pozisyon) — kaldıraçlı yatırımcıların ne yaptığı.

Fiyat ve hacim botlarının hepsi aynı kaynağa bakar; bu botlar yeni bir bilgi türü getirir:
  fonlama oranı  > 0: kaldıraçlı alıcılar satıcılara ödüyor (kalabalık yükselişe oynuyor), < 0: tersi.
  açık pozisyon:      vadeli piyasadaki toplam pozisyon büyüklüğü; fiyatla birlikte nasıl değiştiği,
                      hareketin yeni parayla mı yoksa pozisyon kapanışıyla mı olduğunu gösterir.
Oranlar 8 saatlik eşdeğer yüzdedir (normal seviye ≈ %0,01). Veri herkese açıktır; anahtar ve emir yoktur.
"""
from .ortak import bot, uyari, normal, kapanislar, yuzde, VeriYok
import statistics

FONLAMA_YUKSEK = 0.05     # % / 8 saat: kaldıraçlı alım aşırı kalabalık
FONLAMA_NEGATIF = -0.02   # % / 8 saat: kısa pozisyonlar kalabalık (sıkışma riski)
SERT = 8.0                # 72 saatlik sert hareket, %
OI_DEGISIM = 10.0         # 24 saatlik açık pozisyon değişimi, %
OI_FIYAT = 3.0            # 24 saatlik fiyat değişimi, %
GORELI_DUSUK, GORELI_YUKSEK = -0.02, 0.03   # coinin fonlaması piyasa ortancasından bu kadar farklıysa
PIYASA_YUKSEK, PIYASA_DUSUK = 0.03, 0.0     # piyasa genelinde ortanca fonlama
EN_AZ_COIN = 10


def _son(fon, saat):
    """Son 'saat' içinde ödenmiş fonlama oranları."""
    if not fon:
        raise VeriYok("fonlama verisi boş")
    sinir = fon[-1][0] - saat * 3_600_000
    return [r for t, r in fon if t > sinir]


@bot(76, "Fonlama Oranı Uç Değer",
     "Vadeli işlemlerde fonlama oranı aşırı yüksekse (kaldıraçlı alıcılar çok kalabalık → düşüş riski) ya da "
     "negatifse (kısa pozisyonlar kalabalık → ani yükseliş / sıkışma riski) uyarır.")
def fonlama_uc(v, h):
    fon = v.fonlama()
    r = sum(_son(fon, 8)) / len(_son(fon, 8))  # son 8 saatin ortalaması (kaynağın ödeme sıklığından bağımsız)
    metin = f"Fonlama %{r:+.3f} / 8 saat"
    if r >= FONLAMA_YUKSEK:
        return uyari(metin + " — kaldıraçlı alıcılar aşırı kalabalık (tarihsel olarak düşüş riski)", "asagi")
    if r <= FONLAMA_NEGATIF:
        return uyari(metin + " — kısa pozisyonlar kalabalık (ani yükseliş / sıkışma riski)", "yukari")
    return normal(metin, "asagi" if r >= 0.03 else "yukari" if r < 0 else None)


@bot(77, "Hareket ve Fonlama",
     "Son 72 saatte sert düşüş ya da yükseliş varken fonlama ne diyor: düşüşte fonlama negatifse (kısalar kalabalık) "
     "toparlanma, düşüşe rağmen pozitifse (kaldıraçlı alıcılar hâlâ temizlenmedi) devam riski; yükseliş kaldıraçla "
     "şiştiyse düşüş riski.")
def hareket_fonlama(v, h):
    fon = _son(v.fonlama(), 72)
    f = sum(fon) / len(fon)
    c = kapanislar(v.mumlar("1h"))
    if len(c) < 73:
        raise VeriYok("72 saatlik fiyat yok")
    p = yuzde(c[-1], c[-73])
    metin = f"72 saatte %{p:+.1f}, ortalama fonlama %{f:+.3f} / 8 saat"
    if p <= -SERT and f < 0:
        return uyari(metin + " — düşüşte kısa pozisyonlar kalabalık (toparlanma / sıkışma ihtimali)", "yukari")
    if p <= -SERT and f >= 0.01:
        return uyari(metin + " — düşüşe rağmen kaldıraçlı alıcılar temizlenmedi (düşüş sürebilir)", "asagi")
    if p >= SERT and f >= FONLAMA_YUKSEK:
        return uyari(metin + " — yükseliş kaldıraçla şişti (sert geri çekilme riski)", "asagi")
    return normal(metin)


@bot(78, "Açık Pozisyon ve Fiyat",
     "Son 24 saatte fiyat düşerken açık pozisyon belirgin azaldıysa (kaldıraç temizlendi → dip yakın olabilir) ya da "
     "arttıysa (düşüşe yeni kısa pozisyonlar giriyor → düşüş sürebilir) uyarır.")
def acik_pozisyon(v, h):
    oi = v.acik_pozisyon()
    gecmis = h.setdefault("oi", [])
    for t, d in oi:  # Binance saatlik geçmiş verir; Hyperliquid yalnızca şimdiki değeri — hafızada biriktirilir
        if not gecmis or t > gecmis[-1][0] + 30 * 60_000:
            gecmis.append([t, d])
    del gecmis[:-40]
    simdi_t, simdi = gecmis[-1]
    eski = [x for x in gecmis if simdi_t - x[0] >= 23 * 3_600_000]
    if not eski or not eski[-1][1]:
        raise VeriYok(f"24 saatlik açık pozisyon geçmişi birikiyor ({len(gecmis)} kayıt)")
    o = yuzde(simdi, eski[-1][1])
    c = kapanislar(v.mumlar("1h"))
    p = yuzde(c[-1], c[-25])
    metin = f"24 saatte fiyat %{p:+.1f}, açık pozisyon %{o:+.1f}"
    if p <= -OI_FIYAT and o <= -OI_DEGISIM:
        return uyari(metin + " — düşüşte pozisyonlar kapandı, kaldıraç temizlendi (dip yakın olabilir)", "yukari")
    if p <= -OI_FIYAT and o >= OI_DEGISIM:
        return uyari(metin + " — düşüşe yeni kısa pozisyonlar giriyor (düşüş sürebilir)", "asagi")
    if p >= OI_FIYAT and o >= OI_DEGISIM:
        return normal(metin + " — yükselişe yeni para giriyor", "yukari")
    if p >= OI_FIYAT and o <= -OI_DEGISIM:
        return normal(metin + " — yükseliş kısa kapanışlarıyla (zayıf olabilir)", "asagi")
    return normal(metin)


def _ortanca(g):
    f = g.fonlamalar()
    if len(f) < EN_AZ_COIN:
        raise VeriYok(f"yalnızca {len(f)} coinin fonlama verisi var")
    return f, statistics.median(f.values())


@bot(79, "Göreli Fonlama",
     "Coinin fonlama oranını piyasadaki diğer coinlerinkiyle kıyaslar: diğerlerinden belirgin düşükse (bu coinde kısa "
     "pozisyonlar kalabalık → sıkışma ihtimali) yükseliş, belirgin yüksekse (kaldıraçlı alım bu coinde yığılmış) "
     "düşüş riski der. Piyasanın genel havasından bağımsızdır.")
def goreli_fonlama(v, h):
    f, ort = _ortanca(v.genel)
    if v.sembol not in f:
        raise VeriYok("bu coinin fonlama verisi yok")
    fark = f[v.sembol] - ort
    metin = f"24 saatlik fonlama %{f[v.sembol]:+.3f}, piyasa ortancası %{ort:+.3f} (fark {fark:+.3f})"
    if fark <= GORELI_DUSUK:
        return uyari(metin + " — bu coinde kısa pozisyonlar diğerlerinden kalabalık (sıkışma ihtimali)", "yukari")
    if fark >= GORELI_YUKSEK:
        return uyari(metin + " — kaldıraçlı alım bu coinde yığılmış (geri çekilme riski)", "asagi")
    return normal(metin)


@bot(80, "Piyasa Fonlaması",
     "Tüm coinlerin ortanca fonlama oranı: piyasa genelinde kaldıraçlı alım aşırıysa düşüş, fonlama sıfırın altına "
     "indiyse (piyasa genelinde kısa pozisyonlar kalabalık, korku) toparlanma ihtimali der.")
def piyasa_fonlamasi(v, h):
    f, ort = _ortanca(v.genel)
    metin = f"{len(f)} coinin ortanca fonlaması %{ort:+.3f} / 8 saat"
    if ort >= PIYASA_YUKSEK:
        return uyari(metin + " — piyasa genelinde kaldıraçlı alım aşırı (düşüş riski)", "asagi")
    if ort <= PIYASA_DUSUK:
        return uyari(metin + " — piyasa genelinde kısa pozisyonlar kalabalık (toparlanma ihtimali)", "yukari")
    return normal(metin)
