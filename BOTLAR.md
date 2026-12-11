# Coin İzleme Botları (81 bot)

Her bot **tek bir görev** yapar: piyasayı izler, koşulu oluşursa uyarı verir. Botlar aralarında sohbet eder ve bir **denetçi** hepsini kontrol eder.
**Gerçek alım-satım yok, API anahtarı yok, yapay zekâ kullanılmaz** (çalışırken token harcamaz).

## Nasıl çalışır

- GitHub Actions her saat (xx:07) `calistir.py` dosyasını çalıştırır (`.github/workflows/coin-botlari.yml`).
- **Zamanlayıcı** (`.github/workflows/zamanlayici.yml`): GitHub zamanlanmış çalışmaları yoğunlukta saatlerce atlayabiliyor (saatlik bot bazen 12 saatte bir çalıştı). Zamanlayıcı ~5,7 saat açık kalır, 5 dakikada bir son çalışmalara bakar; saatlik izleme 55 dakikadır, geri test ~6 saattir, strateji testi ~1 gündür çalışmadıysa onu elle başlatır. Bitince kendini yeniden başlatır; zincir koparsa 3 saatte bir cron yedeği tekrar başlatır. Repo herkese açık olduğu için GitHub dakikası ücretsizdir. Saatlik izleme 2 saatten uzun süredir başarıyla çalışmadıysa zamanlayıcı Telegram'a bir kez **"⚠️ BOTLAR DURDU"**
uyarısı gönderir, düzelince de "✅ yeniden çalışıyor" mesajı atar. Panel de son analiz 2 saatten eskiyse en üstte
kırmızı bir uyarı gösterir. Durdurmak için: Actions → Zamanlayıcı → ⋯ → Disable workflow.
- **Coin kapsamı:** Binance'teki USDT coinleri taranır. 24 saatlik hacmi 5 milyon $'ın altındaki coinler, stabil coinler ve kaldıraçlı tokenlar elenir. Son 24 saatte fiyat aralığı fiyatın %25'inden büyük olan aşırı oynak coinler de taranmaz. **Hisse, borsa fonu ve altın tokenları** (ör. NVDAB, SOXLB, MSTRB, QQQB, XAUT) da taranmaz: fiyatları borsa saatlerine bağlı, botların kriptodan öğrendiği davranış onlara uymaz. Bilinenler listeyle, listede olmayan yenileri hafta sonu davranışıyla elenir (borsa kapalıyken saatlik hareket hafta içinin yarısından azsa). En hacimli 100 coin 81 botla analiz edilir (geri test: en hacimli 150 coin, 2 yıllık geçmişi olanlar).
- Sonuçlar repodaki **`veri` dalına** yazılır (`ozet.json`, `coin/<SEMBOL>.json`, `hafiza.json`, `geritest.json`). Bu dal her saat geçmişsiz olarak üzerine yazılır, böylece repo şişmez. `panel/botlar.html` veriyi bu daldan okur.
- Bir uyarı **ilk oluştuğunda** "yeni uyarı" sayılır; aynı uyarı devam ettikçe tekrar bildirilmez.
- Veri kaynakları: Binance herkese açık piyasa verisi (`data-api.binance.vision`), alternative.me, CoinGecko.

## Ayarlar (GitHub → Settings → Secrets and variables → Actions)

| Ad | Tür | Ne işe yarar |
|---|---|---|
| `COIN_SEMBOLLER` | Variable | Bot bazında tek tek uyarıları Telegram'a gelen coinler (varsayılan `BTCUSDT,ETHUSDT`). Tüm coinler her durumda analiz edilir. |
| `COIN_MIN_HACIM` | Variable | Analize girmek için gereken en az 24 saatlik hacim, $ (varsayılan `5000000`, geri testle aynı) |
| `COIN_EN_FAZLA` | Variable | En fazla kaç coin analiz edilir (varsayılan `60`: geri testte sınanan en hacimli coinlerle aynı kapsam; botların ağırlıkları ve Kesin AL kuralı bu coinlerde ölçüldüğü için sınanmamış küçük ve aşırı oynak coinlere karar verilmez) |
| `TELEGRAM_TOKEN` | Secret | (İsteğe bağlı) Yeni uyarıları Telegram'a göndermek için bot anahtarı |
| `TELEGRAM_CHAT_ID` | Secret | (İsteğe bağlı) Mesajların gideceği sohbet numarası |
| `GERITEST_COIN` | Variable | Geri testte kullanılan coin sayısı (varsayılan `150`, en hacimliler) |
| `GERITEST_SAAT` | Variable | Geri testte coin başına saatlik mum sayısı (varsayılan `26280` ≈ 3 yıl) |
| `GERITEST_HACIM` | Variable | Geri teste girmek için en az günlük hacim, $ (varsayılan `2000000`) |
| `GERITEST_DELIST` | Variable | Geri teste arşivden eklenen en fazla delist edilmiş coin (varsayılan `50`; `0` kapatır) |
| `GERITEST_KAT` | Variable | Hiç görülmemiş sınama dönemi sayısı (varsayılan `6`) |
| `STRATEJI_DELIST` | Variable | Strateji testine arşivden eklenen en fazla delist edilmiş coin (varsayılan `80`) |
| `TELEGRAM_SEVIYE` | Variable | `az`: yalnızca BTC trend, işlemler, delist ve haftalık özet; `hepsi` (varsayılan): tüm mesajlar |

## Elle çalıştırma ve test

