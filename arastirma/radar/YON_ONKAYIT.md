# AL sonrasında gerçekten yükseldi mi? 13 Aralık 2026 · ön kayıt

Kullanıcının önceliği tek tek hatalı AL sayısını azaltmak. Bir saat içinde bir kez işlem fırsatı değerlendirilir. Ana vade mevcut bot karnesindeki 24 saattir. Ufak bir anlık yükselişi başarı saymak yerine iki koşul birden aranır.

1. Karar saatindeki kapalı fiyatın 24 saat sonraki kapanışa kadar artması.
2. Sinyali izleyen saat kapanışında alıp 24 saat tutunca iki yönde %0,15 giderden sonra kâr olması.

Bu çalışmada hedef, stop, ileri fiyatın tepe değeri veya süre ayarı yok. Önceki 72 saatlik çalışmalardaki +%10 temas olasılığı veya ortalama net getiri hedeflerinden farklı bir ikili sınıflandırma. Sınama sonrası eşik, veri, yöntem veya hedef değiştirilmeyecek. Sıfır kayıp garantisi mümkün değil. Alım etiketi hiçbir adaya verilmemesi de geçerli bir sonuç.

## Veri ve yöntem

[Önceki kayıt](ONKAYIT.md) ile aynı özet değerleri doğrulanan saatlik ve günlük arşivler, aynı dönemler. Bu takvim daha önce araştırıldı. Dolayısıyla sonuçlar yeni, bağımsız bir piyasa örneği sayılamaz. Bugünkü tarama evreninin arşivde daha fazla temsil edilmesi ve işlemden kaldırılan coinlerde son fiyatların eksik olması sınırlamadır.

İlk %40 yalnız eğitim, sonra altı ardışık sınav dönemi. Her dönemin öncesindeki en az 74 saat eğitim dışında. Her dönemde eski ağırlıklı bot skorunu ve bildirim sınırını yalnız eğitimden yeniden hesapla. Önceki H0 ile aynı likidite, oynaklık, ATR ve 169 saat süreklilik şartları. Son 26 saat yeni giriş almaz. Coin başına bir pozisyon. Aynı saatte kapanan pozisyona tekrar girme. Sinyalden sonra fiyat yolu kaybolursa başarı yazma. Eksik yolda mevcut son fiyatı kullan, hiç girilememişse getiriyi sıfır say. Kayıp kayıtları ayrıca tam kayıp ile hesapla. Ana gecikme bir saat. Sıfır ve iki saat ile her yönde %0,10, %0,15, %0,25 maliyeti de çalıştır.

- F tabanı uygun her anda.
- P0 ağırlıklı AL alt sınırını geçince.
- P1 P0 içindeki en yüksek skorlu %10 diliminde (H0).
- P2 P1 ile birlikte önceki 24 saatin dibini kırıp geri alma ve yüksek hacim (H1). Bu kez 24 saat sonra hem yükselme hem net kazanma sorusu.
- P3 P0 ve ikili model puanı en az 0,60.
- P4 P1 ve ikili model puanı en az 0,60.
- P5 P3, ayrıca puan en az 0,65. Aynı saatte yalnız model puanı en yüksek coin, eşitlikte alfabetik ilk. Zaten açıksa sıradakini seçme.

İkili model önceki H2 girdilerine şu yeni bilgileri ekler. Aynı anda uygun coinlerde son 1 saat ve 24 saatte artıda olanların oranı, son bir saatte BTC'ye göre getiri farkı, son bir saatin toplam aralığında kapanış yeri ve son 24 saatlik fiyat dağılımında son dört saatin işlem hacmi payı. Ağırlıklı bot skoru modelin girdisi değildir. Eğitimde her altıncı UTC saati ve o andaki uygun coinler. Hedef iki koşulun birlikte doğru olması. Kopuk sonuç başarısızdır. Doğrusal lojistik regresyon, eğitimde hesaplanan standartlaştırma, girdileri ±6 standart sapmada kes, sabit terim cezasız, L2 katsayısı 0,01 × n. Bu ham puan, kalibre edilmiş kişisel güven yüzdesi değildir. Modelin kare olasılık hatasını (Brier) her katta aynı eğitimdeki sabit oranla karşılaştır.

Ayrıca eşik ayarlamadan BTC ve ETH günlük SMA50 geçişlerinden sonra bir gün sonraki ham yönü ve bir gün gecikmeli 24 saat net sonucu ayrı raporla. Trendin asıl vadesi değişkendir. Buradaki kısa dönem karşılaştırmasını uzun dönem portföy büyümesine karıştırma.

## Karar

Ana koşulda en az 100 işlem ve 60 farklı UTC giriş günü, ortak başarı ≥ %60, en az 10 işlemli altı dönemin en az beşinde hem ≥ %55 hem pozitif ortalama net, tümünde pozitif işlem ve eşit gün ortalaması (tüm dönemler toplandığında), en iyi beş gün çıkarılınca da pozitif eşit gün ortalaması. Gecikme ve ücretin dokuz birleşiminde hem ortalama hem tam kayıp stresi pozitif. UTC haftalarını tek parça çekerek 10.000 bootstrap tekrarı, tohum 20261213. Altı adayın eşit gün ağırlıklı başarı ve net getiri ölçümleri için tek yönlü %5 / 12 alt sınırları sırasıyla %50 ve 0 üzerinde olmalı. Modellilerde ayrıca genel Brier hatası sabit orandan düşük olmalı. Birden çok geçerse en yüksek başarı alt sınırı, eşitlikte düşük numara.

Geçmişte tüm şartları sağlayan yöntem dahi ayrı ileri sınavda en az 90 tam takvim günü ve 100 olgunlaşmış işlem ile doğrulanmadan AL gösterilmeyecek. Otomatik terfi yok. Günlük trendin üstüne geçmek, tarama puanı ve hacim patlaması tek başına bu kısa vadeli kanıt yerine geçmez. Sonuçlardan bağımsız olarak P1 ve P2 için ayrı 24 saatlik kâğıt ölçümü başlatılacak. Geçmeyen yöntemler yeni ön kayıt ve bağımsız sınav olmadan alıma dönüşmez.
