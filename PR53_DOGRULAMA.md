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