```bash
python calistir.py                    # gerçek veriyle çalıştır
python geritest.py                    # botları geçmiş veriyle sına (veri/geritest.json)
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
4. **Özet:** #70 Konsensüs botu tartışmayı puanlar ve sonucu söyler (ağırlıklı kural seçildiyse skoru da söyler).

Sohbet yapay zekâ kullanmaz, kurallara göre üretilir. Bu yüzden ücretsizdir ve token harcamaz.

## 🛡️ Denetçi

`botlar/denetci.py` her çalışmada diğer botları denetler. Panelde **🛡️ Denetim** sekmesinde görünür.

| Kontrol | Ne yapar |
|---|---|
| Sınav | 41 bota cevabı bilinen yapay piyasa senaryoları çözdürür. Bot doğru uyarıyı vermeli, sakin piyasada ise boşuna uyarmamalı. |
| Sağlık | Çöken veya sürekli veri alamayan botları işaretler. |
| Bağımsız doğrulama | #1, #2, #3, #4, #9, #41'in sonucunu ayrı kodla yeniden hesaplar ve karşılaştırır. |
| Mantık | Birbirini dışlayan uyarıları yakalar (ör. hem aşırı alım hem aşırı satım) ve "A varsa B de olmalı" kurallarını kontrol eder. |
| Gürültü | Çalışmaların %70'inden fazlasında uyarı veren botu "çok gürültülü" sayar. |
| İsabet | Kararların ve Kesin AL sinyallerinin gerçek sonuçları tesadüften anlamlı şekilde kötüyse uyarır. |
| Geri test | Botun sinyalleri geçmişte işe yaramış mı? Söylediğinin tersi olmuşsa (ör. "düşüş" dediğinde fiyat çoğunlukla yükselmişse) **ŞÜPHELİ** işaretler. İşe yarıyor görünse de dönemlerin yarısında ters çalıştıysa "tutarsız" notu düşer. |
| Canlı karne | Botun görüşleri canlı piyasada 24 saat sonra fiyatla karşılaştırılır. En az 14 gün ve 200 ölçümden sonra söylediğinin tersi oluyorsa **ŞÜPHELİ** işaretler (geri testi olmayan emir defteri botları dahil). |

Sonuç her bot için **SAĞLAM / ŞÜPHELİ / ARIZALI** olarak verilir. **ARIZALI** botlar o çalışmada sohbetten, konsensüsten ve Telegram bildirimlerinden çıkarılır. Bir bot arızalı duruma düştüğünde Telegram'a ayrıca haber gider.

## 🧪 Geri test: botlar gerçekten işe yarıyor mu?

`geritest.py` 6 saatte bir (`.github/workflows/geritest.yml`) ve istendiğinde elle çalışır; her çalışma en yeni veriyle
yeniden öğrenir ve canlı kuralı günceller:

1. Günlük hacmi en az 2 milyon $ olan en hacimli 150 coinin son **3 yıllık** saatlik mumları çekilir (`GERITEST_SAAT`,
   `GERITEST_HACIM`). **Hayatta kalma yanlılığı düzeltmesi:** dönem içinde yeterli hacimle işlem görmüş ama bugün
   Binance'te olmayan (batan / delist edilen) en fazla 50 coin, Binance'in herkese açık arşivinden (data.binance.vision)
   eklenir (`GERITEST_DELIST`); bir coin işlemden kalktıktan sonra eski verisi hiçbir bota gösterilmez. Sınama
   **6 ayrı dönemde** yapılır (`GERITEST_KAT`).
2. Geçmişte **her saat**, **o an şimdiymiş gibi** tüm botlar çalıştırılır. Botlar yalnızca o ana kadar kapanmış mumları görür, geleceği göremez (testlerde ayrıca doğrulanır). Eskiden ölçüm 4 saatte bir yapılıyordu; ölçüm saatleri 1 saat kayınca seçilen kural tersine dönebildiği için artık her saat ölçülür (`GERITEST_ADIM`).
3. Her bot görüşünden sonra fiyatın **24 saatte** yükselip yükselmediği ölçülür. Botun isabeti genel yükselme oranından **anlamlı şekilde** farklıysa (aynı günlerin coinleri birlikte hareket ettiği için anlamlılık gün kümeleriyle hesaplanır) bot bir ağırlık alır:
   - **işe yarıyor:** dediği yönde isabet tabandan iyi → ağırlığı o yönde
   - **ters:** dediğinin tersi olmuş → ağırlığı ters yönde, denetçi ŞÜPHELİ der
   - **etkisiz / az veri:** ağırlığı 0
4. **Tutarlılık:** Dönem 4 eşit parçaya bölünür; bir sinyalin tabandan farkı her parçada ayrı hesaplanır. Gerçekten işe yarayan bir sinyal dönemlerin çoğunda aynı yönde çalışmalıdır (panelde "4 dönemin 3'ünde aynı yönde").
5. **Dönem dönem sınav (walk-forward):** Dönemin ilk %40'ı yalnızca öğrenmedir. Kalan süre 4 parçaya bölünür ve her parça, **yalnızca ondan önceki veriyle** öğrenilmiş kurallarla, hiç görülmeden sınanır. Üç kural yarışır (eşikler eşit kuralla aynı sayıda AL sinyali üretecek şekilde seçilir: aynı sayıda sinyalden hangisi daha isabetli?):
   - **Eşit oy** — her bot aynı
   - **Ağırlıklı** — geçmişte işe yarayan botların ağırlıkları
   - **Rejime göre** — BTC'nin boğa ve ayı rejimi (#73) için ayrı öğrenilmiş ağırlıklar; bir taktik (ör. "sert düşüşten sonra al") bir rejimde işe yarayıp ötekinde yaramayabilir
   
   Bir kural ancak tüm sınama dönemlerinin birleşik sonucunda eşit oydan **daha isabetli** ve getirisi **istatistiksel hata payından fazla düşük değil** ise **ve** dönemlerin çoğunda (4'ün en az 3'ünde) daha isabetliyse canlıda kullanılır. Getiri tek bir ~2,5 aylık dönemde birkaç büyük hareketle belirlendiği için dönem bazında yalnızca isabet karşılaştırılır. Rejime göre kural, daha karmaşık olduğu için ağırlıklıyı da geçmelidir. **Ortak model** dördüncü adaydır: ağırlıklı kural her botu ayrı ölçtüğü için aynı şeyi söyleyen botlar (ör. "48 saatte sert düştü" ve "24 saatte %8 düştü") iki kez sayılır; ortak model tüm görüşleri birlikte öğrenir (düzenlileştirilmiş doğrusal olasılık modeli, düzenlileştirme gücü öğrenme verisinin son çeyreğinde seçilir) ve her görüşe, ötekiler hesaba katıldıktan sonra kalan katkısını verir. O da ancak önce seçilen kuralı geçerse kullanılır. Kesin AL için de ayrı yarış yapılır; iki Kesin AL kuralından hiçbiri hem toplamda hem dönemlerin çoğunda kâr etmediyse **Kesin AL kapatılır** (panelde "Şu an Kesin AL verilmiyor" yazar, haftalık geri test kârlı bir kural bulunca kendiliğinden açılır). Canlıdaki gibi bir coinde açık Kesin AL varken (72 saat) yeni sinyal sayılmaz. Seçilen yöntem en sonunda tüm veriyle yeniden öğrenilir.

**Yön söylemeyen dikkat botları** (ör. #33 Bollinger sıkışması, #34 ATR patlaması, #40 volatilite rejimi, #47 işlem sayısı) karara katılmaz; kendi iddialarına göre ölçülürler: uyarıdan sonraki 24 saatte fiyat, coinin normal oynaklığına göre gerçekten daha fazla (ya da "durgun" diyenler için daha az) oynamış mı? İlk geri test #33'ün "sert hareket gelebilir" iddiasının yanlış olduğunu gösterdi (sonraki 24 saat %31 daha sakin geçti); mesajı buna göre düzeltildi.

**Kesin AL çıkışı** da geri testte seçilir: 72 saatlik 1/½, 1/1, 1,5/1 ve ½/½ ATR hedef/stop seçenekleri, 24 saatlik 1/1 ve ½/½ seçenekleri ve hedefsiz **izleyen stop** (zarar-durdur, görülen en yüksek fiyatın 1 ATR altında yukarı taşınır) her dönemde öğrenme verisinde denenir. Ardından **BTC filtresi** denenir (BTC son 24 saatte %2'den fazla düştüyse Kesin AL verme); yalnızca öğrenme döneminde ortalama getiriyi artırıyorsa açılır. Seçim yöntemi sonraki dönemde doğrulanır; aday sayısı aşırı uyumu önlemek için az tutuldu. Sonuç ancak süre dolacak kadar veri varsa sayılır (erken bitenler kayırılmasın). Kesin AL sonuçlarında önce hedefe / önce zarar-durdura değen ve 72 saatte ikisine de değmeyen sinyal sayıları, kârla kapananların oranı ve sinyal çıkan **farklı gün sayısı** raporlanır. Sinyaller çoğunlukla sert düşüş günlerinde birçok coinde birden çıktığı için gün sayısı, bağımsız örnek sayısına sinyal sayısından daha yakındır.

Emir defteri (51-60), 15 dakikalık mum (9) ve CoinGecko (63-64) botlarının geçmiş verisi olmadığı için test edilemez (açık pozisyon botu 78 artık Binance'in günlük açık pozisyon arşiviyle sınanıyor); ağırlıklı kuralda etkileri sıfırdır. Bunları **canlı bot karnesi** ölçer (aşağıda). Panelin **🧪 Geri test** sekmesi dönem dönem karşılaştırmayı ve her botun geçmiş karnesini gösterir; coin ayrıntısında her botun yanında geçmiş isabeti yazar.

**Araştırma dökümü:** her geri test, tüm geçmiş ölçümleri `arastirma` dalına `noktalar.json.xz` olarak yazar. Böylece
yeni kurallar botları 2,5 saat yeniden çalıştırmadan denenebilir: `geritest.dokum_oku(yol)`. Sütun düzeni ve xz
sıkıştırma, eski satır düzeni ve gzip'e göre ~%40 küçüktür. Dosya yine de 95 MB'ı aşarsa 90 MB'lık parçalara
(`noktalar.json.xz.00`, `.01`, …) bölünür; `dokum_oku` parçaları kendisi birleştirir. Eski `.gz` dökümler de okunur.

## 🤖 Canlı bot karnesi

`botlar/bot_karne.py`: Her 4 saatte bir tüm botların her coindeki görüşü (denetçinin susturdukları dahil) fiyatla birlikte kaydedilir; 24 saat sonra gerçek fiyatla karşılaştırılır. Ölçüm geri testle aynıdır: yönlü görüşten sonra fiyat yükseldi mi (genel yükselme oranına göre, gün kümeli anlamlılık), yönsüz uyarıdan sonra fiyat normalden çok mu oynadı? Son 90 günün günlük toplamları `hafiza.json`'da saklanır. Bir bot hakkında hüküm için en az **14 gün ve 200 ölçüm** gerekir. Panelde **📊 Karne** sekmesinde ve coin ayrıntısında her botun yanında ("Canlı: …") görünür; denetçi ters çalışan botu ŞÜPHELİ işaretler. Şimdilik yalnızca gösterilir; karara katılmaz.

## AL / BEKLE kararı ve sinyal karnesi

Her saat, her coin için bir karar gösterilir (`botlar/karne.py`). Geri testin seçtiği kural kullanılır:

- **Eşit oy:** Uyarı veren bot 2 puan, sadece görüş bildiren bot 1 puan. Yükseliş puanı toplamın **%70'i veya fazlasıysa ve toplam en az 6 puansa → AL**, değilse **BEKLE**.
- **Ağırlıklı:** Her botun görüşü geri testte ölçülen etkisiyle toplanır (skor). Skor eşiği geçerse **AL**, değilse **BEKLE**. Eşik, eşit kuralla aynı sıklıkta sinyal üretecek şekilde seçilir.
- **Rejime göre:** Ağırlıklı gibi, ama ağırlıklar BTC'nin o anki rejimine (#73: boğa / ayı) göre ayrı öğrenilmiştir; rejimin kendi etkisi de skora eklenir. Rejim için yeterli geçmiş yoksa genel ağırlıklar kullanılır.

Denetçinin susturduğu botlar hiçbir kuralda sayılmaz. Yalnızca spot alım için kullanıldığından SAT kararı yoktur; düşüş görüşü BEKLE sayılır.

**Karne:** Her yeni karar (karar değiştiğinde ya da 24 saatte bir) o anki fiyatla ve kararı veren kuralla kaydedilir; karne yalnızca şu anki kuralın kararlarını sayar. 24 saat sonra fiyata bakılır:

| Karar | Doğru sayılır, eğer 24 saat sonra… |
|---|---|
| AL | fiyat yükselmişse |
| BEKLE | fiyat ±%2'den az oynamışsa |

Panelin **📊 Karne** sekmesi isabet oranını, ortalama getiriyi ve son 30 sinyali gösterir. En az 20 AL sinyali sonuçlandıktan sonra isabet %50'nin (yazı-tura) **istatistiksel olarak anlamlı şekilde** altındaysa denetçi #70'i **ŞÜPHELİ** işaretler ve sohbette uyarı verir. Karar değiştiğinde Telegram'a bildirim gider.

> Kararlar test aşamasındadır. Gerçek parayla kullanmadan önce karnenin birkaç hafta boyunca yazı-turadan anlamlı şekilde iyi olduğunu görün.

## 🐢 Seyrek işlem stratejileri ve BTC trend sinyali

Sık alım satımda komisyon küçük tahmin gücünü yediği için günler / haftalar boyu tutan, parametreleri önceden
sabitlenmiş stratejiler ayrıca sınanır (`strateji.py`, `strateji.yml`, her pazar; günlük veri, komisyon %0,1 / taraf):
BTC trend (50 günlük ortalamanın üstündeyse BTC tut = AL / TUT, altındaysa sat ve bekle = BEKLE), trend sepeti, haftalık momentum; kıyas olarak
BTC ve tüm coinler al-tut. BTC trendi ayrıca Binance'teki tüm BTC geçmişinde 50 / 100 / 200 günlük ortalamalarla
sağlamlık kontrolünden geçer (en iyisini seçmek için değil; sonuç tek bir ayara bağlı mı diye).

**Canlı sinyal: trend portföyü (Aralık 2026'dan itibaren).** Trend için ayrılan paranın yarısı BTC'ye, yarısı ETH'ye
ayrılır; her yarı kendi coininin son kapanmış günlük mumu 50 günlük ortalamasının üstündeyse o coinde (AL / TUT),
altındaysa dolarda bekler (BEKLE). Her saat kontrol edilir; bir coinin durumu değişince panelde ve Telegram'da
("📈 TREND PORTFÖYÜ DEĞİŞTİ") bildirilir, mesajda iki coinin güncel durumu ve dağılım da yazar. Seçim, 680 coinlik
(delist dahil) 2017–2026 verisinde önceden kayıtlı 17 adayla yapılan araştırmaya dayanır: ayrıntı ve dürüst
sağlamlık notları [ARASTIRMA.md](ARASTIRMA.md). Canlı karne de portföyü, yalnız BTC trendini ve BTC'yi tutmayı aynı
günden itibaren kağıt üstünde karşılaştırır. Araştırma verisi `gunluk_veri.py` ile her pazar `gunluk` dalına
toplanır (`arastirma-veri.yml`).

**Uydu listesi (Aralık 2026'dan itibaren, isteğe bağlı küçük pay).** BTC ve ETH dışındaki en büyük 6 coin (en az 1
yıldır işlem gören, son 90 günün ortalama hacmine göre; stabil coin, hisse ve kaldıraçlı tokenler hariç) 30 günde bir
seçilir. Önerilen pay trend parasının %20'si, her coine bunun 1/6 kadarı; her coin kendi 50 günlük ortalamasının
üstündeyse AL / TUT, altındaysa BEKLE. Durum değişince, listeye coin girip çıkınca Telegram'a "🛰️ UYDU LİSTESİ
DEĞİŞTİ" gelir (kategori `uydu`, `/ayar` ile kapatılabilir). Kendi canlı karnesi vardır. Geri testte tek başına son 4
yılda zayıf kaldığı için ana portföye alınmadı (ayrıntı [ARASTIRMA.md](ARASTIRMA.md)).

**Canlı karne (Aralık 2026'dan itibaren):** bot, kaydın başladığı günden sonra kapanan her günü bir kez işleyerek
stratejiyi kağıt üstünde uygular (geriye dönük değil, sonradan değiştirilemez): "10.000 TL ile başlasaydın" strateji
ne olurdu, BTC'yi alıp hiç satmasaydın ne olurdu, dolarda bekleseydin ne olurdu. Her durum değişiminde %0,1 komisyon
düşülür; TL karşılığı başlangıç ve güncel USDT/TRY kuruyla hesaplanır (`hafiza.json` → `BTC_KARNE`, panelde BTC kartı).

**İyileştirme denemeleri:** üç fikir, ayarları önceden sabitlenerek tüm BTC geçmişinde denenir: oynaklığa göre
pozisyon büyüklüğü (hedef %40 / 60 / 80), kademeli giriş (50 günlüğün üstünde yarım, 100 / 200 günlüğün de üstünde
tam) ve ETH eklemek (yarı BTC, yarı ETH, her biri kendi 50 günlüğüne göre). Karar kuralı da önceden sabittir: bir
fikir ancak her ayarında ve geçmişin iki yarısında da 50 günlük kuraldan hem daha yüksek Sharpe hem daha küçük (ya da
eşit) en büyük düşüş verirse "daha iyi" sayılır. Canlı sinyal bu sonuca göre kendiliğinden değişmez.
İlk sonuç (2018-03 – 2026-12, Binance BTC/ETH): üç fikrin hiçbiri kuralı geçmedi. En yakını oynaklığa göre
pozisyon: hedef %40 ve %60 iki yarıda da biraz daha iyi (hedef %40: Sharpe 1,10 → 1,21, en büyük düşüş −58% → −47%,
ama yıllık getiri 45% → 38%), hedef %80 ise temel kuralla neredeyse aynı (BTC oynaklığı nadiren %80'i aşıyor).
Kademeli giriş ve ETH eklemek iki dönemde birden daha iyi olmadı.

**Büyüklük önerisi (Aralık 2026):** karar kuralı değişmedi, ama panelin BTC trend kartı, Telegram trend bildirimi ve
haftalık özet artık oynaklığa göre bir **büyüklük önerisi** de gösterir: `min(1, %40 / son 30 günün yıllık
oynaklığı)` (`strateji.pozisyon_onerisi`). Örneğin oynaklık %65 iken "bu strateji için ayırdığın paranın %62
kadarı". Al/sat zamanını değiştirmez, yalnızca ne kadar alınacağını söyler. Bağlayıcı değildir, çünkü fikir katı
kuralı tam geçmedi.

**Telegram mesaj seviyesi:** GitHub → Settings → Secrets and variables → Actions → **Variables** bölümünde
`TELEGRAM_SEVIYE` = `az` yapılırsa yalnızca BTC trend, AL işlemi aç / kapa, delist duyurusu ve haftalık özet gelir
(varsayılan `hepsi`: karar değişimleri, bot uyarıları ve denetçi mesajları da).

**Satış bildirimleri:** AL işlemi mesajında en geç satış zamanı Türkiye saatiyle yazılır (ör. "12.12 Cumartesi
19:33"). Satış zamanına 75 dakikadan az kalınca bir kez **"⏰ SATIŞ ZAMANI YAKLAŞIYOR"** mesajı gelir (botlar saatte
bir çalıştığı için). İşlem kapanınca (süre, zarar-durdur ya da hedef) **"🔴 SAT"** mesajı gelir: satış fiyatı, sonuç ve
ne yapılacağı yazar. Bu mesajlar her Telegram seviyesinde gönderilir.

**Güçlü AL bildirimi:** Telegram'a yalnızca **güçlü AL** gider. Güçlü AL, karar AL ve skorun işlem giriş eşiğinde
ya da üstünde olması demektir (AL'ların en güçlü %30'u). Zayıf AL'lar yalnızca panelde görünür; BTC ve ETH'nin
"→ AL" karar değişimi mesajı da gönderilmez. Bir coin güçlü AL'a yeni girdiğinde tek bir toplu
"🟢 GÜÇLÜ AL SİNYALİ" mesajı gelir: skora göre sıralı, en fazla 15 coin, aynı coin en fazla 4 saatte bir
(`calistir.al_bildirimi`). Mesaj, kârlı bir işlem kuralı yoksa işlem takibinin açılmadığını da söyler. İşlemi açılan
coin ayrı "🟢 AL … (güçlü sinyal)" mesajıyla bildirilir. Güçlü AL mesajları her Telegram seviyesinde gönderilir.
Panelin **🔔 Alarm** sekmesinde de **"🟢 Güçlü AL sinyali"** seçeneği var (varsayılan açık). Sayfa açıkken panel küçük `surum.json` dosyasını saniyede bir yoklar. Yeni analiz yayınlanınca `ozet.json` hemen indirilir ve bir coin güçlü AL'a girdiyse ses, titreşim ve bildirimle haber verir. Aynı coin için en fazla 4 saatte bir.

**Delist alarmı:** her çalışmada Binance'in delist duyuruları kontrol edilir; analiz edilen ya da açık işlemi olan bir
coin için duyuru çıkarsa Telegram'a bildirim gelir ve panelde Coinler sekmesinin başında 30 gün gösterilir (kaynak
erişilemezse sessizce atlanır).

**Haftalık özet:** Telegram ayarlıysa, her pazartesi 09:00 TSİ'den sonraki ilk çalışmada tek mesaj gelir: BTC trend
durumu ve ne yapmalı, canlı karne, son 7 günün AL işlemleri ve panel bağlantısı.

## 🧮 Pozisyon hesaplayıcı

**💼 Sermaye planı** (Hesap sekmesinin üstü): paranın ana kısmı en sağlam stratejide tutulur. Varsayılan dağılım:
**%80 BTC trend** (2017'den beri sınanan tek güvenilir strateji), **%20 saatlik AL işlemleri** (henüz kanıtlanmadı).
Pay değiştirilebilir ve cihazda saklanır. Kart şunları gösterir:
- trend payının şu an ne kadarının BTC'de olması gerektiği (trend AL / TUT ise oynaklığa göre büyüklük önerisiyle),
- AL payı ve her açık işlemin tutarı (işlemdeki "büyüklük" yüzdesi AL payının yüzdesidir),
- işlem başına risk.

Hesaplayıcı BTC için trend payını, diğer coinler için AL payını sermaye olarak kullanır. Telegram'daki AL işlemi ve
BTC trend mesajları da bu plana göre yazılır.

Panelde "🧮 Hesap" sekmesi (`botlar.html#hesap`): sermaye, alış fiyatı (boşsa canlı fiyat), zarar-durdur (fiyat ya
da yüzde), işlem başına risk (varsayılan %1) ve taraf başına komisyon (varsayılan %0,1, borsana göre değiştir)
girilir. Tutar = sermaye × risk % ÷ (zarar-durdur mesafesi + alış ve satış komisyonu); kaldıraçsız spotta sermayeyi
aşamaz. Zarar-durdur çalışırsa kayıp, coin miktarı, komisyon ve başa baş fiyatı gösterilir; altcoine sermayenin
%20'sinden fazlası, %2'den büyük risk ve çok yakın zarar-durdur için uyarır. Açık işlem ya da BTC trend için
zarar-durdur tek tıkla doldurulabilir. Hesap tarayıcıda yapılır; emir göndermez.

