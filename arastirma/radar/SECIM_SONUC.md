# 14 Aralık 2026 · Saatlik sinyal sonuçları

[Ön kayıt](SECIM_ONKAYIT.md) 9276a8f · [Arşiv bilgisi](kaynak.json) · [İşlemler](secimler.csv) · [Tüm yöntemler](secim.json)

96 parite, 1.515.702 kayıt, 1.200 eksik etiket. Sınav 8 Mart 2025’te başladı. Arşiv 12 Aralık 2026’da bitti.
İlk %40 eğitim, ardından altı ileri yürüyen dönem. İlk çalışmadan farklı bir coin evreni var.
Dönemler büyük ölçüde örtüştüğü için bu, bağımsız canlı doğrulama sayılmaz.

| Yöntem | Toplam | 24 saatte yükseldi | Net kâr | İkisi birlikte | İşlem ort. | Giriş günlerine eşit ağırlık |
|---|---:|---:|---:|---:|---:|---:|
| Güçlü puan | 1.135 | 656 | 591 | 562 | +%0,35 | +%0,02 |
| Hacimli dönüş | 353 | 216 | 206 | 188 | +%0,61 | −%0,49 |
| Tek seçim | 192 | 104 | 94 | 87 | −%0,34 | −%0,34 |

İlk koşul karar fiyatını 24 saat sonraki fiyatla karşılaştırır. İkinci koşul bir saat sonra girip 24 saat tutunca her yönde %0,15 giderden sonra kazanç olmasını ister.
Hacimli dönüşte ortak başarı %53,26. Çok işlem çıkan günler ortalamayı yükseltti.
Her güne eşit ağırlık verildiğinde bu yöntemin net sonucu, aynı saatteki diğer uygun coinlerin ortalamasından 0,58 yüzde puan düşük.
Yedi adayın hiçbiri tüm koşulları geçemedi. Kısa vadeli AL kapalı.

Yeniden hesaplamak için bu dizinde, kaynak dosyasının SHA-256 özeti kaynak.json ile eşleştiğinde çalıştırın.

```sh
OPENBLAS_NUM_THREADS=1 python secim.py /tmp/noktalar.json.xz kaynak.json /tmp/sonuc
```
