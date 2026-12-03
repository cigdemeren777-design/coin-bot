# 70 Coin İzleme Botu

Her bot **tek bir görev** yapar: piyasayı izler, koşulu oluşursa uyarı verir. Botlar aralarında sohbet eder ve bir **denetçi** hepsini kontrol eder.
**Gerçek alım-satım yok, API anahtarı yok, yapay zekâ kullanılmaz** (çalışırken token harcamaz).

## Nasıl çalışır

- GitHub Actions her saat (xx:07) `calistir.py` dosyasını çalıştırır (`.github/workflows/coin-botlari.yml`).
- Sonuçlar `panel/uyarilar.json` dosyasına yazılır, `panel/botlar.html` sayfasında görünür.
- Bir uyarı **ilk oluştuğunda** "yeni uyarı" sayılır; aynı uyarı devam ettikçe tekrar bildirilmez.
- Veri kaynakları: Binance herkese açık piyasa verisi (`data-api.binance.vision`), alternative.me, CoinGecko.

## Ayarlar (GitHub → Settings → Secrets and variables → Actions)

| Ad | Tür | Ne işe yarar |
|---|---|---|
| `COIN_SEMBOLLER` | Variable | İzlenecek coinler, ör. `BTCUSDT,ETHUSDT,SOLUSDT` (varsayılan `BTCUSDT,ETHUSDT`) |
| `TELEGRAM_TOKEN` | Secret | (İsteğe bağlı) Yeni uyarıları Telegram'a göndermek için bot anahtarı |
| `TELEGRAM_CHAT_ID` | Secret | (İsteğe bağlı) Mesajların gideceği sohbet numarası |

## Elle çalıştırma ve test

```bash
python calistir.py                    # gerçek veriyle çalıştır
python -m unittest discover -b -s tests   # internetsiz test (sahte veri)
```

## Botlar arası sohbet

Her çalışmada, her coin için botlar bir sohbet yürütür (`botlar/sohbet.py`). Panelde **💬 Sohbet** sekmesinde görünür.

1. **Gözlem:** Uyarı veren her bot ne gördüğünü ve yön görüşünü söyler.
2. **Katılma / itiraz:** Farklı kategorideki botlar kendi ölçümlerine dayanarak katılır veya itiraz eder.
3. **Bilgi alışverişi:** Bot, ilgili uzmana soru sorar ve cevaba göre yorum yapılır. Örnekler:
   - Kırılım botları → #41 Hacim: "Bu kırılımda hacim var mı?"
   - Aşırı alım/satım botları → #16 ADX: "Trend ne kadar güçlü?"
   - Balina/baskı botları → #52 Emir defteri: "Defter bu baskıyı destekliyor mu?"
   - Ani hareket botları → #61 Korku endeksi, #65 BTC'ye göre güç
4. **Özet:** #70 Konsensüs botu tartışmayı puanlar ve sonucu söyler.

Sohbet yapay zekâ kullanmaz, kurallara göre üretilir. Bu yüzden ücretsizdir ve token harcamaz.

## 🛡️ Denetçi

`botlar/denetci.py` her çalışmada diğer botları denetler. Panelde **🛡️ Denetim** sekmesinde görünür.

| Kontrol | Ne yapar |
|---|---|
| Sınav | 36 bota cevabı bilinen yapay piyasa senaryoları çözdürür. Bot doğru uyarıyı vermeli, sakin piyasada ise boşuna uyarmamalı. |
| Sağlık | Çöken veya sürekli veri alamayan botları işaretler. |
| Bağımsız doğrulama | #1, #2, #3, #4, #9, #41'in sonucunu ayrı kodla yeniden hesaplar ve karşılaştırır. |
| Mantık | Birbirini dışlayan uyarıları yakalar (ör. hem aşırı alım hem aşırı satım) ve "A varsa B de olmalı" kurallarını kontrol eder. |
| Gürültü | Çalışmaların %70'inden fazlasında uyarı veren botu "çok gürültülü" sayar. |

