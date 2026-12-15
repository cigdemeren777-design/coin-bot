# Araştırma: en kârlı ve sağlam yöntem hangisi? (Aralık 2026)

Bu sistem yalnızca izler ve bildirir: emir göndermez, borsa anahtarı kullanmaz. Aşağıdaki sonuçlar geçmiş veriyle
yapılan sınamalardır. Geçmiş sonuç geleceği garanti etmez.

## 13 Aralık 2026 · Kısa vadeli AL kararı

**Kısa vadeli AL kapalı.** [24 saatlik yön ve maliyet sınavında](arastirma/radar/YON_SONUC.md)
altı yöntemden hiçbiri tüm koşulları sağlamadı. Yüksek puanlı ve hacimli dönüşlü adaylar
ayrı kâğıt defterlerine kaydediliyor. Günlük BTC ve ETH trendi ayrı bir ölçüm. Eski bölümlerde
anlatılan sinyaller ve yüzdeler, o tarihteki deneyleri anlatıyor. Bugün alım önerisi vermiyorlar.

**Veri düzeltmesi.** İlk saatlik arşiv, paritenin gelecekte de 24 saat geçerli bir fiyatı
olmasını arıyordu. Özellikle işlemden kalkan coinlerin son saatleri kaybolabiliyordu. İkinci
sürümde tüm paritelere ortak bir takvim uygulanıyor. Karar biliniyor ama sonrası eksikse
`r` alanı `null` ve `etiket_eksik` sayısı artıyor. Bu satır eğitim için fiyat etiketi alamaz.
Sınavda yön isabetinin paydasında kalır. Ölçülebilen işlemlerin net ortalaması ve tüm
belirsiz işlemler tam kayıp varsayılırsa kalan net ortalama ayrı gösterilir. İlk veri
boşluğundan önce doğrulanmış hedef veya stop geçerlidir. Bir saatte ikisi de görülürse
stop, stopun altında açılırsa açılış fiyatı kullanılır. Kısmi zaman aralıkları
(yaklaşık 15 dakika, saatlik veriye dönülürse bir saate kadar) izlenemeyebilir.

Geriye dönük seçilen evrenin yanlılığı sürüyor. Döküm, o tarihte işlem gören her pariteyi
kapsamıyor. Geçmiş deneyler aynı veri dönemlerini kullandıkları için birbirlerinin bağımsız
doğrulaması olamaz. Araştırmadaki %0,15 yön başı maliyet ile eski simülatördeki %0,10 yön
başı komisyon farklıdır. İkisi de gerçek emir gerçekleştirme fiyatı değildir.

## Kısa sonuç

- **Canlıya alınan yöntem: trend portföyü.** Trend için ayrılan paranın yarısı BTC'ye, yarısı ETH'ye ayrılır. Her
  yarı, kendi coininin günlük kapanışı 50 günlük ortalamanın üstündeyse o coinde durur. Altındaysa dolarda (USDT)
  bekler.
- 2018-03 ile 2026-12 arasında, taraf başına %0,15 maliyetle sonuçlar şöyle:

  | | Yıllık getiri | En büyük düşüş | 1 gün geç işlemde |
  |---|---|---|---|
  | Trend portföyü | **%47,0** | −%56,5 | %44,0 |
  | Önceki strateji: yalnız BTC trendi | %42,7 | −%58,5 | %34,5 |
  | BTC al-tut | %17,4 | −%76,6 | – |
- **Fark küçük.** 1 gün geç işlemde, farklı ortalama uzunluklarının 8'inin 6'sında trend portföyü daha iyi. Ama 2
  yıllık kayan dilimlerin yarısında yalnız BTC daha iyiydi.