## 📈 AL işlemleri ve risk yönetimi

Panel ve Telegram, AL sinyalleri için işlem takibi yapar (gerçek emir yok; yalnızca bilgi). **Hangi alış-satış
kuralının kullanılacağına geri test karar verir:** aşağıdaki adaylar hiç görülmemiş dönemlerde komisyon dahil gerçek
işlem gibi yarışır (`geritest.ISLEM_ADAYLARI`, `geritest.islem_simulasyonu`).

| Aday | Alış | Satış |
|---|---|---|
| al | Her AL | AL bitince ya da 24 saatte |
| guclu | AL ve skor AL'ların en güçlü %30'unda | AL bitince ya da 24 saatte |
| tut72 | Güçlü AL | 72 saat tut (AL bitse de) |
| trend72 | Güçlü AL, BTC 50 günlük ortalamanın üstünde | 72 saat tut |
| cift_trend72 | Güçlü AL, BTC ve coinin kendisi 50 günlük ortalamanın üstünde | 72 saat tut |
| her_al_cift_trend72 | Her AL, BTC ve coin trendde | 72 saat tut |
| trend24 | Güçlü AL, BTC trendde | 24 saat tut |
| guclu_trend_al | Güçlü AL, BTC trendde | AL bitince ya da 24 saatte |
| her_al_trend72 | Her AL, BTC trendde | 72 saat tut |
| her_al_coin_trend72 | Her AL, coin trendde | 72 saat tut |
| ust10_24 | AL ve skor AL'ların en güçlü %10'unda | 24 saat tut |
| tut72_h8 | Güçlü AL | 72 saat tut, ama fiyat girişin %8 üstüne çıkarsa erken sat |
| tut72_h3atr | Güçlü AL | 72 saat tut, ama fiyat giriş + 3 × günlük ATR'ye çıkarsa erken sat |
| tut72_h15 | Güçlü AL | 72 saat tut, ama fiyat girişin %15 üstüne çıkarsa erken sat |
| tut72_h12 | Güçlü AL | 72 saat tut, ama fiyat girişin %12 üstüne çıkarsa erken sat |
| tut72_h10 | Güçlü AL | 72 saat tut, ama fiyat girişin %10 üstüne çıkarsa erken sat |
| ust10_72 | AL ve skor AL'ların en güçlü %10'unda | 72 saat tut (daha az ama daha güçlü işlem) |

