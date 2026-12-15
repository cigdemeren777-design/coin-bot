# N1 ve N2 ileri testleri için erken bırakma (yalnız başarısızlık) · 15 Aralık 2026

Bu ek, [NET1_ILERI.md](NET1_ILERI.md) ve [N2_ONKAYIT.md](N2_ONKAYIT.md) kurallarına sonuç görülmeden eklendi.
Yazıldığı anda N1 ve N2 defterlerinde **hiç tamamlanmış işlem yoktu**. Amaç, açıkça kaybettiren bir modelin
90 gün beklenmeden "başarısız" sayılabilmesi. **Erken "başarılı" kararı yoktur**: terfi için önceki belgelerdeki
90 gün + 100 işlem ve tüm kabul şartları aynen geçerlidir.

## Kural

- Her defter (N1 ve N2) kendi başına değerlendirilir. Bakış anları: tamamlanmış işlem sayısı ilk kez
  **50**'ye ve ilk kez **75**'e ulaştığında (en fazla iki ara bakış). Başka anda karar verilmez.
- Ölçü: eşit ağırlıklı giriş günü net ortalaması (giriş günü = sinyal saatinden bir saat sonrasının UTC günü;
  aynı günün işlemleri tek gözlem), canlı defterdeki `net` değerleriyle (yön başına %0,15 gider dahil).
- Belirsizlik: UTC Pazartesi başlayan haftalar blok olarak, 10.000 tekrarlı önyükleme, tohum 20261215.
  Tek taraflı %95 **üst** sınır hesaplanır. En az 3 farklı hafta yoksa o bakışta karar verilmez.
- **Bırakma şartı:** üst sınır < 0 (yani model kârlı olsa bile bunun ihtimali çok düşük). Bu durumda defter
  "erken bırakıldı · başarısız" olarak işaretlenir; karar geri alınmaz. Kayıt toplamak sürebilir (masrafsız)
  ama model terfi edemez ve sonuçlar başarı kanıtı olarak kullanılamaz.
- Şart sağlanmazsa test normal takvimle sürer.

## Neden sadece başarısızlık

Ara bakışlarda başarı ilan etmek, şans eseri iyi görünen bir dönemde erken terfiye yol açar (çoklu bakış
hatası). Başarısızlık için erken durmak bu riski doğurmaz; en kötü ihtimalle aslında zayıf-kârlı bir modeli
kaçırırız. Bu bilinçli olarak tercih edildi.

Uygulama: `botlar/radar.py` içindeki `erken_durma`, sonuç `ozet.json` → `radar.deney.yon24.<N1|N2>.erken`.
