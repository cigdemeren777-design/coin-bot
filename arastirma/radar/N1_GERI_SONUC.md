# N1'in 2021–2023 sınavı · sonuç

Kurallar `N1_GERI_ONKAYIT.md` dosyasında, veri indirilmeden önce sabitlendi. Model yeniden eğitilmedi
(net1_model.json, SHA 6622fc20…). Ayrıntılı sayılar: `n1_geri_sonuc.json`.

## Veri
- Binance resmi arşivi (data.binance.vision), 1 saatlik spot mumlar, 2021-01-01 … 2023-12-31.
- 721 USDT paritesi listelendi (sabit/itibari para ve kaldıraçlı jetonlar hariç); bu dönemde verisi olan 398 parite,
  7.745.969 saat. Sonradan kaldırılanlar da dahil (LUNA, FTT, SRM, ANC, MIR…).
- N1'e uygun 2.739.713 saat (393 parite); N1 eşiklerini geçen 91.004 saat.
- Bağımsız kontrol: rastgele 300 satırda girdiler canlı koddaki `net_izle.girdi` ile, puanlar `net1.oku_model` ile aynı çıktı.

## Sonuç (1 saat gecikmeli giriş, 24 saat tutma, işlem başı %0,15 maliyet, çakışmasız)

| | işlem | işlem günü | gün ortalaması | en iyi 5 gün hariç | hafta alt sınırı | isabet |
|---|---|---|---|---|---|---|
| Kıyas T (tüm uygun saatler) | 120.066 | 1.041 | **−%0,46** | −%0,52 | −%0,97 | %39,6 |
| N1 | 18.203 | 247 | **+%0,61** | +%0,20 | **−%0,42** | %47,1 |

N1 yıllara göre (gün ortalaması): 2021 +%0,48 · 2022 +%0,44 · 2023 +%1,26.
N1 zaman dilimleri (6 eşit parça, işlem başı net): +%0,56, +%0,64, −%0,09, −%0,27, +%0,48, +%2,45.
Maliyet %0,25 ve 2 saat gecikmede bile N1 işlem başı +%0,12; T her durumda negatif.

## Karar: **tutarlı değil** (4 koşuldan 3'ü)
1. Gün ortalaması > 0 — ✔
2. Kıyastan iyi — ✔ (yaklaşık +1,07 puan fark)
3. En iyi 5 gün hariç > 0 — ✔
4. Hafta bloklu alt sınır > 0 — ✘ (−%0,42)

Ön kayda göre 1 ve 2 sağlandığından N1'in seçiciliği eski yıllarda **vardır**; ancak sonuç istatistik olarak
şansa karşı yeterince güvenli değildir. İşlemler 3 yılın yalnız 247 gününe yığılıyor (günde ~74 işlem, aynı yönlü
piyasa hareketine bağlı), bu yüzden belirsizlik büyük. İleri test aynen sürer; bu sonuç terfi kanıtı değildir.
Ön kayıt gereği eşik, girdi, dönem ya da evren değiştirilip yeniden denenmeyecek.

## Sınırlar
- Canlıdaki AL kararı ayrıca bot puanı ve BTC düşüş rejimi koşulu ister; burada yalnız N1 sınandı (eski bot oyları yok).
- Mum verisi gerçek alış/satış emir defterini, kaymayı ve likidite sorununu tam yansıtmaz.
