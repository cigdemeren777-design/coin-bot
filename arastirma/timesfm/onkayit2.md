# Ön kayıt: TimesFM'in yan kullanımları (12 Aralık 2026)

Sonuçlara bakılmadan önce yazıldı. Model: TimesFM 2.5 (200M, Apache-2.0), ayar yapılmadan. Her tahmin yalnızca o ana
kadarki veriyi görür. "Model sonrası dönem": 2025-10-01 → son gün (modelin eğitim verisinde olamayacak günler).

## Test 1: Oynaklık tahminiyle pay ayarlama (trend portföyü)
- Her gün BTC ve ETH için 7 gün sonrası %10 ve %90 dilim tahmini alınır. Aralık = (q90 − q10) / bugünkü kapanış.
- O1: M1 ağırlığı × min(1; geçmiş aralıkların ortancası / bugünkü aralık). Ortanca yalnızca o güne kadarki
  aralıklardan hesaplanır (ilk 100 gün tam ağırlık). Ağırlık 0,05'lik adımlara aşağı yuvarlanır.
- Kıyas M1. Geçme şartları `arastirma/timesfm_onkayit.md` ile aynı (iki yarı, 1 gün geç, maliyet %0,25, model
  sonrası dönem).
- Bilgi: tahmin aralığının, gerçekleşen 7 günlük mutlak getiriyle ilişkisi (Spearman); aynı ilişki son 30 günün
  oynaklığı için de hesaplanır. Model geçmiş oynaklıktan iyi değilse bunu da yazarız.

## Test 2: Hacim anormalliği uyarısı
- Evren: 2020-01-01'den itibaren her gün, son 30 günün ortanca dolar hacmine göre ilk 100 coin (delist dahil).
- Her coin-gün için o güne kadarki (o gün hariç) en çok 256 günlük log dolar hacmi verilir, 1 gün sonrası tahmin
  alınır.
- Anormallik A (TimesFM): gerçek hacim > q90 tahmini VE gerçek hacim ≥ 3 × ortanca tahmin.
- Basit kural B (kıyas): gerçek hacim ≥ 3 × son 30 günün ortanca hacmi.
- Sonuç: o günün kapanışından itibaren 3 gün içinde fiyat önce −%10'a mı iner? (aynı gün ikisi birden olursa düşüş
  sayılır; karşı eşik +%10). Taban: evrendeki tüm coin-günler.
- "Dikkat" notu için geçme şartı (hepsi): A'nın düşüş oranı tabanın en az 1,3 katı (2020-2022 ve 2023-sonrası iki
  yarıda da, her yarıda en az 300 olay); model sonrası dönemde de en az 1,3 kat; ve iki yarıda da A'nın katı B'ninkinden
  yüksek (değilse TimesFM bir şey katmıyor demektir).

## Test 3: AL bildirimlerine süzgeç
- Güçlü AL bildirimlerinin (canlı skor, ilk %10) ileri yürüyen listesi `sinyal_listesi.py` ile çıkarılır
  (geritest ile aynı kurallar: 72 saatte önce +%10 mu, önce stop mu).
- Her sinyal için coinin o güne kadarki günlük kapanışları + sinyal anındaki fiyat verilir; 3 gün sonrası ortanca
  tahmin alınır.
- Süzgeç F: ortanca tahmin sinyal fiyatının altındaysa bildirim gönderilmez.
- Ölçü: (önce hedef oranı − önce stop oranı). Geçme şartı (hepsi): kalan sinyallerin ölçüsü tüm sinyallerinkinden
  en az 3 puan yüksek, zaman sırasına göre iki yarının ikisinde de; süzgeç sinyallerin en az %10'unu eler; en az 300
  sinyal kalır.
- Bilgi (stop mesafesi için): sinyaller tahmin aralığına göre üçe bölünür; her dilimde önce stop oranı yazılır.

Geçen kullanım canlıya alınır; geçmeyen açıkça yazılır.