Sonuç her bot için **SAĞLAM / ŞÜPHELİ / ARIZALI** olarak verilir. **ARIZALI** botlar o çalışmada sohbetten, konsensüsten ve Telegram bildirimlerinden çıkarılır. Bir bot arızalı duruma düştüğünde Telegram'a ayrıca haber gider.

## AL / SAT / BEKLE kararı ve sinyal karnesi

Her saat, her coin için panelin en üstünde bir karar gösterilir (`botlar/karne.py`):

- Her botun görüşü puanlanır: uyarı veren bot 2 puan, sadece görüş bildiren bot 1 puan. Denetçinin susturduğu botlar sayılmaz.
- Yükseliş puanı toplamın **%70'i veya fazlasıysa → AL**, **%30'u veya azıysa → SAT**, arada kalırsa ya da toplam 6 puandan azsa **→ BEKLE**.

**Karne:** Her yeni karar (karar değiştiğinde ya da 24 saatte bir) o anki fiyatla kaydedilir. 24 saat sonra fiyata bakılır:

| Karar | Doğru sayılır, eğer 24 saat sonra… |
|---|---|
| AL | fiyat yükselmişse |
| SAT | fiyat düşmüşse |
| BEKLE | fiyat ±%2'den az oynamışsa |

Panelin **📊 Karne** sekmesi isabet oranını, ortalama getiriyi ve son 30 sinyali gösterir. En az 20 AL/SAT sinyali sonuçlandıktan sonra isabet %50'nin (yazı-tura) altındaysa denetçi #70'i **ŞÜPHELİ** işaretler ve sohbette uyarı verir. Karar değiştiğinde Telegram'a bildirim gider.

> Kararlar test aşamasındadır. Gerçek parayla kullanmadan önce karnenin birkaç hafta boyunca yazı-turadan anlamlı şekilde iyi olduğunu görün.

## Bot listesi

### Fiyat hareketleri

| # | Bot | Görevi |
|---|---|---|
| 1 | Ani Saatlik Hareket | Son kapanan saatlik mumda fiyat %3 veya daha fazla oynarsa uyarır. |
| 2 | Büyük 24 Saat Hareketi | 24 saatlik değişim %8'i aşarsa uyarır. |
| 3 | 24s Zirve Kırılımı | Saatlik kapanış son 24 saatin en yükseğini geçerse uyarır. |
| 4 | 24s Dip Kırılımı | Saatlik kapanış son 24 saatin en düşüğünün altına inerse uyarır. |
| 5 | 7 Gün Zirve Kırılımı | Saatlik kapanış son 7 günün en yükseğini geçerse uyarır. |
| 6 | 7 Gün Dip Kırılımı | Saatlik kapanış son 7 günün en düşüğünün altına inerse uyarır. |
| 7 | 52 Hafta Zirvesine Yakınlık | Fiyat son 1 yılın zirvesine %3 kadar yaklaşırsa uyarır. |
| 8 | Yuvarlak Seviye Geçişi | Fiyat önemli bir yuvarlak seviyeyi (ör. 100.000, 3.000) geçerse uyarır. |
| 9 | 15dk Ani Mum | Tek bir 15 dakikalık mumda %2 veya daha fazla hareket olursa uyarır. |
| 10 | Mum Serisi | Art arda 6 aynı renk saatlik mum oluşursa uyarır. |

### Trend

| # | Bot | Görevi |
|---|---|---|
| 11 | EMA20/50 Kesişimi (1s) | Saatlik grafikte EMA20, EMA50'yi keserse uyarır. |
| 12 | EMA50/200 Kesişimi (1s) | Saatlik grafikte EMA50, EMA200'ü keserse uyarır. |
| 13 | Günlük Altın/Ölüm Kesişimi | Günlük SMA50, SMA200'ü keserse uyarır. |
| 14 | Günlük MA200 Geçişi | Günlük kapanış 200 günlük ortalamayı keserse uyarır. |
| 15 | Günlük MA50 Geçişi | Günlük kapanış 50 günlük ortalamayı keserse uyarır. |
| 16 | ADX Güçlü Trend Başlangıcı | Saatlik ADX 25'in üzerine çıkarsa (trend güçleniyor) uyarır. |
| 17 | Supertrend Dönüşü (1s) | Saatlik Supertrend yön değiştirirse uyarır. |
| 18 | Ichimoku Bulut Kırılımı (1s) | Saatlik kapanış Ichimoku bulutunun üstüne/altına çıkarsa uyarır. |
| 19 | Parabolik SAR Dönüşü (1s) | Saatlik Parabolik SAR yön değiştirirse uyarır. |
| 20 | Regresyon Eğimi Dönüşü | Son 24 saatlik doğrusal trend eğimi yön değiştirirse uyarır. |

