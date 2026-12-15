# AL sonrası 24 saat · 13 Aralık 2026

[Ön kayıt](YON_ONKAYIT.md) d421b8c sürümünde kilitlendi. [Ayrıntılı sayımlar](yon.json) her dönemi ve tüm gecikme ve ücret denemelerini içerir. 99 sembol, 1.563.750 saatlik kayıt, ileri yürüyen 6 sınav. 8 Mart 2025 öncesi gözlemler ilk eğitimde kullanıldı. Eğitim ile sınav arasında en az 74 saat var. Dönemler önceki çalışmalarda da incelendi. Gerçek gelecek verisi sayılmaz.

> **Veri notu** — Bu sonuçlar ilk saatlik dökümü kullanır. O sürümde 24 saatlik
> çıkış fiyatı bulunmayan karar satırları üretilmiyordu. Özellikle listeden kalkan
> paritelerde son gözlemler kaybolmuş olabilir. İlk çalışmanın sayılarını burada koruduk.
> [Düzeltmenin kapsamı](../../ARASTIRMA.md) daha sonraki dökümler için geçerli.

**Yükseldi** sütunu sinyalden tam 24 saat sonra fiyatı daha yüksek olanları sayar. **Net kâr** sütunu, sinyalden 1 saat sonraki kapanıştan alıp 24 saat tutan ve yön başına %0,15 gider ödeyen denemeyi sayar. **İkisi birlikte** sütunu her iki koşulu da karşılayanları gösterir. Bir saat gecikme nedeniyle bu iki ölçümün başlangıç ve bitiş fiyatları farklıdır. Getiriler USDT cinsinden ve işlem başınadır.

| Araştırma | İşlem | Giriş günü | Yükseldi | Net kâr | İkisi birlikte | Oran | Ortalama net |
|---|---:|---:|---:|---:|---:|---:|---:|
| F · Uygun her an | 20.145 | 643 | 9.440 | 8.596 | 7.941 | %39,42 | −%0,37 |
| P0 · Ağırlıklı puan | 5.946 | 597 | 2.912 | 2.722 | 2.481 | %41,73 | −%0,24 |
| P1 · En yüksek puan dilimi | 1.364 | 282 | 753 | 690 | 646 | %47,36 | +%0,42 |
| P2 · Hacimli dönüş teyidi | 406 | 132 | 245 | 230 | 207 | %50,99 | +%0,80 |
| P3 · Puan ve sınıflandırıcı | 7 | 2 | 7 | 7 | 7 | %100 | +%6,28 |
| P4 · Güçlü puan ve sınıflandırıcı | 4 | 2 | 4 | 4 | 4 | %100 | +%2,75 |
| P5 · Daha yüksek eşik, tek seçim | 0 | 0 | 0 | 0 | 0 | — | — |

**Hiçbir aday geçmedi.** P3 ve P4 yalnız iki güne yığıldı. Aynı piyasadaki işlemler bağımsız değil. Altı dönemin dördünde örnek yok. Modelin kare olasılık hatası 0,23994 ile basit eğitim oranının 0,23887 değerinden daha yüksek. Modeli canlı AL üretimine bağlamadık. Sinyal üretmeyen P5 için isabet oranı tanımsızdır.

P2’de fiyatın yükselme oranı %60,34 olmasına rağmen iki koşulu birlikte sağlayanların oranı farklı dönemlerde %22,4 ile %63,8 arasında değişti. İki dönem zarar etti. Günlere eşit ağırlık verilince ortalama net +%0,11 ve haftaları birlikte örnekleyen düzeltilmiş alt sınır −%0,64 oldu. Bu nedenle P1 ve P2 ayrı kâğıt kayıtlarıdır. Veri yolu eksikse başarı yazılmaz. F’de üç eksik yol var. Arşivin kendisinden dışlanmış veriler bu yöntemle geri getirilemez.

## Günlük trend ile kısa vadeli beklenti

50 günlük ortalamanın üstüne yeni geçişleri ayrıca saydık. 87 BTC geçişinin 41’inde ve 78 ETH geçişinin 37’sinde ertesi gün kapanış fiyatı yükseldi. Bekleme süresi günlükte bir tam gün olduğundan gecikmeli net getiri sonraki 24 saati kapsıyor. İki koşul birden sırasıyla 15 ve 15 kez oluştu. Trend kuralı başarılı hareketleri birkaç günden uzun süre de izleyebilir. [Uzun vadeli karne](SONUC.md) ile bu soruyu ayrı tutuyoruz. BTC’de simülasyon ilk güne zaten başlamış bir trendle girdiği için 88 geçmiş işlem, fakat 87 yeni geçiş vardır.

## Bağımsız izleme

İleri karne saat başına tek gözlemle P1 ve P2’yi 72 saatlik deneylerden ayrı tutar. Mevcut botların canlı puanları, denetçiler, seçilen evren, ağ ve tarama gecikmesi geçmiş sınavla aynı olmayabilir. 90 tam gün ve 100 olgunlaşmış sonuç ilk inceleme için asgari örneklerdir. Bir kuralın AL etiketine geçmesi ayrıca yeni ön kayıt ve bağımsız sınav gerektirir. Otomatik terfi yok.

## Önceki ham kararların fiyat denetimi

İlk sistemin ham AL puanları farklı kural sürümlerini içerir. Paneldeki bu ek kontrol, saklanan son 30 gün içindeki tüm bu kayıtları kapsar. Tarama fiyatı ile 24 saat dolduğunda kapanmış olan son 15 dakikalık mum karşılaştırılır. Bu süre tam 24 saatten en fazla 15 dakika kısa olabilir. Burada bir saatlik ek giriş gecikmesi uygulanmaz. Karşılaştırma P1 ve P2 sonuçlarına, model eğitimine veya seçim ölçütlerine eklenmez.

Eski sonuçlarda fiyatın ölçüldüğü an bilinmiyorsa asıl değer korunup ayrı bir doğrulama saklanır. Hiç sonuç yoksa yalnız doğru kapanış bulununca karne tamamlanır. Her taramada en çok 20 geçmiş sorgusu yapılır. Geçerli fiyatı bulunamayanlar ve vadesi henüz gelmeyenler ayrıdır. Elde kalan fiyatlarla hesaplanan ortalama eksikler varken tüm kayıtları temsil etmez.

```sh
cd arastirma/radar
python dokum.py /arsiv/noktalar.json.xz /tmp/radar.npz
OPENBLAS_NUM_THREADS=1 python yon.py /tmp/radar.npz /arsiv/gunluk_uzun.json.xz yon.json
```