- Asıl kazanç iki yönde:
  - risk iki coine yayılıyor;
  - insanın geç uygulamasına (bildirim 03:00 TSİ'de geliyor) daha dayanıklı.
- **Saatlik botların AL sinyalleri hâlâ kârlı bir işlem kuralına dönmüyor.** Coin seçmede rastgeleden iyiler, ama
  komisyon ve düşen altcoin piyasası bu farkı yiyor.

## 1. Günlük stratejiler (uzun geçmiş, çok coin)

### Veri
- Binance'teki tüm USDT coinlerinin günlük mumları: 680 coin. Bunların 196'sı borsadan çıkarılmış (delist) coin;
  kaynakları Binance'in herkese açık arşivi.
- Dönem: 2017-08 ile 2026-12 arası.
- Toplayan: `gunluk_veri.py` (iş: `.github/workflows/arastirma-veri.yml`; çıktı `gunluk` dalında).
- Karar t gününün kapanışında verilir ve t → t+1 getirisine uygulanır, yani geleceği görmez.
- Pozisyonlar fiyatla kayar; her gün yeniden dengelenmez. Maliyet taraf başına %0,15 (komisyon + kayma).

### Ön kayıt (sonuçlara bakmadan önce sabitlendi)

**Tek varlık adayları.** BTC'de sınandı, diğer coinlerde doğrulandı:

| Kod | Kural |
|---|---|
| S0 (temel, önceki canlı kural) | kapanış > 50 günlük ortalama |
| S1 | ortalama topluluğu: 20 / 50 / 100 / 200 günlük ortalamaların üstünde olma oranı kadar pozisyon |
| S2 | momentum topluluğu: 20 / 40 / 80 / 160 günlük getirilerin artıda olma oranı kadar pozisyon |
| S3 | kırılım: önceki N günün en yükseğini aşınca gir, N/2 günün en düşüğünün altına inince çık. (N, N/2): (20, 10), (55, 20), (100, 50) |
| S4 | bantlı 50 günlük ortalama: %1, %2, %3 bant |
| S5 | ortalama kesişimi: 10/50, 20/100, 50/200 |

**Çok varlık adayları.** Evren o günkü hacme göre seçilir; geleceği görmez ve delist edilen coinleri de içerir:

| Kod | Kural |
|---|---|
| M1 | BTC + ETH, her biri kendi 50 günlük ortalamasına göre (yarı yarıya) |
| M2 | en hacimli 10 coin, her biri kendi 50 günlük ortalamasına göre |
| M3 | en hacimli 10 coin, S1 topluluk ağırlığıyla |
| M4 | göreli güç: en hacimli 20 coinden son L günde en çok yükselen K tanesi, haftalık; BTC trendde değilse nakit |
| M5 | BTC / ETH arasında ikili momentum |

**Karar kuralı.** Bir fikir temeli ancak beş şartın hepsini sağlarsa geçer:
1. tüm varyantları tüm dönemde temelden yüksek yıllık getiri verir;
2. her iki yarıda da temelden yüksek yıllık getiri verir;
3. en büyük düşüşü temelden en fazla 5 puan kötüdür;
4. 1 gün gecikmeyle de temelden iyidir;
5. tek varlık fikirlerinde, diğer coinlerin yarısından fazlasında Sharpe'ta temeli geçer.

### Sonuçlar (2018-03-05 → 2026-12-10)

| Strateji | Yıllık | En büyük düşüş | Sharpe | 1. yarı | 2. yarı | 1 gün geç |
|---|---|---|---|---|---|---|
| BTC al-tut | %17,4 | −%76,6 | 0,57 | %16,5 | %18,3 | %17,4 |
| **S0 temel (yalnız BTC trendi)** | %42,7 | −%58,5 | 1,06 | %54,0 | %32,3 | %34,5 |
| S1 topluluk | %33,8 | −%52,8 | 0,95 | %43,3 | %24,9 | %34,2 |
| S2 momentum | %35,4 | −%47,1 | 0,98 | %50,4 | %21,9 | %31,0 |
| S3 kırılım 55/20 | %29,5 | −%38,6 | 0,92 | %43,1 | %17,2 | %30,9 |
| S4 bant %1 | %41,0 | −%57,2 | 1,02 | %47,8 | %34,5 | %39,1 |
| S5 kesişim 10/50 | %32,6 | −%54,4 | 0,87 | %43,2 | %22,7 | %27,1 |
| **M1 BTC + ETH** | **%47,0** | **−%56,5** | **1,09** | **%60,8** | **%34,4** | **%44,0** |
| M2 en hacimli 10 coin | %21,1 | −%74,1 | 0,63 | %46,2 | %0,2 | %24,6 |
| M4 göreli güç (en çok yükselen) | −%16 … −%41 | −%94 … −%99,6 | | | | |
| M5 ikili momentum | %31 … %37 | −%67 … −%69 | | | | |

Tüm çıktı `arastirma/sonuc_aralik2026.txt` dosyasında.

**Karar:** önceden yazılmış şartların hepsini yalnızca M1 geçti. Bu yüzden canlıya alındı.

### Sağlamlık (karardan sonra; kararı değiştirmez, dürüstlük için)

- **Farklı ortalama uzunlukları** (30 … 200 gün):
  - gecikmesiz işlemde M1, 8 uzunluğun 4'ünde daha iyi;
  - 1 gün geç işlemde 8'in 6'sında daha iyi;
  - ortalama yıllık getiri: gecikmesiz %39,5'e karşı %37,7; geç işlemde %39,0'a karşı %35,1.
- **Maliyet ve gecikme:** %0,10 – %0,40 maliyet ve 0 – 2 gün gecikmenin her birleşiminde M1 önde (+4 … +9,6 puan).
- **Üçte birler:** 1. ve 3. dönemde M1 önde, 2. dönemde (2021 – 2024) yalnız BTC önde.
- **2 yıllık kayan dilimler:** 28 dilimin 14'ünde M1 önde. Bu sonuç yazı-tura gibi.
- **Yorum:**
  - Trend takibi kesin olarak işe yarıyor: her varyant al-tutu, çok daha küçük düşüşlerle geçti.
  - Varyantlar arasındaki farklar ise büyük ölçüde şans.
  - M1'in avantajı küçük ama iki varlığa yayılması ve gecikmeye dayanıklılığı mantıklı.
- **Önemli uyarı:** en çok yükselen altcoinleri kovalamak (M4) her varyantta parayı neredeyse sıfırladı.

### Diğer coinler ve uydu listesi (karardan sonra, kullanıcı isteği üzerine)

- **Tek tek coinlerde 50 günlük trend** (en az 2 yıl verisi olan 397 coin): trend, coinlerin %93'ünde al-tutu geçiyor
  ama yalnız %37'si kârlı. Ortanca yıllık getiri trendle −%12,5, al-tutla −%44,5. Yani trend kaybı küçültüyor,
  küçük coinleri kârlı yapmıyor.
- **BTC + ETH'ye büyük coin eklemek** (o günkü en hacimli coinler, en az 365 günlük, 30 günde bir yeniden seçim;
  G3 – G6, önceden kayıtlı): hepsi elendi, son yarıda yıllık %11 – 19 (BTC + ETH: %34,4). BNB'yi elle eklemek
  (%61,1) geçmişe bakılarak seçildiği ve yarılar şartını geçemediği için geçersiz.
