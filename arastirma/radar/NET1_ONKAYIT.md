# N1 · 14 Aralık 2026 · Sonuçtan önce sabitlenen sınav

Amaç, panelde kullanılan BTC rejimli AL ailesini bir kârlılık filtresiyle sınamak.
Önceki sınıflandırıcılar yalnız yön ve ortak başarıyı öğreniyordu. Yeni iki küçük
ağaç topluluğu birlikte hem gider sonrası getirinin büyüklüğünü hem de ortak
başarıyı tahmin eder. Bu tek denemedir. Sonuca göre eşik aramayacağız.

- Kaynak arastirma dalı c5a7b6262a9bd4fb4bb92dee5ffbd969b3a2129b, noktalar.json.xz
  SHA256 0341780e32d53b112602dec93b7015a8424c2435b7a1b6e10c15ea5ba2cce457.
  Daha önce incelenen dönemlerle örtüşür. Parite seçiminde yanlılık kalır.
- YON_ONKAYIT ile aynı ilk %40, altı genişleyen eğitim, en az 75 saat ara,
  son 26 saatte karar yok. Yalnız kesintisiz 169 saat, son gün hacmi en az 5 milyon
  USDT, son gün yüksek-düşük farkı kapanışın en çok %25'i, pozitif ATR ve BTC geçmişi.
- Kıyas R, her katta eski rejimli yöntemin bot ağırlıklarını ve AL eşiğini sadece
  o kat öncesi etiketli arşivle yeniden hesaplar. Eğitimde tüm saatler,
  kararlar ortak uygun evrende. Tarihsel tarayıcının gerçek zamanlı sinyal günlüğü değildir.
- N1, R tarafından AL denmişse, getiri tahmini en az +%0,30 ve ortak başarı tahmini
  en az 0,52 ise seçer. İki model de uygun evrende her altıncı UTC saatiyle
  eğitilir. 1/4/24/168 saatlik coin ve BTC getirileri, farkları, son 24 saatin
  oynaklığı, kapanışın aralıktaki konumu, log hacim ve son dört saatlik hacim payı.
  Sembol, tarih, gelecekteki etiket, bot skoru ve ileri tepe kullanılmaz.
- sklearn HistGradientBoostingRegressor (kare kayıp) ve Classifier (log kayıp).
  60 adım, 7 yaprak, en az 250 örnek, öğrenme 0,05, L2=10, erken durdurma yok,
  tohum 20261214. Regresyon eğitiminde net getiri ±%15 ile sınırlı.
  Testte sınırlama yok. Eğitimde eksik yol başarısız ve −%15.
- 24 saatlik yön artışı ve 1 saat gecikmeli 24 saat tutuşta her yönde %0,15
  maliyet sonrası kâr birlikte başarıdır. Aynı coinde pozisyon çakışmaz.
  Eksikte son bilinen fiyat, giriş yoksa sıfır ve ayrıca tam kayıp stresi.
  YON_ONKAYIT tüm kabul ölçülerini, dokuz senaryoyu ve hafta bloklarını koru.
  Brier hatası tüm uygun sınama satırlarında eğitim sabitinden düşük olmalı.
  Ek olarak N1'in eşit gün ortalaması R'ninkini geçmeli. Nakit sıfır referans.
- Son kat sınamasından sonra olgun geçmişle nihai iki modeli arşivle.
  Otomatik terfi, emir veya bildirim yok. Geçse bile 90 tam gün ve 100
  olgun işlemden oluşan ayrı ileri sınama gerekir.
