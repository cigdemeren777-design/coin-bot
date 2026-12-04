# PR #53 sonrası doğrulama

## Yöntem

- PR #53, `888e59b` ile main dalına birleşti. Karşılaştırmanın eski sürümü bu dalın çalışmaya başlandığındaki `7901461` sürümüdür. Yeni sürümün model şeması `pr53-v2`.
- Aynı Binance Spot saatlik gözlemleri, aynı kronolojik sınırlar, aynı sermaye ve aynı işlem simülatörü kullanılır. Eski eğitici `git show` ile sabit commit'ten yüklenir. Eski ve yeni eğitici bağımsız dönemin sonucuyla güncellenmez. Bu düzen karşılaştırmada eğitici ve kural seçimi farklarını ölçer. Eski yayının geriye dönük ham performansını kopyalamaz.
- İlk %80 geliştirme. Geliştirme içinde genişleyen eğitim ve dört walk-forward sınaması. 24 saatlik AL etiketleri ve 72 saatlik Kesin AL çıkış seçimi kendi pencereleri tamamen dolmadan eğitime girmez. Son %20 bağımsız test. Holdout sonucu başka bir adayı seçmek için kullanılmaz. Walk-forward kazananı bağımsız dönemde en az 20 kesinleşmiş işlem ve pozitif net sonuç üretemezse Kesin AL kapanır.
- Varsayılan sanal sermaye 10.000 USDT, işlem başı 1.000 USDT, aynı anda en fazla 5 açık işlem. Her yönde 10 bp komisyon, toplam 5 bp spread (yarısı her yöne), her yönde 5 bp kayma. Sabit fiyatla gidiş dönüş yaklaşık %0,35 maliyet. Portföy, aynı saatte önce kapanışları işler, sonra yeni pozisyonları sembol sırasıyla açar. Bir sembolde aynı anda bir pozisyon açılır. AL ve Kesin AL ayrı hipotetik portföylerdir.
- Kesin AL takip ve simülasyonda aynı 72 saatlik kapanmış mum çözümleyicisini kullanır. Bir mum ikisine de değerse stop sayılır. Stop altında açılan mumda açılış fiyatı kullanılır. Kesintide, vade içinde doğrulanamayan pozisyon istatistiğe kâr veya zarar olarak yazılmaz. Sanal sermaye tahsisi vadede çözülür.
- Sharpe ve Sortino günlük özsermaye getirileriyle ve 365 gün üzerinden hesaplanır; drawdown saatlik değerlemelerden alınır. Zarar yoksa profit factor, ilgili varyans yoksa Sharpe/Sortino tanımsız bırakılır.
- Yönsüz uyarılar mutlak kapanış değişimine ek olarak sonraki 24 saatin yüksek-düşük aralığı ve saatlik log getirilerinin karelerinden hesaplanan gerçekleşen volatiliteyle ölçülür. Her metrik için örnek adedi ve piyasa tabanı raporlanır.

## Kapsam ve sınırlar

Arşiv kohortu sabit sekiz yüksek hacimli USDT paritesidir. Tarihsel borsa genelinde point-in-time üyelik ve delist edilen coinler yeniden kurulmadı. Analiz, mevcut canlı en hacimli 60 coin evreninin performansını kanıtlamaz. Sekiz coin üzerinde en az on coin isteyen göreli güç botu değerlendirme üretemez. Emir defteri, 15 dakikalık mum ve planlı olarak paylaşılan özellik kümesinin dışında bırakılan genel piyasa botları karara katılmaz.

Canlı karar ve geri test kapanmış saatlik mumları kullanır. Canlı GitHub Actions görevi normalde kapanıştan sonra çalışır. Kapanış fiyatı bir gözlem referansıdır; gerçek emir gecikmesi, kuyruk, likidite ve market impact verisi mevcut değildir. Stop ve hedef için saatlik mum içi gerçek işlem sırası bilinmez. Canlıda AL bir 24 saatlik gözlem kaydıdır; AL için ayrı sermaye simülasyonu yalnızca geri testte çalışır. Kesin AL, canlı gözlemde de sanal sermaye ve açık takip sınırına tabidir. Üretim karşılaştırması için ek ileriye dönük gözlem gerekir.

## Yeniden çalıştırma

```sh
python -m unittest discover -b -s tests
python scripts/binance_sample.py /tmp/binance-spot.json.gz
python scripts/compare_pr53.py /tmp/binance-spot.json.gz /tmp/pr53-results.json \
  --capital 10000 --stake 1000 --max-open 5 --fee 10 --spread 5 --slippage 5
```