- **Uydu (BTC/ETH hariç en büyük 6, her biri kendi trendiyle):** yıllık %45,3, en büyük düşüş −%59,9, ama ilk yarı
  %82,4, son yarı yalnız %15,7; 1 gün geç işlemde %42,9. 4'lü %42,8, 8'li %39,8; aynı 6'yı al-tut %27,4 (−%78,4).
- **%80 BTC + ETH + %20 uydu:** yıllık %48,0, düşüş −%56,1, yarılar %68,0 / %30,4, geç işlemde %44,5. Yalnız
  BTC + ETH'den (%47,0) farkı gürültü düzeyinde; bu yüzden uydu ana karar değil, küçük paylı ayrı bir liste olarak
  canlıya alındı (`strateji.uydu_sec`, `strateji.sepet_karne`).

## 2. Saatlik botlar ve işlem kuralları (geri test dökümü, 119 coin, 2024 – 2026)

Bu bölümde geri testin araştırma dökümü (`arastirma` dalı) kullanıldı. Dökümden geri testin ileri doğrulaması yerelde
birebir yeniden üretildi; `ust10_72` için GitHub'daki testle aynı sonuç çıktı (3414 işlem).

- **Kâr hedefli satış:** hedef düştükçe kazanan oranı artıyor ama ortalama kâr düşüyor.

  | Satış | İşlem başı net |
  |---|---|
  | hedefsiz | −0,14 |
  | +%15 hedef | −0,06 |
  | +%12 hedef | −0,10 |
  | +%10 hedef | −0,14 |

  11 Aralık'taki taze veriyle GitHub testinde rakamlar biraz farklı ama sıralama aynı. Hiçbiri seçim şartını geçmedi.