### Momentum

| # | Bot | Görevi |
|---|---|---|
| 21 | RSI Aşırı Alım (1s) | Saatlik RSI 70'in üzerine çıkarsa uyarır. |
| 22 | RSI Aşırı Satım (1s) | Saatlik RSI 30'un altına inerse uyarır. |
| 23 | Günlük RSI Uç Bölge | Günlük RSI 75 üstü veya 25 altındaysa uyarır. |
| 24 | MACD Kesişimi (1s) | Saatlik MACD çizgisi sinyal çizgisini keserse uyarır. |
| 25 | MACD Sıfır Geçişi (1s) | Saatlik MACD çizgisi sıfırı geçerse uyarır. |
| 26 | Stokastik RSI Dönüşü | Stokastik RSI aşırı bölgede yön değiştirirse uyarır. |
| 27 | RSI Uyumsuzluğu | Fiyat yeni zirve/dip yaparken RSI onaylamazsa (uyumsuzluk) uyarır. |
| 28 | Williams %R Uç Bölge | Saatlik Williams %R -5 üstü veya -95 altındaysa uyarır. |
| 29 | CCI Uç Bölge | Saatlik CCI ±200'ü aşarsa uyarır. |
| 30 | Momentum (ROC) Patlaması | 12 saatlik değişim hızı %5'i aşarsa uyarır. |

### Volatilite

| # | Bot | Görevi |
|---|---|---|
| 31 | Bollinger Üst Bant Taşması | Saatlik kapanış Bollinger üst bandının dışına çıkarsa uyarır. |
| 32 | Bollinger Alt Bant Taşması | Saatlik kapanış Bollinger alt bandının altına inerse uyarır. |
| 33 | Bollinger Sıkışması | Bant genişliği son 5 günün en dar seviyesine inerse (büyük hareket yaklaşıyor) uyarır. |
| 34 | ATR Patlaması | Saatlik ATR son 100 saatin ortalamasının 2 katına çıkarsa uyarır. |
| 35 | Sessizlik Alarmı | Günlük volatilite son 60 günün en düşüğüne inerse uyarır. |
| 36 | Keltner Kanalı Kırılımı | Saatlik kapanış Keltner kanalının dışına çıkarsa uyarır. |
| 37 | Uzun Fitil (Ret Mumu) | Saatlik mumda gövdenin 2 katından uzun fitil oluşursa (fiyat reddedildi) uyarır. |
| 38 | Günlük Aralık Genişlemesi | Dünkü günlük aralık son 20 günün ortalamasının 2 katıysa uyarır. |
| 39 | Donchian 20 Gün Kırılımı | Günlük kapanış 20 günlük kanalın dışına çıkarsa uyarır. |
| 40 | Volatilite Rejim Değişimi | Son 24 saatin oynaklığı haftalık oynaklığın 1.8 katına çıkarsa uyarır. |

### Hacim