**Hedef fiyat (Aralık 2026):** iki hedefli aday, hedefin hedefsiz "72 saat tut"tan daha iyi olup olmadığını sınar.
Bir saat içinde hem zarar-durdur hem hedef görülürse geri testte stop sayılır (temkinli). Hedefli bir kural seçilirse
canlıda işlem fiyat hedefe çıkınca "✅ hedefe ulaştı" ile kapanır. Panelde ve Telegram'da 🎯 hedef gösterilir.
Seçilen kural hedefsizse **referans hedef** gösterilir. Bu, geri testte o kuralla kârla kapanan işlemlerin ortanca
(brüt) kazancıdır (`referans_hedef_yuzde`): kârlı işlemlerin yarısı en az bu kadar kazandı. Bilgi amaçlıdır, satışı
tetiklemez; kısmi kâr almak için kullanılabilir.

`ust10_24` Aralık 2026'da tek aday olarak eklendi: 3 yıllık genişletilmiş testte skorun en güçlü %10'luk diliminde
24 saatlik ortalama getiri +%1,46, isabet %62,4'tü (en zayıf dilimde %42,3). Bu dilim sonuçlara bakılarak seçildiği
için, kural ancak sonraki sınamalarda da aynı şartları geçerse kullanılır. Çok aday eklemek tesadüfen iyi çıkanı
seçme riskini artırır; bu yüzden başka aday eklenmedi.

