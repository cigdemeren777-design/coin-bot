# Grafikte hangi gözlemler var?

Bu not [aynı saatteki seçim sınavının](SECIM_ONKAYIT.md) yalnız gösterimini açıklar. Yeni sinyal, eşik veya kabul kuralı eklemez. Yeni dökümün sonuçları görülmeden yazıldı.

- Karar anında bilinen son kapanış sıfırdır. İlk grafikte her saat için o andaki fiyata göre değişim, ortanca, ortalama ve %25–%75 aralığı birlikte gösterilir. Kesintisiz yolu o saate ulaşmış olanların sayısı her noktada kaydedilir. Bu bant gelecek fiyatın güven aralığı olamaz.
- Net dağılımda %0,15'er alış ve satış gideri var. Kararın bir saat sonrasında girip oradan 24 saat sonra çıkılır. Masraf sonrası getiriler, tam yolu olanlar için −%10, −%5, −%2, %0, %2, %5 ve %10 sınırlarında gruplanır. Sıfır kâr sayılmaz. Giriş günü ortalamasıyla işlem ortalaması birbirine karıştırılmaz.
- Ayrı 72 saatlik görselde kararın bir saat sonrasındaki fiyattan başla. Sonraki 72 tam saat içinde +%10 ya da karar saatinin günlük ATR/fiyat oranının üç katı (en çok %10) kadar aşağıdaki zarar-durdur seviyesine ilk teması bul. Aynı saatte iki temas olursa stop. Eksik yoldan sonraki değeri kullanma. Veri kopmadan görülen ilk temas geçerlidir. Ortak takvimin son 73 saatini bu karşılaştırmaya alma. Hiç temas olmayan ve yolu bilinmeyenler ayrı. Aynı sinyallerin daha uzun ufkunu betimlediği için yollar çakışabilir. Sonuçlar toplam portföy getirisi değildir.
- Sakin ve hareketli grupları yalnız P1 için hesapla. Karar anına kadar kapanmış son 31 ardışık günlük fiyatın 30 log getirisinin örnek standart sapmasını al. Sınırı farklı saatlerde daha önce seçilen en son 2.000 P1 gözleminin 33. yüzdeliğiyle belirle. Aynı saattekiler bir eşik kullanır. En az 100 önceki geçerli ölçüm yoksa veya günler kesikse sınıfsız bırak. Sınıfsızlar genel karnede kalır. Önceki deneyin sabit başlangıç değerini geçmişe taşıma.
- Sembol dökümü ilk iki saatlik yöntemin geçmiş denemeleridir. Seyrek işlemlerde tek kayıp veya kazanç ortalamayı çok değiştirebilir. Coinleri bu tabloya göre sıralayıp yeni işlem önermiyoruz.

## İleri ölçümün ayrı kontrolü

`python arastirma/radar/yon_ileri.py veri` aynı taramadaki özet, sürüm, hafıza ve coin dosyalarını okur.
Ondalık aritmetikle maliyeti yeniden hesaplar, başlangıç ve vade saatlerini, eşik ile puanı, 25 kapanışı,
çakışmaları ve varsa grafikteki ortak fiyatları karşılaştırır. Elde bulunan fiyatları denetler. Yeni
bir piyasa kaynağı değildir. Sonuçlar önceden saklanmış fiyatlardan yeniden hesaplanamıyorsa başarı
yazılmaz. Örnek sayısına ulaşmak tek başına AL açmaz. Bu betik hiçbir dosyayı değiştirmez ve mesaj göndermez.