- **En güçlü %10 sinyal, 72 saat tut (`ust10_72`):**
  - işlem başı net +0,42, ama yalnızca 6 dönemin 3'ünde kârlı;
  - kârın çoğu, coinin 24 saatte %10'dan fazla düştüğü ve BTC'nin de düştüğü "çöküş sonrası" anlardan geliyor;
  - bu fikir modelsiz, basit kurallar olarak denendi; görülmemiş 2024 verisinde tutarlı çıkmadı.
- **Rastgele alım kıyası:** sinyale bakmadan her coinde her an alıp 72 saat tutmak işlem başına −%0,46 kaybettirdi.
  - Botların seçtikleri 6 dönemin 5'inde bundan iyi; yani coin seçmede gerçek bir bilgi var.
  - Ama düşen altcoin piyasasında bu, kâra dönmeye yetmiyor.
  - Bu kıyas artık her geri testte raporlanıyor (`rastgele72`) ve panelde gösteriliyor.

## 3. Kısa vadeli AL sinyalleri daha güvenilir yapılabilir mi? (11 Aralık 2026)

Ön kayıt: [arastirma/sinyal_onkayit.md](arastirma/sinyal_onkayit.md) (sonuçlardan önce yazıldı). Aynı 6 sınama dönemi,
72 saat tutma, zarar-durdur en fazla %10, maliyet %0,2. Soru: sinyal sonrası 72 saatte stoptan önce +%10 görülür mü?

| Aday | İşlem | Net / işlem | +%10 (stoptan önce) | Gün ort. | Dönemler | Sonuç |
|---|---|---|---|---|---|---|
| Rastgele giriş | 6590 | −0,55 | %20,5 | −0,55 | – | taban |
| C1 bugünkü güçlü AL (en üst %10) | 3564 | +0,52 | %30,4 | +1,08 | 4/6 kârlı | elendi |
| C2 24 saatte ≤ −%10 | 3583 | +0,59 | %35,5 | +0,08 | 4/6 | elendi |
| C3 C2 + BTC düşüşte | 3354 | +0,65 | %35,4 | −0,09 | 4/6 | elendi |
| C4 72 saatte ≤ −%20 | 1112 | +2,81 | %45,1 | +1,50 | 5/6 | şartları geçti, sonra düştü (aşağıda) |
| C5 güçlü AL + 24 saatte ≤ −%5 | 2813 | +1,08 | %32,4 | +0,65 | 4/6 | elendi |
| C6 öğrenen model, üst %2 | 1048 | −0,12 | %43,5 | −1,42 | 3/6 | elendi |
| C7 öğrenen model, üst %5 | 2021 | +0,40 | %43,3 | −0,88 | 4/6 | elendi |

- **C4 neden kabul edilmedi:** test, delist olan coinlerde sinyalden sonraki verisi eksik noktaları saymıyordu
  (hayatta kalan yanlılığı). Bu işlemler son fiyattan satılmış sayılınca kârlı dönem 6'da 4'e iniyor (son üç
  dönem −0,5 / −0,1 / +0,7); 5. şart geçilmiyor. Ayrıca kârın tamamı birkaç piyasa çöküşü gününden geliyor: 291
  günün en iyi 10'u çıkarılınca toplam zarara dönüyor, ortanca işlem −%0,8 / −%1,5. Eşik −%15 / −%25 / −%30
  yapılınca sonuç çok değişiyor.
- **Öğrenen model** +%10'a ulaşma oranını iki katına çıkarıyor (%43), ama stopa takılma da artıyor: seçtiği
  coinler sadece daha oynak. Net getiri rastgeleden iyi değil.
- **Sonuç:** kısa vadeli sinyalleri güvenilir biçimde iyileştiren bir kural bulunamadı; canlı sinyaller
  değiştirilmedi. En güçlü sinyaller rastgeleden biraz iyi (+%10'a ulaşma %30'a karşı %20) ama tutarlı değil.

### Telegram güçlü AL bildirimi (11 Aralık 2026, kullanıcı isteği)

- Telegram'a artık AL skorlarının en güçlü %10'u gider (önceki eşik "%30" idi, ama aynı skoru alan çok sinyal
  olduğu için pratikte AL'ların yaklaşık %60'ını geçiriyordu). Her mesaja geri testin hiç görmediği dönemlerde
  ölçülen gerçekçi beklenti satırı eklenir (`geritest.hedef_olasiligi`, her geri testte yeniden ölçülür).