`geritest.py` için eşdeğer ortam değişkenleri: `GERITEST_SERMAYE`, `GERITEST_TUTAR`, `GERITEST_AZAMI_ACIK`, `GERITEST_KOMISYON_BPS`, `GERITEST_SPREAD_BPS`, `GERITEST_SLIPPAGE_BPS`.

## Gerçek Binance sonuçları

[Arşiv ve geri test çalışması](https://github.com/cigdemeren777-design/coin-bot/actions/runs/47329123214) tamamlandı. [Tam sonuç JSON'u](reports/pr53-binance-spot.json), testteki metrikleri, katsayıları ve örnek sayılarını içerir. BTC, ETH, SOL, BNB, XRP, DOGE, ADA ve LINK için 224 Binance dosyasının SHA-256 arşiv sağlama toplamı doğrulandı. Ocak–Ağustos 2025 saatlik verisinden 42.472 ölçüm çıkarıldı. Bağımsız dönem UTC 17 Temmuz 2025 19:00–31 Ağustos 2025 00:00. USD değerler USDT cinsindedir.

| Bağımsız dönem | İşlem | Tepe açık | Son değer | Net getiri | Profit factor | Sharpe | Sortino | Azami düşüş |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Eski AL | 62 | 5 | 10.303,51 | +%3,04 | 1,49 | 1,82 | 2,83 | %3,57 |
| Yeni AL | 62 | 5 | 10.303,51 | +%3,04 | 1,49 | 1,82 | 2,83 | %3,57 |
| Eski ve yeni Kesin AL (seçim çıkışı kapalı) | 0 | 0 | 10.000,00 | %0,00 | — | — | — | %0,00 |
| Kesin AL eşit aday (gözlem) | 0 | 0 | 10.000,00 | %0,00 | — | — | — | %0,00 |
| Kesin AL ağırlıklı aday (gözlem) | 35 | 5 | 10.159,00 | +%1,59 | 1,23 | 0,75 | 1,31 | %6,31 |

AL için 122 giriş olayı oluştu, 60 olay sermaye/simüle pozisyon kapasitesi veya açık sembol nedeniyle işleme dönüşmedi. Kesin AL ağırlıklı aday, bağımsız dönemde kârlı olsa da walk-forward dönemlerinin yalnız ikisinde kârlıydı. Sonradan gözlenen pozitif sonuç seçim kararını değiştirmedi.

| Walk-forward dönem | AL eğitim noktası | Kesin AL eğitim noktası | Ağırlıklı Kesin AL hedef / stop ATR | İşlem | Net portföy |
|---|---:|---:|---:|---:|---:|
| 1 | 13.328 | 12.944 | 1 / 0,5 | 32 | −%1,23 |
| 2 | 18.400 | 18.016 | 1,5 / 1 | 3 | +%2,74 |
| 3 | 23.464 | 23.080 | 1 / 0,5 | 39 | −%2,48 |
| 4 | 28.536 | 28.152 | 1,5 / 1 | 11 | +%2,38 |

Eşit Kesin AL adayı dört dönemde de işlem üretmedi. Ağırlıklı adayın ikinci döneminde yalnız üç işlem vardı. Bu örnekte Kesin AL devreye girmedi.

| Dikkat botu | Geliştirme örneği | Sonraki 24 s aralık / taban | Gerçekleşen volatilite / taban |
|---|---:|---:|---:|
| #33 Bollinger Sıkışması | 1.165 | 0,85× | 0,82× |
| #34 ATR Patlaması | 350 | 2,41× | 2,36× |
| #35 Sessizlik Alarmı | 4.436 | 0,88× | 0,83× |
| #40 Volatilite Rejim Değişimi | 556 | 1,86× | 1,88× |
| #47 İşlem Sayısı Patlaması | 866 | 1,41× | 1,38× |
| #48 Hacim Kuruması | 3.745 | 0,96× | 0,95× |

Bu oranlar model geliştirme verisindeki betimleyici ölçülerdir. Bir sinyalin fiyat yönünü tahmin ettiğini ya da net kârlı olduğunu göstermez. Saatlik gözlemler birbirine bağımlıdır.

Regresyon paketi: `python -m unittest discover -b -s tests`, 37 test geçti. Üretim ortamında işlem açılarak doğrulama yapılmadı.
