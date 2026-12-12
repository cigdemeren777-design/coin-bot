# Ön kayıt: sakin coinlerde AL bildirimi gönderme (12 Aralık 2026)

Fikir, TimesFM süzgeç testindeki bir yan gözlemden çıktı: tahmin aralığı dar (sakin) coinlerdeki Güçlü AL
sinyallerinde önce hedef %17,7 / önce stop %23,4; geniş aralıklılarda %41,6 / %32,3. Bu gözlem 1.218 sinyalin
kendisinde görüldüğü için o sinyallerde tekrar ölçmek iyimser olur. Bu yüzden **hiç bakılmamış ayrı bir sinyal
grubunda da** geçmesi şart.

## Kural S
- Oynaklık: coinin sinyal gününden önceki 30 günlük kapanışlarından günlük log getirilerin standart sapması
  (TimesFM gerekmez; günlük veri `gunluk_uzun`).
- Eşik: aynı gruptaki **önceki** sinyallerin oynaklıklarının %33'lük dilimi (en az 100 önceki sinyal yoksa süzgeç
  uygulanmaz). Geleceği görmez.
- Oynaklığı eşiğin altındaki sinyal için bildirim gönderilmez.

## Gruplar
- G1 (gözlemin yapıldığı grup): Güçlü AL, ilk %10 (`sinyaller.json`, 1.218 sinyal).
- G2 (doğrulama, hiç bakılmadı): skoru ilk %30 eşiği ile ilk %10 eşiği arasında kalan AL sinyalleri (aynı ileri
  yürüyen katlar, aynı 72 saat / +%10 / stop kuralı). G1 ile ortak sinyal yoktur.

## Ölçü ve geçme şartı (hepsi)
Ölçü = önce hedef oranı − önce stop oranı (puan).
1. G1'de zaman sırasına göre iki yarının ikisinde de kalan sinyallerin ölçüsü tümününkinden en az 3 puan yüksek.
2. G2'de kalan sinyallerin ölçüsü tümününkinden en az 3 puan yüksek; iki yarıda da kalanlar tümünden kötü değil.
3. Süzgeç her iki grupta sinyallerin en az %10'unu eler; G1'de en az 300 sinyal kalır.
Geçerse canlıda Güçlü AL bildirimine eklenir (oynaklık eşiği canlıda da yalnız geçmiş sinyallerden hesaplanır).