- Canlı skorla (rejimli) ilk ölçüm, 6 dönem, 72 saat, zarar-durdur en fazla %10:

  | | Önce +%10 | Önce zarar-durdur | Hiçbiri |
  |---|---|---|---|
  | En güçlü %10 (1276 sinyal) | %27,0 | %25,2 | %48 |
  | Eski eşik (2865 sinyal) | %26,5 | %25,4 | %48 |
  | Rastgele coin, rastgele saat | %19,9 | %20,4 | %60 |

- Yorum: sinyaller hem yükselme hem düşme olasılığını artırıyor; yani daha çok hareket edecek coini buluyor, yönü
  değil. Dönemlere göre de tutarsız (en güçlü %10'un +%10 oranı dönemlerde %12,5 ile %40,7 arası). Eşiği
  yükseltmek bildirim sayısını azaltır ama kaliteyi pek değiştirmez. (Bölüm 3'teki %30 / %20 karşılaştırması
  başka skorla ve seyrek rastgele örneklemle yapılmıştı; burada aynı yöntemle ölçüldü.)

### Kuralı değiştirmeden getiri: nakde faiz ve komisyon (12 Aralık 2026)

`arastirma/nakit_maliyet.py` (M1, 2018-03 → 2026-12). Trend parası zamanın %48,9'unda nakitte kaldı (2018 %79, 2022
%75, 2020 %28); yılda ~38 alım / satım.

| | Yıllık getiri | En büyük düşüş | Son 4 yıl |
|---|---|---|---|
| Varsayım (%0,15 maliyet, nakit faizsiz) | %47,0 | −%56,5 | %34,4 |
| Nakde yıllık %4 faiz | %49,9 | −%55,1 | %37,0 |
| Maliyet %0,075 (komisyon BNB ile) | %49,1 | −%55,7 | – |
| İkisi birlikte | %52,0 | −%54,3 | – |

Nakit faizi basit varsayımdır (nakitteki pay günlük bileşik faiz kazanır); esnek ürün ve borsa riski kullanıcıya aittir.

## 4. Büyük yükseliş + hacim patlaması önceden bilinebilir mi? (12 Aralık 2026)

Ön kayıt: [arastirma/patlama_onkayit.md](arastirma/patlama_onkayit.md). 680 coin (196 delist), günlük, test yılları
2019 – 2026 (her yıl yalnız öncesiyle). Olay: sonraki 3 günde +%20 ve hacim ≥ 5 × 30 gün ortancası (taban %5,3).
Sonuç: [arastirma/patlama_sonuc.txt](arastirma/patlama_sonuc.txt).

| Aday | Olay oranı | Kat (lift) | Net / işlem | Sonuç |
|---|---|---|---|---|
| A1 sessiz birikim | %10,2 | 1,9 | +%0,20 | elendi |
| A2 sıkışma | %3,6 | 0,6 | +%0,04 | elendi |
| A3 kırılım öncesi | %14,4 | 2,6 | +%0,42 | elendi |
| A4 yankı | %9,3 | 1,6 | −%0,13 | elendi |
| A5 küçük coin + artan hacim | %11,9 | 2,1 | +%0,32 | elendi |
| A6 öğrenen model, üst %1 | %32,9 | 5,8 | −%2,16 | elendi |
| A7 öğrenen model, üst %5 | %22,1 | 4,1 | −%0,70 | elendi |

- Model patlamaları 5,8 kat daha sık bilir, ama sinyallerin %95'i patlamanın başladığı gün (hacim zaten ≥ 3 ×,
  günün ortanca getirisi +%11). Sonraki 3 günde %62'si önce −%10'a, %22'si önce +%20'ye ulaştı; ortanca −%6.
  Hiçbir stop / hedef bileşimi kâr etmedi (tanı: [arastirma/patlama_tani_sonuc.txt](arastirma/patlama_tani_sonuc.txt)).
- Coin henüz sakinken verilen sinyal 8 yılda yalnız 370 (olay oranı %11,6, taban %4).
- Sonuç: fiyat ve hacim geçmişinden patlamayı başlamadan önce kârlı biçimde bilmek mümkün olmadı. Pompa radarı
  mesajına bu sonuç eklendi. Sıradaki: herkese açık katalizörler (Binance listeleme duyuruları, ön kayıt B).

