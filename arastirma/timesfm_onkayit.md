# Ön kayıt: Google TimesFM ile trend portföyü (12 Aralık 2026)

Sonuçlara bakılmadan önce yazıldı. Model: Google'ın açık kaynak zaman serisi modeli **TimesFM 2.5 (200M, Apache-2.0
lisanslı ağırlıklar)**, ayar yapılmadan (sıfır atış) kullanılıyor. 3.0 ağırlıkları ticari olmayan lisanslı olduğu için
canlıya alınamaz, bu yüzden 2.5 test ediliyor.

Kıyas: M1 (BTC + ETH, her biri kendi 50 günlük ortalamasıyla, yarı yarıya). Veri, dönem (2018-03-05 → son gün),
maliyet (taraf başına %0,15) ve motor (`motor.calistir`) ARASTIRMA.md bölüm 1 ile aynı.

## Tahmin
Her gün kapanışta, BTC ve ETH için yalnızca o güne kadarki en çok 1024 günlük kapanış fiyatı modele verilir
(geleceği görmez); 1 ve 7 gün sonrası için ortanca tahmin alınır.

## Adaylar (her coin 0,5 ağırlık)
- T7: 7 gün sonrası ortanca tahmini bugünkü kapanıştan yüksekse tut, değilse nakit.
- T1: 1 gün sonrası ortanca tahmini bugünkü kapanıştan yüksekse tut, değilse nakit.
- TM: M1 sinyali VAR **ve** T7 olumluysa tut (M1'e süzgeç).

## Geçme şartları (hepsi)
1. Ya (a) yıllık getiri iki yarının ikisinde de M1'den yüksek, ya da (b) Sharpe iki yarının ikisinde de M1'den en az
   0,05 yüksek VE en büyük düşüş M1'den en az 3 puan küçük VE yıllık getiri M1'den en fazla 2 puan düşük.
2. Aynı şart 1 gün geç işlemde de sağlanır.
3. Maliyet taraf başına %0,25 olunca da sağlanır.
4. Modelin yayımlanmasından sonraki dönemde (2025-10-01 → son gün; modelin eğitim verisinde olamayacak günler)
   yıllık getiri M1'den düşük değildir.

Ek bilgi (karar şartı değil): 7 günlük yön isabeti; "hep yükselir" demenin isabetiyle karşılaştırılır.
Birden fazla geçerse tüm dönem Sharpe'ı en yüksek olan seçilir. Hiçbiri geçmezse M1 kalır.
