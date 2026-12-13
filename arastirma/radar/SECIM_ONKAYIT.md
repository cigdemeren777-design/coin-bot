# Coin seçimi ve ikinci kapanış · 13 Aralık 2026

## Soru ve sınır

Yüksek puanlı bir coin, aynı anda seçilebilen diğer coinlerden sonra daha sık yükseliyor ve daha çok net kazandırıyor mu? Tek bir coin seçmek isteyen kişiye, güçlü puandan sonra bir saatlik göreli toparlanma beklemek yardımcı olur mu? Piyasanın birlikte toparlanması, sıradan bir seçimi iyi gösterebilir. Önceki P2 sonuçları biliniyor. Bu çalışmada onları yeniden eniyilemeyeceğiz.

Bu belgeyi sonuçları görmeden yayımlıyoruz. İlk kez eksik 24 saatlik gelecekleri koruyan `surum=2` biçimindeki ilk başarılı olağan saatlik geçmiş dökümünü kullanacağız. Kaynak bu kayıttan sonra başlamış planlı `geritest.yml` çalışması ve onun `arastirma` dalındaki çıktısı. Çalışma numarası, sürüm, dosya özeti ve veri kapsamı raporda olacak. Geçmiş büyük ölçüde önceki çalışmalarla örtüşür. Bu nedenle yeni bir bağımsız doğrulama veya gerçek gelecek örneği değildir. Önceki dosyanın sonuçlarını değiştirmeyeceğiz.

## Karar anları

1. [24 saatlik sınavın](YON_ONKAYIT.md) eğitim yöntemini, ilk %40 eğitimi, altı ardışık dönemini, 74 saatten uzun eğitim aralığını, 169 ardışık ölçüm ve likidite koşullarını sabit tut. F ve P0–P5'i yeniden ölç. Eksik fiyat etiketlerini otomatik kazanç sayma. Her coin için çakışma yasağı devam eder. Sıfır, bir ve iki saat gecikme ile her yönde %0,10, %0,15, %0,25 gideri dene.
2. Yeni tek aday **T1**. Bir önceki tam saat kapanışında P1 eşiğini geçen her uygun coini izle. Bir sonraki saat kapanışında kendisi yine uygun olmalı. Kapanış fiyatı hem artmış hem de son bir saatlik yüzdesel değişimi aynı iki saatte uygun diğer coinlerin ortanca değişiminden büyük olmalı. Kendisini kıyastan çıkar, en az beş diğer coin iste. Sinyal henüz verilmediğinden önceki P1 uyarılarını pozisyon sayma. Bu ardışık iki saat kullanımı, daha önceki dört saatlik BTC filtresinden farklıdır. İlk yükselişin devam edip etmediği ölçülür.
3. O saatte birden fazla aday varsa diğerlerinin ortancasına göre farkı, bir önceki saatten bilinen günlük ATR/fiyat oranına böl. Bu ölçü en büyük olan tek coini seç, eşitlikte alfabetik ilk. En erken uygun saatte seç. Bütün coinlerde aynı anda en çok bir kâğıt pozisyon, UTC karar gününde en çok bir seçim. Pozisyonun bitiş saati dahil ikinci seçim yok. Çakışmaları bütün dönem boyunca, sonuca bakmadan, her gecikmede yeniden uygula. Dönem değişiminde kuyruğu boşaltma.
4. T1 kararı ikinci kapanış anında verilir. Önceki bir saatin artışını kazanca katma. Karardan 24 saat sonra fiyat artışı ve karardan bir saat sonra alıp 24 saat tutunca gider sonrası kâr birlikte ana başarı ölçüsüdür. Önceki P1 sinyal anında almış gibi davranma. Stop, hedef veya en iyi saat arama. Son 26 saatte yeni seçim yok.

## Aynı anda alınabilen diğer coinler

P1, P2 ve T1 için her kararın kendi saatindeki F evreninden o coini çıkar. Geriye kalanların her birini aynı gecikme, vade ve masrafla hesapla. Eşit ağırlıklı karşılaştırma, o anda rastgele tek coin seçmenin ortalama sonucudur. Kıyası ayrı zamanlardaki F işlem ortalamasıyla değiştirme. Her karşılaştırmada fiyat yönü, gider sonrası kâr, ortak başarı ve net getiri farklarını ver. Önce giriş gününe göre ortalamayı al, sonra günlere eşit ağırlık ver. Her kararda en az beş farklı karşılaştırma coini olmalı. Daha az varsa eşleştirilemeyen sayısını belirt, kuralı kabul etme.

Kayıp yol paydada kalır. Eksik sonuç ortak başarı sayılmaz. Ana getiri için önceki kayıtla aynı son geçerli fiyat varsayımı ve ayrıca yatırılan miktarın tümünün kaybedildiği stres. Eksik girişte ana varsayım sıfır getiri. Kıyaslanandan daha sık eksik veren evrende sahte üstünlük yaratmamak için karşılaştırmadaki kayıpları ayrıca say. Tam kayıp stresinde hem seçimi hem kıyası ayrı raporla. Ara fiyat yolu grafiklerinde yalnız o saate kadar tamamlanmış kayıtları, örnek sayılarıyla ver. Tüm sonuçlar USDT.

## Önceden belirlenen karar

P0–P5 önceki şartlarla raporlanır. T1 için de [aynı sayısal eşikler](YON_ONKAYIT.md) gerekir. Model kullanılmadığından T1'de Brier koşulu yok. P1, P2 ve T1 için ayrıca aynı zamandaki diğer coinlere göre ortak başarı ve net getiri farkının alt sınırının sıfırın üstünde olmasını iste. Bu üç yöntemin eşit gün ağırlıklı ortak başarı, net, ortak başarı farkı ve net farkı için UTC pazartesi haftalarını bütün olarak 10.000 kez örnekle. Tohum 20261213. Bu dört ölçünün tek yönlü %5 / 12 alt sınırlarını kullan. En az 100 işlem, 60 giriş günü, %60 ortak başarı, altı dönemin beşinde 10 veya daha fazla seçim ve hem %55 başarı hem pozitif net, en iyi beş gün olmadan ve dokuz maliyet/gecikme koşulunda pozitif net şartları sürer. Bir yöntem, atılan işlemlerin veya günlerin sayısı sayesinde başarılı ilan edilemez.

**Otomatik terfi yok.** Hiçbiri uygun çıkmayabilir. Sonuçları gördükten sonra T1 eşiği ve vadesi değiştirilmeyecek. Döneme özel bir sonuçla panelden AL açılmaz. Önce geçmiş koşulları, ardından en az 90 tam gün ve 100 vadesi tamamlanan örneğin olduğu ayrı ileri doğrulama gerekir. Farklı adayları aynı coinde farklı saatlerde ölçmek bağımsız kanıt sayılmaz.
