# N1 · hiç görmediği eski yıllarda sınav · 15 Aralık 2026 · Veri indirilmeden önce sabitlendi

**Soru:** 13 Aralık 2026'da dondurulmuş N1 modeli (`net1_model.json`, SHA256
6622fc2094f836c8959adb83d0e8d90bd88a21f80d8e8ec043a18db1b3fc4d13), eğitim verisinin (5 Ocak 2024 sonrası)
**öncesinde**, 2021–2023 yıllarında da kârlı seçim yapıyor mu? Model yeniden eğitilmez, hiçbir ayar değişmez.

## Veri

- Binance'in resmi arşivi (data.binance.vision, aylık 1 saatlik spot mumları), Ocak 2021 – Aralık 2023.
- Evren: arşivde bu dönemde verisi olan **tüm USDT spot pariteleri, sonradan delist edilenler dahil**. Çıkarılanlar:
  sabit / fiat / altın tokenları (USDC, BUSD, TUSD, USDP, PAX, DAI, FDUSD, UST, USTC, SUSD, USDS, USDSB, EUR, GBP,
  AUD, BRL, TRY, RUB, UAH, NGN, BIDR, IDRT, BVND, AEUR, EURI, PAXG, XAUT) ve kaldıraçlı tokenlar (UP, DOWN, BULL, BEAR
  ekli). Fiyatı sıfır / negatif ya da en yüksek < en düşük olan mum atılır; aynı saatin tekrarı atılır.
- Uygunluk N1 ile aynı (`net1.girdiler`): kesintisiz 168 saat geçmiş, BTC geçmişi, son 24 saat işlem hacmi en az
  5 milyon USDT, son 24 saatin yüksek-düşük farkı kapanışın en çok %25'i, pozitif günlük ATR (UTC günlük mumlardan,
  yalnız kapanmış günlerle, 14 gün).

## Seçim ve ölçüm

- **N1:** her uygun saatte dondurulmuş iki model; getiri tahmini ≥ %0,30 ve ortak başarı puanı ≥ 0,52.
- **Kıyas T:** aynı uygun saatlerin tamamı (seçimsiz).
- Botların oyları (R kuralı, BTC rejimi) bu yıllar için yok; bu yüzden N1 burada **tek başına** sınanır.
  Canlıdaki "R AL + N1 + düşüşte toparlanma" zinciri birebir sınanmaz (sınır).
- Ölçüm N1 sınavı ile aynı (`yon.deger`): bir saat sonraki kapanışta alış, 24 saat tutuş, yön başına %0,15 gider,
  aynı coinde çakışan pozisyon yok, hafta bloklu önyükleme (10.000), dönem dilimleri = dönemin 6 eşit zaman parçası.
  Ayrıca yıl yıl sonuç raporlanır.

## Karar (önceden)

N1 "eski yıllarda tutarlı" sayılır, ancak **hepsi** sağlanırsa:
1. N1 eşit ağırlıklı giriş günü net ortalaması > 0.
2. N1 gün ortalaması > kıyas T'nin gün ortalaması.
3. En iyi 5 gün çıkarıldığında N1 gün ortalaması > 0.
4. Hafta bloklu alt sınır (`net_alt`, `yon.birlik`) > 0.

- Hepsi sağlanırsa: ileri test aynen sürer (bu, terfi kanıtı değildir; terfi için ileri test şart).
- 1 veya 2 sağlanmazsa: N1'in seçiciliği eski yıllarda yoktur; kullanıcıya rapor edilir ve kısa vadeli sinyallere
  güvenilmemesi önerilir. İleri testler masrafsız veri toplamak için sürebilir.
- Sonuca bakılarak eşik, girdi, dönem ya da evren değiştirilip yeniden denenmez.

Kod: `arastirma/radar/n1_geri.py` (veri indirme + sınav). Sonuçlar: `N1_GERI_SONUC.md`, `n1_geri_sonuc.json`.
