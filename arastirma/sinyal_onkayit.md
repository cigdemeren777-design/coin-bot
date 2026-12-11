# Ön kayıt: kısa vadeli AL sinyalleri daha güvenilir yapılabilir mi? (11 Aralık 2026)

Bu dosya sonuçlara bakılmadan önce yazıldı. Adaylar, çıkış kuralı ve geçme şartları sonradan değiştirilmez.

## Veri ve yöntem
- Geri test dökümü: 116 coin (50'si sonradan delist), saatlik, 2024-01 → 2026-12; `geritest.donemler` ile aynı
  6 sınama dönemi (ilk %40 yalnız öğrenme). Her dönemde yalnızca o dönemden önce sonucu kesinleşmiş veri kullanılır.
- İşlem: sinyal saatinin kapanışında al; zarar-durdur giriş − min(3 × günlük ATR, %10); en fazla 72 saat tut.
  Çıkış iki türlü raporlanır: (E1) hedefsiz, (E2) +%10 hedef (aynı saatte stop ve hedef görülürse stop sayılır).
  Hangi çıkışın kullanılacağı her dönemde yalnız öğrenme verisinde seçilir.
- Maliyet: alım + satım toplam %0,2. Bir coinde aynı anda tek işlem.
- Taban: aynı dönemlerde rastgele giriş.

## Adaylar
- C1 Bugünkü güçlü AL: bot skoru, öğrenme dönemindeki AL skorlarının en güçlü %10'u.
- C2 Sert düşüş sonrası: son 24 saatte coin ≤ −%10.
- C3 C2 + BTC de son 24 saatte düşüşte (b < 0).
- C4 Son 72 saatte coin ≤ −%20.
- C5 C1 + son 24 saatte coin ≤ −%5.
- C6 Öğrenen model (lojistik regresyon, yalnız geçmiş fiyat bilgileri: 6/24/72/168 saatlik değişim, BTC'nin
  24/72 saatlik değişimi, hacim oranı (24 saat / son 7 günün ortalaması), 7 günlük tepeye uzaklık, 24 saatlik
  dibe uzaklık, ATR, coin ve BTC 50 günlük ortalamanın üstünde mi). Hedef: 72 saat içinde stoptan önce +%10.
  Öğrenme verisindeki skorların en üst %2'si.
- C7 C6, en üst %5.

## Geçme şartları (hepsi)
1. Tüm sınama dönemleri birlikte: işlem başına ortalama net getiri ≥ +%1,0.
2. 6 dönemin en az 5'inde ortalama net > 0.
3. Gün bazında (aynı gün açılan işlemlerin ortalaması tek gözlem): ortalama > 0 ve en az 30 farklı gün.
4. 1 saat geç girişte de ortalama net > 0.
5. Stoptan önce +%10'a ulaşma oranı, rastgele girişten en az 10 puan yüksek.

Birden fazla aday geçerse gün bazında ortalaması en yüksek olan seçilir. Hiçbiri geçmezse canlı sinyaller
değiştirilmez ve bu dürüstçe raporlanır.