### İkinci dalga: patlamadan sonra kazancını koruyan coinler (ön kayıt Ek C)

[arastirma/ikinci_dalga_sonuc.txt](arastirma/ikinci_dalga_sonuc.txt): 7 gün sonra hâlâ +%15 üstünde olan coinleri
al, −%20 stop, 30 gün. C3 (coin ve BTC trendde) işlem başına +%6,4, ama 8 yılın yalnız 4'ünde kârlı (2021 +%30,
2025 −%5, 2026 −%4), ortanca işlem −%20. Şart (6/8 yıl) sağlanmadı; canlıya alınmadı.

### Listeleme duyuruları (ön kayıt B ve D)

2318 "yeni listeleme" duyurusu (2017 – 2026, `arastirma/katalizor.py`, GitHub Actions'ta); duyuru anında spotta
işlem gören 96 coin-olayı ölçüldü ([arastirma/katalizor_sonuc1.txt](arastirma/katalizor_sonuc1.txt)).
- Duyurudan 1 / 5 / 15 / 60 dk sonra almak her türde zarar ettirdi (15 dk, 24 saat, BTC'ye göre, maliyet sonrası:
  vadeli listeleme −%6,5, marjin / Earn ekleme −%3,6, yeni coin −%8,6). İlk 5 dakikadaki sıçrama ortalama +%1.
  B geçmedi.
- Vadeli kontrat duyurusundan sonra spot coin 38 olayın %84'ünde düştü (24 saatte ort. −%6,5, 72 saatte −%9). Bu
  sonradan bulunduğu için yeni örnekle doğrulanacaktı (D); diğer kataloglarda ilk örnek dışında yalnız 21 vadeli
  duyuru ve bunlardan 1 ölçülebilir olay çıktı ([sonuç](arastirma/katalizor_dogrulama_sonuc.txt)). 40 olay şartı
  sağlanamadı: uyarı canlıya alınmadı. İleride yeni duyurular birikirse yeniden sınanabilir.

### Trend portföyü iyileştirmesi (ön kayıt: arastirma/portfoy2_onkayit.md)

[arastirma/portfoy2_sonuc.txt](arastirma/portfoy2_sonuc.txt): 30/50/100 ortalama birleşimi (yıllık %42,2), oynaklığa
göre küçültme (%44,5, Sharpe 1,21 ama 1 gün geç işlemde avantaj kayboluyor), oynaklığa göre paylaştırma (%43,8);
M1 (%47,0, Sharpe 1,09) değişmedi.

Vadeli kontrat duyurusu bilgi notu (kullanıcı isteği, 12 Aralık 2026): doğrulanmamış bulgu olarak etiketli; izlenen
coinlerden biri için duyuru çıkınca Telegram'a (kategori `vadeli`) ve panele not düşer. Alım / satım sinyali değildir.

## 5. Google TimesFM (hazır zaman serisi tahmin modeli) işe yarar mı? (12 Aralık 2026)

Model: TimesFM 2.5 (200M, Apache-2.0), ayarsız; her tahmin yalnızca o ana kadarki veriyi görür. 3.0'ın ağırlıkları
ticari olmayan lisanslı olduğundan kullanılmadı. Ön kayıtlar: `arastirma/timesfm_onkayit.md`,
`arastirma/timesfm/onkayit2.md`. Tahminler GitHub Actions'ta üretildi (`timesfm.yml`, `timesfm2.yml`; dallar
`timesfm`, `timesfm2`). **Dört kullanımın hiçbiri geçmedi; canlıya bir şey alınmadı.**

