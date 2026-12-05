# Coin Bot: canlıdan bağımsız model doğrulaması

Bu karşılaştırma gerçek işlem, yatırım önerisi veya model dağıtımı değildir. Canlı kuralı, panel verisini ve borsa hesabını değiştirmez. Aynı geçmiş veri, aynı 24 saatlik yön etiketi, Kesin AL için ortak en uzun 72 saatlik etiket süresi ve aynı maliyet varsayımlarıyla eşit, ağırlıklı, rejimli ve ortak (Claude) kurallarını karşılaştırır.

## Tekrar çalıştırma

```sh
python scripts/compare_models.py --coins 60 --hours 12000 --workers 8 \
  --start 2026-10-15T00:00:00Z --end 2026-12-04T10:00:00Z \
  --fee-bps 10 --spread-bps 5 --slippage-bps 5 --output comparison.json
```

Bu dönem ve maliyetler sonuçlara bakılmadan sabitlenmiştir. Model ve eşiklerin eğitimi, 24 saatlik etiketlerin sınama başlangıcına kadar tamamlanmasını gerektirir. Kesin AL çıkış/BTC filtresi seçiminde tüm adaylar için en uzun 72 saatlik pencerenin tamamlanması zorunludur. Sınama bitiminde de son 24/72 saatin etiketi sınama dışına taşırılmaz. Arada eksik saatlik mum varsa o boşluğun sonrasına sıçrayan etiket geçersizdir. Kesin AL adayları yalnızca tüm çıkış alternatiflerinin tamamlanabildiği ortak gözlemlerde sınanır. Sonuçta geçen coinlerin sayısı, zaman damgaları ve tüm adayların sinyal sayıları rapordan doğrulanır.

Komisyon ve kayma her iki yönde uygulanır; 5 baz puanlık toplam alış-satış farkının yarısı her yöne yansıtılır. Yön isabeti, maliyet öncesi fiyat yönünü; net pozitif oranı ise maliyet sonrası kârı ifade eder. Rapor sinyal başına ortalamadır, portföy getirisi değildir; birbiriyle örtüşen sinyaller, kapasite veya likidite garantisi yoktur. Gerçek emir gerçekleşmesi, tarihsel emir defteri ve gecikme modellenmez. Şu anki coin evreni geçmişte listeden çıkan coinleri kapsamaz. Sınama dönemi bu çalıştırmanın eğitiminden saklanır; daha eski incelemelerde o dönem kullanılmış olabileceğinden gerçek ileriye dönük, görülmemiş canlı deneme sayılmaz.

Bir sürümü yükseltmeden önce zaman ve bağımlı coin kümeleri üzerinden güven aralığı, işlem maliyeti duyarlılığı, kapasite kısıtlı tekrar ve gelecekte sabitlenmiş ayrı bir sanal çalışma dönemi gerekir.
