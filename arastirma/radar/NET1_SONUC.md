# N1 kârlılık sınavı · 14 Aralık 2026

**Karar — N1 geçmiş sınavı geçemedi.** Kârlı işlem oranı ve ortalama net getiri yükselse de kâr az sayıda güne yoğunlaştı. N1 yalnız kâğıt gözlemine eklendi. Paneldeki AL ve BEKLE etiketleri ve Telegram kararları değişmedi. Emir verilmedi.

## Sonuçlar

5 Ocak 2024 – 13 Aralık 2026 arşivinde 107 parite ve 1.725.949 satır vardı. 1.200 eksik gelecek etiketi korundu. İlk %40 eğitimden sonra altı ardışık dönemde 562.448 uygun karar noktası değerlendirildi. Her kat yalnız kendi geçmişiyle eğitildi. Eğitim ve sınama arasında en az 75 saat var. Son sınama bitince gelecekteki gözlem için 174.782 örnekle iki ağaç topluluğu eğitildi. Son model geçmiş sınav puanlarına dahil edilmedi.

| Aynı koşullar altında | R · rejimli bot kuralı | N1 · R ve iki model |
|---|---:|---:|
| İşlem | 3.345 | 1.060 |
| Kârlı | 1.514 (%45,26) | 587 (%55,38) |
| 24 saatte fiyat yükseldi | 1.632 | 613 |
| Hem yükseldi hem kâr etti | %42,12 | %50,57 |
| İşlem başına net ortalama | −%0,53 | +%0,80 |
| İşlem başına net ortanca | −%0,42 | +%0,59 |
| En kötü işlem | −%91,21 | −%23,39 |
| Eşit ağırlıklı giriş günü ortalaması | −%0,37 | +%0,34 |
| En iyi 5 gün çıkarılınca gün ortalaması | −%0,62 | −%0,14 |

Karar anından bir saat sonraki kapanışta alım, o andan 24 saat sonra satış. Her yönde %0,15 maliyet varsayımı. Aynı coinde çakışan pozisyon yok. N1 her saatte bağımsız süzüldüğünden eski kuralın pozisyondayken kaçırdığı girişleri de yapabilir. R geçmişte yeniden öğrenilmiş kıyas kuralıdır. Canlı sinyallerin birebir kaydı değildir.

N1 dönemlerinin net ortalamaları sırasıyla +%1,75, +%4,47, +%1,72, +%0,32, −%3,66 ve +%1,17. İkinci dönemde yalnız 8 işlem vardı. Altı dönemin yalnız biri yeterli sayıda gözlemle birlikte başarı ve kâr eşiğini geçti. Ortak başarı koşulu %60 idi. N1 toplam 91 giriş gününe yayıldı. Aynı günün işlemleri bağımsız deneyler sayılamaz.

Gecikme 0, 1 ve 2 saat, tek yön gider %0,10, %0,15 ve %0,25 kombinasyonlarında N1 ortalaması +%0,58 ile +%0,99 arasında kaldı. Buna rağmen hafta bloklarıyla 10.000 tekrarda önceden seçilen tek taraflı %5/12 alt sınırı eşit gün netinde −%0,59, ortak başarıda %38,55 çıktı. Olasılık hatası (Brier, küçük daha iyi) 0,239804 ile sabit tahminin 0,239337 değerinden kötü. Tahmin puanı güven yüzdesi olarak kullanılamaz.

## Sınırlı sermaye örneği

Sonuçlar alındıktan sonra eklenen açıklayıcı simülasyon, 9 Mart 2025 – 13 Aralık 2026. Başlangıç 1.000 USDT, her girişte gider dahil sabit 10 USDT. Nakit faizsiz, kaldıraç yok. Aynı saatte önce çıkışlar sonra alfabetik girişler. Aynı anda en çok 41 açık pozisyon, nakit yetersizliğinden atlanan işlem yok. 1.060 işlemin ardından **1.084,44 USDT** kaldı. Toplam +%8,44, yıllıklandırılmadı. Saatlik kapanışlarda satış gideri dahil zirveden en büyük düşüş %4,61. Mum içi kayıplar daha büyük olabilir. Minimum emir, kısmi dolum, gerçek fiyat farkları ve vergi hesaplanmadı. Tutar örnek amaçlıdır.

## Canlı gözlem

14 Aralık 2026 22.43 UTC tarihli eski tarama özetinde son 30 gün içinde 563 olgun ham AL kaydından 197'si kârlıydı (%34,99). Ortalama net −%4,25. Bekleyen 47 kayıt dışarıda. Farklı kural sürümleri ve tarama fiyatından giriş yüzünden bu sayı N1 ile doğrudan kıyaslanamaz.

Yeni gözlemde R1 ve N1 yalnız aynı güncel rejimli taramada bağımsız kaydedilir. [İleri gözlem planı](NET1_ILERI.md) gereği ilk değerlendirme için 90 tam gün ve 100 tamamlanmış N1 işlemi gerekir. Otomatik terfi yok. Sonuçlar veri dalında ozet.json dosyasının radar.deney.yon24 bölümüne gelir. Geçmiş parite seçimi yanlılığı ve önceki araştırmalarla dönem örtüşmesi sürüyor. Gelecekte kâr güvencesi yoktur.

## Tekrar üretme

[Ön kayıt](NET1_ONKAYIT.md) · [Sonuçlar](net1_sonuc.json) · [İşlem listesi](net1_islem.csv) · [Sermaye](net1_sermaye.json) · [Model](net1_model.json)

Python 3.12.14, NumPy 2.3.5, scikit-learn 1.8.0. Repo kökünden çalıştırın. Kaynak dal yeniden yazıldığı için sabit SHA256 değerine sahip arşivi kullanın.

```bash
cd arastirma/radar
mkdir -p /tmp/net1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
python net1.py /tmp/noktalar.json.xz /tmp/net1
python net1_kontrol.py /tmp/noktalar.json.xz /tmp/net1
```

İkinci eğitimde model, CSV ve sınav JSON'u ilk eğitimle bayt düzeyinde eşleşti. Son dönem silindiğinde önceki 1.580.185 satırın uygunluk ve girdi değerleri aynı kaldı. 4.711 karar ana geri test koduyla, 526 örneğin değişkenleri ve model puanları standart kütüphaneli hesapla karşılaştırıldı. 124 birim testi geçti.