| # | Bot | Görevi |
|---|---|---|
| 41 | Saatlik Hacim Patlaması | Saatlik hacim son 24 saatin ortalamasının 3 katına çıkarsa uyarır. |
| 42 | Hacimsiz Hareket | Fiyat 6 saatte %2+ hareket ederken hacim ortalamanın altında kalırsa (zayıf hareket) uyarır. |
| 43 | Günlük Hacim Patlaması | Dünkü günlük hacim son 30 günün ortalamasının 2 katıysa uyarır. |
| 44 | OBV Uyumsuzluğu | Fiyat ile OBV (hacim akışı) 24 saatte zıt yönde giderse uyarır. |
| 45 | 24s VWAP Geçişi | Fiyat son 24 saatin hacim ağırlıklı ortalamasını (VWAP) keserse uyarır. |
| 46 | Alıcı/Satıcı Baskın Hacim | Son 6 saatte piyasa alımlarının oranı %60 üstü veya %40 altıysa uyarır. |
| 47 | İşlem Sayısı Patlaması | Saatlik işlem adedi son 24 saatin ortalamasının 3 katına çıkarsa uyarır. |
| 48 | Hacim Kuruması | Son 6 saatin hacmi haftalık ortalamanın %40'ının altına düşerse uyarır. |
| 49 | MFI Uç Bölge | Saatlik Para Akışı Endeksi (MFI) 80 üstü veya 20 altıysa uyarır. |
| 50 | Chaikin Para Akışı | 20 saatlik Chaikin Para Akışı ±0.25'i aşarsa uyarır. |

### Emir defteri ve anlık işlemler

| # | Bot | Görevi |
|---|---|---|
| 51 | Alış/Satış Duvarı | Fiyatın %2 yakınında ortalamanın 8 katı büyüklüğünde emir duvarı varsa uyarır. |
| 52 | Emir Defteri Dengesizliği | Fiyatın %1 yakınındaki alış/satış emirleri 2 kat dengesizse uyarır. |
| 53 | Spread Genişlemesi | Alış-satış fiyat farkı %0.05'i aşarsa (likidite çekildi) uyarır. |
| 54 | Balina İşlemi | Son işlemlerde tek seferde balina büyüklüğünde (BTC 2M $, ETH 1M $, diğer 250K $) işlem varsa uyarır. |
| 55 | Agresif Satış Baskısı | Son 1000 işlemde piyasa satışlarının payı %65'i aşarsa uyarır. |
| 56 | Agresif Alış Baskısı | Son 1000 işlemde piyasa alımlarının payı %65'i aşarsa uyarır. |
| 57 | Likidite Çekilmesi | Fiyatın %1 yakınındaki toplam emir miktarı önceki ölçümlere göre yarıya inerse uyarır. |
| 58 | Balina Kümesi | Son işlemlerde 10'dan fazla büyük işlem (BTC 500K $, ETH 250K $, diğer 100K $) varsa uyarır. |
| 59 | İşlem Hızı Patlaması | Son 1000 işlem, önceki ölçümlerin ortalamasından 3 kat hızlı gerçekleştiyse (panik/coşku) uyarır. |
| 60 | Destek Duvarı Kırıldı | Önceki ölçümdeki en büyük alış duvarının altına inilirse uyarır. |

### Piyasa geneli, formasyonlar ve özet

| # | Bot | Görevi |
|---|---|---|
| 61 | Korku & Açgözlülük Uç Değer | Korku-Açgözlülük endeksi 20 altı veya 80 üstüyse uyarır. |
| 62 | Korku & Açgözlülük Ani Değişim | Endeks bir günde 15 puandan fazla değişirse uyarır. |
| 63 | BTC Dominans Değişimi | Bitcoin'in piyasa payı 24 saatte 1 puandan fazla değişirse uyarır. |
| 64 | Toplam Piyasa Değeri Hareketi | Tüm kripto piyasasının değeri 24 saatte %5'ten fazla değişirse uyarır. |
| 65 | BTC'ye Göre Güç | Coin 24 saatte BTC'den %5 daha iyi veya kötü performans gösterirse uyarır. |
| 66 | BTC Korelasyon Kopması | Coin'in BTC ile 30 günlük korelasyonu 0.3'ün altına düşerse uyarır. |
| 67 | Günlük Yutan Mum | Günlük grafikte yutan (engulfing) mum formasyonu oluşursa uyarır. |
| 68 | Haftalık Açılış Geçişi | Fiyat bu haftanın açılış fiyatını keserse uyarır. |
| 69 | Aylık Açılış Geçişi | Fiyat bu ayın açılış fiyatını keserse uyarır. |
| 70 | Uyarı Konsensüsü | Diğer 69 bottan en az 6'sı aynı yönde uyarı verirse güçlü sinyal olarak bildirir. |

> Bu botlar bilgi amaçlıdır, finansal tavsiye değildir.