- **Yön tahmini** ([sonuç](arastirma/timesfm_sonuc.txt)): 7 günlük yön isabeti BTC %50,3 / ETH %50,9 ("hep
  yükselir" %52,0 / %50,6). Tahmine göre tut / nakit: 7 gün %8,9, 1 gün −%8,4, M1 + süzgeç %18,7 yıllık; M1 %47,0.
  Çok işlem (1.100–1.600) maliyeti büyütüyor.
- **Oynaklık tahminiyle pay ayarlama** ([sonuç](arastirma/timesfm/sonuc2.txt)): model aralığı gerçekleşen hareketi
  son 30 günün oynaklığından biraz daha iyi sıralıyor (Spearman 0,18 / 0,15 BTC'de), ama portföyde fark yok:
  %44,9 (Sharpe 1,11) vs M1 %47,0 (1,09); 1 gün geç işlemde geride.
- **Hacim anormalliği uyarısı:** TimesFM'in olağan dışı hacim işaretinden sonra 3 günde önce −%10 oranı tabanın
  1,28 / 1,31 katı; basit "hacim ≥ 3 × son 30 gün ortancası" kuralı 1,37 / 1,42 kat. Model basit kuraldan kötü.
  (Hacim patlaması sonrası düşüş riski zaten pompa uyarısında yazıyor.)
- **AL bildirimlerine süzgeç** (1.218 Güçlü AL sinyali): modelin "düşer" dediklerini elemek 1. yarıda +1,4 puan
  iyileştirdi, 2. yarıda 4 puan kötüleştirdi (elenenler daha iyiydi). Bilgi: dar aralıklı (sakin) sinyallerde önce
  hedef %17,7 / önce stop %23,4; geniş aralıklılarda %41,6 / %32,3. Ön kayıtlı bir şart değil, ileride ayrıca
  sınanabilir.

Sakin coin süzgeci (ön kayıt `arastirma/timesfm/onkayit3.md`, [sonuç](arastirma/timesfm/sakin_sonuc.txt)): son 30 günün
oynaklığı önceki sinyallerin alt üçte birindeyse bildirim gönderme. Hiç bakılmamış doğrulama grubunda (skoru ilk %10
ile %30 arası, 1.752 sinyal) işe yaradı (+2,7 → +6,5 puan), Güçlü AL'ın 2. yarısında da (+5,6 → +10,9); ama Güçlü
AL'ın 1. yarısında hiç fark yok (+5,4 → +5,3). Şart 1 sağlanmadığı için **geçmedi**; bildirim engellenmiyor. Umut verici
olduğu için (kullanıcı onayıyla) canlıda yalnızca izleniyor: Güçlü AL mesajında “💤 sakin coin” etiketi, panelde
“Sakin coin izlemesi” kartı (sakin ve diğer sinyallerin önce +%10 / önce −%10 karnesi).

Özet: model düzenli seriler (satış, enerji) için tasarlanmış; coin fiyatında yön de, kullanılabilir bir ek bilgi
de çıkmadı.

## 6. N2: N1'i her ay yeniden eğitmek işe yarar mı? (15 Aralık 2026, gölgede)

N1 geçmiş sınavını geçemedi ve 90 günlük ileri test için donduruldu; yeniden eğitilirse bu sayaç sıfırlanırdı.
Onun yerine yanında **N2** kuruldu: N1 ile birebir aynı girdi, hedef, ayar ve eşikler; tek fark her ayın 1'inde
o güne kadarki olgun veriyle yeniden eğitilmesi. Canlıda yalnızca ayrı bir kâğıt defterine kaydedilir; kararı,
Telegram'ı ve N1 onayını etkilemez. İlk model 15 Aralık'ta eğitildi (113 parite, 185.330 örnek, son eğitim saati
10 Aralık 18:00 UTC). Değerlendirme en erken 15 Mart 2027'de, ikisinde de en az 100 biten işlem olunca;
kabul şartları önceden yazıldı: [arastirma/radar/N2_ONKAYIT.md](arastirma/radar/N2_ONKAYIT.md).
Ara sonuçlar panelde radar şeridinde ve `ozet.json` → `radar.deney.yon24.N2` içinde.

## Yeniden üretmek

Gereken: numpy. Yalnızca araştırma için; canlı sistem numpy kullanmaz.

```
git fetch origin gunluk && git show origin/gunluk:gunluk_uzun.json.xz > /tmp/g.json.xz
cd arastirma
python3 degerlendir.py /tmp/g.json.xz     # ön kayıtlı değerlendirme ve karar
python3 saglam.py /tmp/g.json.xz          # ortalama uzunluğu, maliyet, gecikme, dönem, ağırlık
python3 saglam2.py /tmp/g.json.xz         # gecikmeli sağlamlık ve 2 yıllık kayan dilimler
```

## Sırada

- Canlı karne trend portföyünü ilk günden itibaren kağıt üstünde izliyor. Geri testle sapma olursa erken görülecek.
- Araştırma verisi her pazar yenileniyor. Yeni fikirler aynı ön kayıt yöntemiyle, önce bu veride sınanacak.
