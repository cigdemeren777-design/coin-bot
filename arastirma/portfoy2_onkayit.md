# Ön kayıt: trend portföyü iyileştirmesi (12 Aralık 2026)

Sonuçlara bakılmadan önce yazıldı. Kıyas: M1 (BTC + ETH, her biri kendi 50 günlük ortalamasıyla, yarı yarıya).
Veri, dönem (2018-03-05 → 2026-12-10), maliyet (taraf başına %0,15) ve motor (`motor.calistir`, pozisyonlar sürüklenir)
ARASTIRMA.md bölüm 1 ile aynı.

## Adaylar
- E1 Ortalama birleşimi: her coin için 0,5 × (30 / 50 / 100 günlük ortalamalardan kaçının üstünde olduğu) / 3.
- V1 Oynaklık sınırı: M1 ağırlığı × min(1; yıllık %60 / son 30 günün yıllık oynaklığı); ağırlık 0,05'lik adımlara
  aşağı yuvarlanır (gereksiz al-sat olmasın).
- V2 Oynaklığa göre paylaştırma: trendde olan coinler arasında pay 1 / oynaklık ile orantılı (toplam, M1'in o günkü
  toplam ağırlığına eşit); 0,05'lik adımlara yuvarlanır.

## Geçme şartları (hepsi)
1. Ya (a) yıllık getiri iki yarının ikisinde de M1'den yüksek, ya da (b) Sharpe iki yarının ikisinde de M1'den en az
   0,05 yüksek VE en büyük düşüş M1'den en az 3 puan küçük VE yıllık getiri M1'den en fazla 2 puan düşük.
2. Aynı şart 1 gün geç işlemde de sağlanır.
3. Maliyet taraf başına %0,25 olunca da sağlanır.
Birden fazla geçerse tüm dönem Sharpe'ı en yüksek olan seçilir. Hiçbiri geçmezse M1 kalır.
