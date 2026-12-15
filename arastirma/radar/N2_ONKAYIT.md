# N2 gölge modeli · 15 Aralık 2026 · Sonuçtan önce sabitlenen kurallar

**Soru:** N1'i her ay o güne kadarki veriyle yeniden eğitmek, 13 Aralık'ta dondurulmuş N1'den daha iyi
sonuç verir mi? N2 yalnızca bunu ölçer. Canlı kararı, paneldeki etiketleri, Telegram bildirimlerini, N1
onayını ve kâğıt işlemleri **değiştirmez**. Emir yoktur. Otomatik terfi yoktur.

## Model (değiştirilmez)

- N1 ile aynı 16 girdi (`net1.ISIM`), aynı iki ağaç topluluğu ve ayarlar (`net1.PARAM`: 60 adım, 7 yaprak,
  en az 250 örnek, öğrenme 0,05, L2=10, tohum 20261214), aynı hedef: 1 saat gecikmeli alış, 24 saat tutuş,
  her yönde %0,15 gider; 24 saatte fiyat artışı ve net kâr birlikte başarı. Eğitimde net getiri ±%15 ile
  sınırlı, eksik yol başarısız ve −%15 (N1 ile aynı).
- Aynı eşikler: getiri tahmini en az **%0,30** ve ortak başarı puanı en az **0,52**.
- Kod: `arastirma/radar/n2.py` (N1'in `net1.py` fonksiyonlarını aynen kullanır).

## Eğitim

- İlk eğitim 15 Aralık 2026, sonra **her ayın 1'i 05:17 UTC** (`.github/workflows/n2-egitim.yml`).
- Veri: geri testin o anki saatlik dökümü (`arastirma` dalı, `noktalar.json.xz`). Uygun satırlar, her 6.
  UTC saati, sonucu olgunlaşmış (dökümün son saatinden en az 74 saat önce). Veri ve model SHA256 değerleri
  `n2_egitim.json` dosyasına yazılır.
- Eğitim başarısız olursa o ay önceki model sürer. Ayar, eşik veya girdi hiçbir eğitimde değiştirilmez.

## Canlı gölge kaydı

- Yalnız güncel rejimli bot kuralının AL dediği ve N1'in de değerlendirdiği uygun coinler (R1 evreni).
- Modelin son eğitim saatinden 74 saat geçmeden kayıt yok (eğitimle örtüşme olmasın).
- Ayrı defter `N2` (`ozet.json` → `radar.deney.yon24.N2`), N1 ile birebir aynı ölçüm: sinyal anından
  sonraki ilk saat kapanışı giriş, 25. saat kapanışı çıkış, yön başına %0,15 gider; aynı coin defter
  içinde 25 saat tekrar açılmaz; eksik yol başarı sayılmaz. Her kayıt hangi model sürümüyle açıldığını tutar.

## Değerlendirme (ilk kez en erken 15 Mart 2027)

Değerlendirme ancak **en az 90 tam gün** geçtiğinde ve **N2 ile N1'in her birinde en az 100 tamamlanmış
işlem** olduğunda yapılır. Düşüş piyasasında işlem az gelirse süre uzar; erken bakılıp karar verilmez.

Birincil ölçü: eşit ağırlıklı giriş günü net ortalaması (aynı günün işlemleri tek gözlem). Ayrıca işlem
ortalaması, ortancası, kârlı oran ve eksik kayıt sayısı raporlanır.

**N2 terfi önerisi için hepsi gerekir:**
1. N2 gün ortalaması > 0.
2. N2 gün ortalaması > N1 gün ortalaması (aynı dönem).
3. En iyi 5 gün çıkarıldığında N2 gün ortalaması > 0.
4. Hafta blokları ile 10.000 tekrarlı önyüklemede N2 gün ortalamasının tek taraflı %5 alt sınırı > 0.

Biri sağlanmazsa N2 terfi etmez; ya gölgede sürer ya da kapatılır. Aynı dönem verisine bakılarak eşik veya
ayar değiştirilip yeniden denenmez. Terfi kararı her durumda kullanıcıya sorulur.

## Bilinen sınırlar

Eğitim verisi bugün Binance'te listelenen coinlerden oluşur (seçim yanlılığı). Canlı tarama evreni
(30–100 coin) eğitim evreninden farklıdır. 90 gün tek bir piyasa rejimine denk gelebilir. Olumlu sonuç
gelecekte kâr güvencesi değildir.