Hepsinde **acil zarar-durdur** (giriş − 3 × günlük ATR, en fazla %10 aşağıda) ve **büyüklük** kuralı (zarar-durdura
değerse sermayenin en fazla %1'i kaybedilecek kadar, en fazla %20) aynıdır; bir coinde aynı anda tek işlem.
Bir kural ancak **birleşik net getirisi standart hata payından büyükse ve dönemlerin çoğunda kârlıysa** seçilir.
**Hiçbiri bu şartı sağlamazsa canlıda yeni işlem açılmaz** (açık olanlar kendi kuralına göre kapanır); kurallar her
hafta yeniden sınanır.

**Aralık 2026 araştırması** (36 coin, hisse tokenları hariç, 4 sınama dönemi, komisyon %0,2): "AL bitince sat" her
dönemde kaybettirdi (işlem başına −%0,2 civarı; AL sinyali birkaç saatte söndüğü için komisyon kazancı yiyor).
72 saat tutmak daha iyiydi (en güçlü %10'da +%0,6, anlamlı değil); BTC ve coin trend filtreleriyle birleşik
sonuç +%1 – +%3'e çıktı ama kazancın neredeyse tamamı son dönemdendi, dönemlerin çoğunda zarar vardı. Yani saatlik
AL sinyalleri tek başına güvenilir bir işlem kuralı vermiyor; güvenilir bulunan tek yaklaşım günlük **BTC trend**
stratejisidir (yukarıda).

## 🔔 Canlı alarm (saniyelik)

Panelin **🔔 Alarm** sekmesi (`panel/botlar.html#alarm`) fiyatları Binance'in herkese açık canlı akışından **saniyede
bir** kontrol eder. Aşağıdaki durumlarda ekranda uyarı çıkar, ses çalar, telefon titrer ve izin verilirse cihaza bildirim
gelir:

- **Açık işlemlerin zarar-durduru:** fiyat zarar-durdura değince, %1 kala ve satış süresi dolunca. Saatlik analiz
  yeni işlem açınca ya da bir işlem kapanınca da haber verir (analiz 10 dakikada bir tazelenir).
- **Kendi fiyat alarmların:** coin ve fiyat (₺) yazılır. Yön şu anki fiyata göre kendiliğinden belirlenir; alarm bir
  kez çalar.
- **Ani hareket:** 5 dakika içinde, coinin son 24 saatteki tipik 5 dakikalık oynaklığının 5 katı kadar yükseliş ya da
  düşüş (en az %1, en çok %10).
  - Aynı anda 3 ya da daha çok coinde aynı yönde olursa tek bir "piyasa geneli" alarmı çalar.
  - Aynı coin için en fazla 20 dakikada bir çalar.
  - Varsayılan olarak BTC, ETH, açık işlemler ve alarm kurulan coinler izlenir; istenirse taranan tüm coinler.
- **BTC trend çizgisi:** BTC trend stratejisi, günlük kapanışın son 50 kapanışın (kendisi dahil) ortalamasının üstünde
  olup olmadığına bakar. Bugünkü mum için bu, "kapanış > önceki 49 kapanışın ortalaması" demektir. Fiyat bu eşiği %0,2
  payla geçince erken uyarı verilir; kesin karar yine günlük kapanışta (03:00 TSİ) verilir.

Sunucu yoktur; her şey tarayıcıda çalışır. Ayarlar ve fiyat alarmları yalnızca o cihazda (localStorage) saklanır.
Bu yüzden alarm **yalnızca sayfa açıkken** çalışır: bilgisayarda sekme arka planda olabilir, telefonda "Ekranı açık
tut" seçeneği var. **Telegram'a iletme:** sekmedeki "📨 Telegram'a da gönder" bölümüne bot token'ı ve chat ID girilirse
("Chat ID'yi bul" düğmesi bota yazılan son mesajdan bulur) çalan alarmlar Telegram'a da gönderilir; böylece bir
bilgisayarda açık bırakılan panel alarmları telefona iletir. Bilgiler yalnızca o tarayıcıda saklanır. Gerçek parayla işlemde zarar-durdur **borsaya emir olarak** girilmelidir; borsadaki stop emri
hiçbir alarmın yetişemeyeceği hızda çalışır.

**Neden saniyelik al-sat tahmini yok?**

- Geri testte saatlik AL sinyalleri bile komisyondan sonra kâr etmedi. Tutma süresi kısaldıkça komisyon ve alış-satış
  farkı kazancın daha büyük kısmını yer.
- Saniye/dakika ölçeğindeki fırsatlar çoğunlukla borsaya yakın sunucularla çalışan yüksek frekanslı işlemcilerin
  alanıdır.
- GitHub'ın zamanlayıcısı 5 dakikadan sık çalışmaz ve sık gecikir. Bu yüzden saniyelik takip Telegram yerine
  tarayıcıya konuldu.

Alarmın amacı tahmin değil, riski zamanında haber vermektir.

## 📲 Telegram bildirim ayarları (sunucu)

Paneldeki alarm seçenekleri yalnızca o cihazdaki tarayıcı alarmını yönetir; Telegram mesajlarını sunucu gönderir.
Hangi türlerin gönderileceği `tg_ayar.py` ile Telegram'dan seçilir: `/kapat uyari`, `/ac pompa`, `/kapat hepsi`,
`/ayarlar` (panel → Alarm → "📲 Telegram bildirimleri" düğmeleri botu bu komutla açar). Zamanlayıcı 5 dakikada bir
yalnızca `TELEGRAM_CHAT_ID` sohbetinden gelen komutları uygular, ayarı `pompa` dalında `telegram_ayar.json`'a yazar;
saatlik analiz, pompa radarı ve "botlar durdu" uyarısı göndermeden önce buna bakar.

Türler: guclu, islem, btc, pompa, delist, haftalik, durdu (varsayılan açık) · karar, uyari, denetci (varsayılan kapalı).
`TELEGRAM_SEVIYE=az` ayrıca uygulanmaya devam eder.

## 🚀 Pompa radarı (hacimli yükseliş)

Saatlik botlar yalnızca hacmi yüksek (günlük ≥ 5 milyon $) ve aşırı oynak olmayan (24 saatlik aralık ≤ %25) coinleri
analiz eder; SHELL gibi bir günde %50 pompalanan küçük coinler bu yüzden görünmez. `pompa.py` bu boşluğu kapatır:

- Zamanlayıcı döngüsünde **5 dakikada bir** Binance'teki **tüm USDT coinlerine** bakar (tek toplu 24 saatlik istek,
  ardından 24 saatte %5+ yükselen en fazla 40 coinin saatlik mumları).
- Kural: son **1-3 saatte en az %6 yükseliş** ve o saatlerdeki hacim, son 7 günün saatlik ortanca hacminin
  **en az 5 katı** (pencerede en az 300 bin $, 24 saatlik hacim en az 1 milyon $ — `POMPA_MIN_HACIM`).
- Yeni tespit Telegram'a gider (aynı coin en fazla 6 saatte bir), sonuç `pompa` dalına `pompa.json` olarak yazılır.
  Panelde en üstte "Hacimli yükseliş" şeridi, **🚀 Pompa radarı** sekmesi ve canlı alarmda "Hacimli yükseliş" seçeneği.
- **Karne:** her tespitin 1/4/24 saat sonraki fiyatı ve 24 saatteki en iyi/en kötü fiyatı kaydedilir.
- **Geçmiş testi** (`python pompa.py --gecmis`, haftada bir kendiliğinden): en hacimli ~150 coinin son ~125 günlük
  saatlik mumlarında aynı kural saat saat uygulanır; tespit sonrası 1/4/24/72 saat getirisi ve 72 saatte önce +%10'a mı
  −%8'e mi değdiği ölçülür (bugün listede olan coinler: biraz iyimser).
- Tespit **AL sinyali değildir**: pompaların çoğu geri verir. Radarın işi fırsatı ve elindeki coindeki ani pompayı
  kaçırmamak; kovalamanın işe yarayıp yaramadığını karne ve geçmiş testi gösterir.

## 🟢 Kesin AL (kaldırıldı)

> **Kesin AL kaldırıldı.** Geri testte gerçek işlem gibi (her coinde tek işlem, al-tut-sat) ölçüldüğünde hiçbir Kesin AL tanımı — en güçlü %30 AL dahil — normal AL'dan iyi çıkmadı ve hiç görmediği dönemlerin çoğunda kâr etmedi. Ayrı bir "kesin" iddiası yanlış güven vereceği için yeni Kesin AL verilmez; aşağıdaki kriterler geri testte araştırma amacıyla ölçülmeye devam eder.
>
> **Gerçek işlem gibi sınama:** geri test, AL kararlarıyla gerçekten işlem yapılmış gibi hesap yapar: AL çıkınca al, AL bitince ya da 24 saat dolunca sat; bir coinde aynı anda tek işlem; alış + satış komisyonu %0,2 düşülür. Sonuç (işlem sayısı, kârlı oranı, brüt ve net getiri) panelin Geri test sekmesinde ve Coinler sekmesinin üstünde gösterilir. Normal AL istatistiği her saati ayrı saydığı için bu sonuçtan iyimser görünür.


`botlar/kesin.py`, botların **en güçlü uzlaştığı** coinleri panelin ilk sekmesinde listeler. "Kesin" bir garanti değildir. Bir coinin listeye girmesi için bütün kriterleri sağlaması gerekir:

1. Karar AL, yükseliş payı en az %85 ve yükseliş puanı en az 12
2. Yükseliş görüşü en az 3 farklı bot kategorisinden geliyor
3. Hacim teyidi: hacim, para akışı veya agresif alım botlarından en az biri yükseliş diyor
4. Aşırı ısınma yok: günlük RSI 75'in üstünde değil
5. Likidite: 24 saatlik hacim en az 5 milyon $
6. Fiyat gerçekten oynuyor ama aşırı değil: günlük ATR fiyatın %0,5'i ile %10'u arasında (stabil coin değil; zarar-durdur en fazla yaklaşık −%10)

Geri test ağırlıklı Kesin AL kuralını seçtiyse 1-3 yerine **ağırlıklı skor eşiği** kullanılır (geçmişte işe yarayan botların toplam etkisi; eşik, sinyallerin en güçlü küçük bir kısmını seçer).

Her Kesin AL için verilen fiyatlar (ATR = ortalama günlük fiyat aralığı):

| | Fiyat |
|---|---|
| **AL (giriş)** | güncel fiyat |
| **SAT (hedef)** | giriş + 1 × günlük ATR (geri test başka mesafe seçtiyse o) |
| **Zarar-durdur** | giriş − ½ × günlük ATR (kazanç/risk oranı 2; geri test başka mesafe seçtiyse o) |

**Skor nereden geliyor?** (Kesin AL kartında ve her coinin sayfasında) Ağırlıklı kuralda karar oy sayısıyla verilmez: "4 bot yükseliş, 21 bot düşüş" diyen bir coin Kesin AL olabilir. Her görüş, geri testte o görüşten sonra fiyatın gerçekte ne yaptığına göre puanlanır; geçmişte fiyatı tahmin edemediği ölçülen görüşler 0 sayılır. Bazı botların "düşüş" demesi geçmişte yükselişten önce gelmiştir (sert düşüşten sonra toparlanma); bu botlar skoru artırır. Panel her Kesin AL kartında skoru oluşturan botları, her birinin geçmişteki sonucunu (sonrasında fiyatın yükselme oranı, örnek sayısı, kaç dönemde tekrarladığı) ve skora katkısını gösterir; Telegram bildirimi de bu botları yazar. Yükseliş ve düşüş diyen tüm botlar mesajlarıyla ve skora etkileriyle ayrıca listelenir.

**Kesin AL karnesi:** Her sinyal 72 saat boyunca saatlik mumlarla izlenir. Fiyat önce hedefe değerse ✓, önce zarar-durdura değerse ✗ sayılır. İkisi de olmazsa süre doldu sayılır. Kazanç/risk oranı 2 olduğu için başabaş isabeti %33'tür. Denetçi, en az 20 sonuçlanmış sinyalde isabet bu seviyenin istatistiksel olarak anlamlı şekilde altındaysa uyarı verir. Yeni Kesin AL sinyalleri ve sonuçları Telegram'a bildirilir.

## Bot listesi

### Fiyat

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
| 33 | Bollinger Sıkışması | Bant genişliği son 5 günün en dar seviyesine inerse uyarır (piyasa sıkıştı; geri testte sıkışmadan sonraki 24 saat genellikle sakin geçti, kırılım daha uzun vadede gelir). |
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

### Emir defteri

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

### Piyasa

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
| 70 | Uyarı Konsensüsü | Diğer botlardan en az 6'sı aynı yönde uyarı verirse güçlü sinyal olarak bildirir. |

### Göreli güç

| # | Bot | Görevi |
|---|---|---|
| 71 | Haftalık Göreli Güç | Coinin 7 günlük getirisi tüm coinlerin en iyi %10'undaysa (güçlü) ya da en kötü %10'undaysa (zayıf) uyarır. |
| 72 | Aylık Trend Momentumu | 30 günlük getiri, coinin kendi oynaklığına göre belirgin şekilde pozitif veya negatifse uyarır. |
| 73 | BTC Piyasa Rejimi | BTC'nin günlük grafikte boğa (50 günlük ortalamanın üstü) ya da ayı rejimine geçtiği gün uyarır; rejim sürdükçe görüşünü bildirir. |
| 74 | Trend Verimliliği | Son 48 saatte fiyat neredeyse düz bir çizgide (verimlilik ≥ 0.5) ve en az %3 ilerlediyse uyarır. |
| 75 | Piyango Etkisi | Son 30 günde tek günde %25'ten fazla yükselmiş coinler için uyarır (bu tür coinler sonrasında genellikle zayıf seyreder). |
| 76 | Fonlama Oranı Uç Değer | Vadeli işlemlerde fonlama oranı aşırı yüksekse (kaldıraçlı alıcılar çok kalabalık → düşüş riski) ya da negatifse (kısa pozisyonlar kalabalık → ani yükseliş riski) uyarır. |
| 77 | Hareket ve Fonlama | Son 72 saatte sert düşüş ya da yükseliş varken fonlama ne diyor: düşüşte negatifse toparlanma, düşüşe rağmen pozitifse devam riski, yükseliş kaldıraçla şiştiyse düşüş riski. |
| 78 | Açık Pozisyon ve Fiyat | Son 24 saatte fiyat düşerken açık pozisyon belirgin azaldıysa (kaldıraç temizlendi) ya da arttıysa (yeni kısa pozisyonlar) uyarır. Geri testte Binance'in herkese açık günlük arşiviyle (saat başı açık pozisyon) sınanır; canlıda Hyperliquid'den biriktirilir. |
| 79 | Göreli Fonlama | Coinin 24 saatlik fonlamasını piyasa ortancasıyla kıyaslar: belirgin düşükse (bu coinde kısalar kalabalık) yükseliş, belirgin yüksekse (kaldıraçlı alım yığılmış) düşüş riski der. |
| 80 | Piyasa Fonlaması | Piyasa geneli bot: tüm coinlerin ortanca fonlaması aşırı yüksekse düşüş, sıfırın altındaysa toparlanma ihtimali der. |
| 81 | Piyasa Genişliği | Piyasa geneli bot: coinlerin kaçının 7 günde artıda olduğunu ölçer. %15 ve altıysa aşırı satım (toparlanma), %85 ve üstüyse coşku (geri çekilme) ihtimali der; aradaki görüşü (%60 üstü sağlıklı, %40 altı zayıf) ayrıca ölçülür. |

> 71-75 kripto araştırmalarında incelenmiş etkilere dayanır (kesitsel momentum, zaman serisi momentumu, piyasa rejimi, trend verimliliği, "piyango" etkisi). Hepsi diğer botlar gibi geri testten geçer.

## 📈 Vadeli işlem verisi (botlar 76-78)
Fiyat ve hacim botlarının hepsi aynı kaynağa bakar; vadeli işlem botları kaldıraçlı yatırımcıların ne yaptığını ölçer. Veri herkese açıktır (anahtar ve emir yok): önce Binance vadeli işlemler, bulunulan bölgeden erişilemezse Hyperliquid. Fonlama oranları kaynaktan bağımsız olarak **8 saatlik eşdeğer yüzde** birimine çevrilir (normal seviye ≈ %0,01). Fonlama botları (76-77) 2 yıllık geri testte ölçülür; işe yaradıkları hiç görmedikleri dönemlerde kanıtlanmazsa ağırlıkları sıfır kalır, karara etki etmezler. Açık pozisyon botu (78) geri testte Binance'in günlük açık pozisyon arşiviyle (data.binance.vision, 5 dakikalık kayıtların saat başları) sınanır; canlıda veriyi Hyperliquid'den kendi hafızasında biriktirir.

**Günler süren işlem kuralı araştırması (Aralık 2026):** botlar 76-78'in sinyallerinden (ör. aşırı negatif fonlama,
açık pozisyonun sert düşüşü = "kapitülasyon") 24-72 saat tutan işlem kuralları 4 ayrı zaman diliminde, %0,2 gidiş-dönüş
komisyonla sınandı. Hiçbiri güvenilir çıkmadı: en iyisi (77 ve 78 aynı anda kapitülasyon / toparlanma sinyali verince 24 saat tut) işlem başına
net +%0,9 ± 0,7 (t ≈ 1,3, 4 dilimin 3'ünde artı) verdi, ama yaklaşık 30 denemenin en iyisi olarak sonradan seçildiği
için şans eseri olabilir; işlem kuralı olarak eklenmedi.
