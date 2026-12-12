# Ön kayıt: büyük yükseliş + hacim patlamasını önceden bilmek mümkün mü? (12 Aralık 2026)

Bu dosya sonuçlara bakılmadan önce yazıldı. Olay tanımı, adaylar ve geçme şartları sonradan değiştirilmez.
Yalnızca herkese açık, yasal veri kullanılır (Binance günlük mumları).

## Veri
`gunluk_uzun.json.xz`: 680 USDT coini (196'sı delist), günlük açılış/yüksek/düşük/kapanış/dolar hacmi,
2017-08 → 2026-12. Stabil coinler hariç (`motor.STABIL`). Bir coin ilk 60 gününde değerlendirilmez.

## Olay (patlama)
t günü kapanışından sonraki 3 gün içinde (t+1 … t+3):
- en yüksek fiyat ≥ t kapanışının +%20'si, VE
- en az bir günün dolar hacmi ≥ son 30 günün (t dahil) ortanca günlük hacminin 5 katı.
Gelecekteki 3 günü verisi olmayan (delist) noktalar olay sayılmaz; işlem simülasyonunda son fiyattan satılır.

## Adaylar (t kapanışında yalnızca ≤ t verisiyle)
- A1 Sessiz birikim: t hacmi / 30 gün ortanca ≥ 2 ve |t günü getirisi| ≤ %3.
- A2 Sıkışma: son 7 günün (en yüksek − en düşük) / kapanış oranı, coinin son 180 günündeki değerlerin en düşük %10'unda.
- A3 Kırılım öncesi: kapanış 90 günlük en yükseğin en fazla %5 altında ve son 5 gün ortalama hacmi / 30 gün ortanca ≥ 1,5.
- A4 Yankı: son 30 günde en az bir "patlama günü" (günlük yüksek ≥ önceki kapanış +%20 ve hacim ≥ 5 × ortanca).
- A5 Küçük coin, artan hacim: 30 gün ortanca hacmi o günkü coinlerin alt yarısında ve 5 gün ort. / 30 gün ortanca ≥ 1,5.
- A6 Öğrenen model (lojistik regresyon): 1/7/30 günlük getiri, 1 ve 5 günlük hacim oranı, sıkışma yüzdeliği,
  90 günlük tepeye ve 30 günlük dibe uzaklık, liste yaşı (log), log ortanca hacim, BTC 7 günlük getirisi, son 30
  gündeki patlama günü sayısı. Her test yılı için yalnızca önceki yıllarla eğitilir (genişleyen pencere);
  eşik: eğitim skorlarının en üst %1'i (A6) ve %5'i (A7).

## Sınama
Test yılları 2019 … 2026 (8 yıl), her yıl yalnızca öncesiyle öğrenen/eşik belirleyen kurallar.
İşlem: t kapanışında al; +%20 hedef, −%10 zarar-durdur (aynı gün ikisi de görülürse stop), en fazla 3 gün;
maliyet taraf başına %0,15; bir coinde aynı anda tek işlem.

## Geçme şartları (hepsi)
1. İsabet artışı (olay oranı / taban oran) birleşik ≥ 2,0 ve 8 yılın en az 6'sında ≥ 1,5.
2. İşlem başına ortalama net ≥ +%1,0 ve 8 yılın en az 6'sında > 0.
3. Gün bazında (aynı gün açılan işlemlerin ortalaması tek gözlem) ortalama > 0, en az 100 farklı gün.
4. 1 gün geç girişte (t+1 kapanışı) ortalama net > 0.
5. En iyi 10 gün çıkarılınca toplam net > 0.

Geçen olursa canlıya "patlama öncesi izleme" bildirimi olarak eklenir; geçmezse eklenmez ve dürüstçe raporlanır.

## Ek (12 Aralık 2026, A-adaylarının sonucu görüldükten sonra, katalizör verisi görülmeden önce)
### B: Herkese açık katalizör — Binance "yeni listeleme" duyuruları
Kaynak: Binance duyuru arşivi (catalogId 48), duyuru zamanı = yayın zamanı (releaseDate). Fiyat: Binance spot
1 dakikalık / 1 saatlik mumlar. Yalnızca duyuru anında Binance spotta zaten işlem gören coinler (önceden fiyatı var).
Duyuru türleri başlıktan: F = vadeli (futures) kontrat listelemesi; M = mevcut coine marjin / Earn / Convert vb. ekleme.
Ölçüm: duyurudan e dakika sonra (e = 1, 5, 15, 60) al, 24 saat sonra sat; maliyet %0,3 (alım+satım). Aynı pencerede
BTC getirisi düşülerek fazla getiri de hesaplanır. Duyurudan önceki 24 saatteki hareket ayrıca raporlanır (sızıntı).
Geçme şartı (e = 15 dakika için; GitHub zamanlayıcısının gerçekçi gecikmesi): en az 50 olay, ortalama net fazla
getiri ≥ +%1, ortanca > 0, olayların görüldüğü takvim yıllarının en az %60'ında ortalama > 0.
Geçerse canlıda duyuru takibi + bildirim olarak eklenir; geçmezse eklenmez.

## Ek C (12 Aralık 2026, sonuçlara bakılmadan önce): patlama sonrası tutunma ("ikinci dalga")
Patlama günü e: günlük en yüksek ≥ önceki kapanış +%20 ve hacim ≥ 5 × önceki günün 30 gün ortancası (A4 ile aynı).
Sinyal (e + w günü kapanışında; arada yeni patlama olsa da ilk patlamaya göre):
- C1: w = 7, kapanış ≥ patlama öncesi kapanışın +%15'i.
- C2: w = 14, kapanış ≥ patlama öncesi kapanışın +%15'i.
- C3: C1 + coin ve BTC kendi 50 günlük ortalamasının üstünde.
İşlem: sinyal günü kapanışında al; −%20 zarar-durdur, en fazla 30 gün; maliyet %0,3; bir coinde aynı anda tek işlem;
delist olursa son fiyattan sat. Kıyas: aynı yaş filtresiyle rastgele coin-günleri, aynı çıkış.
Test yılları 2019 – 2026. Geçme şartları (hepsi): işlem başına ortalama net ≥ +%3 ve rastgeleden en az 3 puan iyi;
8 yılın en az 6'sında ortalama > 0; gün bazında ortalama > 0 ve en az 100 farklı gün; en iyi 10 gün çıkarılınca
toplam > 0; 1 gün geç girişte ortalama > 0.

## Ek D (12 Aralık 2026): vadeli listeleme duyurusu → düşüş (B'de sonuca bakarak bulundu; yeni örnekle doğrulama)
İlk örnekte (catalogId 48, 38 olay) vadeli kontrat duyurusundan 15 dk sonra spot coin 24 saatte BTC'ye göre ortalama
−%6,5 (ortanca −%8,7). Bu sonradan bulunduğu için yalnız YENİ örnekte sınanır: diğer duyuru katalogları taranır,
başlığı "Futures Will Launch" / "Perpetual Contract" içeren ve ilk örnekte olmayan (id'si
`arastirma/katalizor_ilk_ornek_idler.json` içinde bulunmayan) duyurular; coin duyuru anında spotta işlem görüyor olmalı.
Doğrulama şartı (hepsi): en az 40 olay; 15 dk sonra başlayan 24 saatlik BTC'ye göre fazla getirinin ortalaması ≤ −%2
ve ortancası < 0; olayların en az %60'ında fazla getiri < 0.
Doğrulanırsa: elinde coin olanlar için uyarı (Telegram + panel). Alım sinyali olarak KULLANILMAZ (açığa satış yok).
