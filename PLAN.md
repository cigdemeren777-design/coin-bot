# Gerçek Binance işlemlerine giden yol

## 1 — İlk sunucu sürümü (bu değişiklik)

- [x] Kapanmış mumlarla Python stratejisi; tekrar çalıştırmaya dayanıklı sanal motor.
- [x] Kalıcı SQLite hesap ve olay kayıtları; salt okunur takip paneli.
- [x] Bayat veri, BTC, pozisyon, bakiye, spread ve günlük zarar kontrolleri.
- [x] Tek motor kilidi, kalıcı alım duraklatma ve işlem mantığı testleri.
- [x] Sürekli sunucuda çalıştırmak için Docker tanımı ve kurulum belgesi.
- [ ] Hedef sunucuda Binance canlı veri erişimi ve Docker açılışını doğrulama.
- [ ] HTTPS, kullanıcı doğrulaması, kalıcı disk, yedekleme ve hata izleme ile yayın.

## 2 — Stratejiyi ölçme ve eski paneli birleştirme

- [ ] Tek Python stratejisinden olay sırasına göre portföy geçmiş testi: aynı bakiye,
  pozisyon, zarar, bekleme ve maliyet kuralları; geleceğe bakış olmadan.
- [ ] Geliştirmede kullanılmayan zaman aralığında doğrulama; farklı piyasa dönemleri.
- [ ] Net getiri, maksimum hesap düşüşü, açık risk, işlem sayısı ve kâr faktörü raporu.
- [ ] Canlı sanal takipte yeterli işlem örneği ve kesinti/yeniden başlatma denemeleri.
  Geçiş için süre tek başına yeterli değildir; kayıp sınırları kullanıcıyla belirlenir.
- [ ] Eski sayfanın yeni API'ye taşınması; TRY, hacme göre seçim ve haber filtrelerinin
  ayrı ayrı ölçülmesi. Mevcut sürümde bu filtreler uygulanmış gibi gösterilmez.

## 3 — Gerçek emir entegrasyonu

Bu aşama henüz uygulanmadı. Önce Binance Spot Testnet adaptörü eklenir:

- [ ] Sembol filtreleri, minimum tutar, fiyat/miktar adımları ve Decimal muhasebesi.
- [ ] Emir istemci kimliği; bağlantı kopmasında tekrar emir vermeden emir durumunu sorgulama.
- [ ] Kısmi gerçekleşme, komisyon varlığı, bakiye/emir/pozisyon mutabakatı.
- [ ] Desteklenen borsa tarafı koruyucu emirler ve bunların başarısızlığında davranış.
- [ ] Restart ve ağ kesintisinde sahipsiz pozisyon / çift emir senaryoları.
- [ ] Testnet denemeleri; canlı ortamdan ve sanal hesaptan ayrı veritabanları.

## 4 — Kullanıcı tarafından etkinleştirilen küçük canlı pilot

- [ ] İşlem yetkili, para çekme yetkisiz anahtar; mümkünse IP kısıtı; sunucu secret deposu.
  Anahtar sohbet, kaynak kod veya loglara yazılmaz.
- [ ] Kullanıcının belirlediği küçük toplam sermaye, işlem ve günlük/açık risk limitleri.
- [ ] Acil durdurma, borsa pozisyon kontrolü, uyarılar ve denetim kaydı.
- [ ] Kullanıcı gerçek hesap ve limitleri açıkça onayladıktan sonra canlı adaptörü açma.

Çalışan yazılım ile kârlı strateji farklı hedeflerdir. Test sonucu kabul edilebilir
değilse gerçek para aşamasına geçilmez; başarı yüzdesi tek başına geçiş ölçütü değildir.

## Analiz doğruluğu için önerilen sıra

1. Likidite: tüm aktif USDT spot pariteleri tara; alım için 24 saatlik hacim,
   bid/ask farkı ve emir defterindeki işlem tutarına uygun derinliği ayrıca ölç.
   Yetersiz verili yeni pariteleri görünür biçimde işaretle.
2. Çoklu zaman: 5dk giriş sinyalini 1sa trend ve BTC piyasa yönüyle teyit et.
   Filtrelerin katkısını ayrı deneylerle ölç; koşul eklemeyi başarı sayma.
3. Piyasa tipi: yükseliş, yatay ve yüksek oynaklık dönemlerini ayrı değerlendir.
4. Portföy riski: aynı yönde hareket eden coinlerin toplam riskini sınırla;
   sabit tutara ek olarak stop mesafesine göre pozisyon boyutlandırmayı test et.
5. Geçmiş test: o tarihte işlem gören pariteler, gerçek maliyetler, bakiye,
   eşzamanlı pozisyonlar ve günlük limitlerle olay sıralı simülasyon kur.
   Eğitimde kullanılmayan dönem ve ileri yürüyen test kullan.
6. Rapor: net getiri, maksimum düşüş, kâr faktörü, işlem başına beklenti,
   maliyetler ve örnek sayısını birlikte izle. Puanı kazanma olasılığı diye sunma.
7. Sanal ileri test: geçmiş testte iyi görünen kuralları canlı sanal hesapta
   karşılaştır. Gerçek paraya geçişi tek başına başarı yüzdesine bağlama.

Tarama kapsamı: aktif Binance USDT spot pariteleri. TRY/BTC/ETH kotasyonları,
vadeli işlemler ve başka borsalar bu sürümün kapsamı dışındadır. Liste her turda
keşfedilir; gruplar sırayla taranır. Sinyaller grup içinde puanla sıralanır,
bütün evren için aynı anda küresel bir sıralama yapılmaz. Açık işlem limiti
ayrı kalır. Veri eksikliği olan pariteler o tur atlanır. Tam tarama süresi
parite sayısına ve Binance gecikmesine bağlıdır; her parite için her mumu
kaçırmadan değerlendirme garantisi yoktur. Sonraki ölçekleme aşaması mum
önbelleği ve WebSocket kapanış akışıdır.

## Denetim raporu A1 — karar ve ayar izlenebilirliği (1 Aralık 2026)

Uygulandı: içerik hash'iyle ayar sürümleri, strateji/veri sürümü, karar zamanı,
mum başlangıç/kapanışı ve BTC kapanışı, girdi hash'i, puan/gerekçeler, işlem
kararı ve kullanılan kotasyon. Olumsuz değerlendirmeler de `decisions`
tablosunda tutulur. Giriş ve kapanış işlemleri ilk karar/ayar sürümüne bağlıdır;
kapanışta kullanılan ayar sürümü ayrıca kaydedilir. Eski işlemlere bilinmeyen
sürüm bilgisi geriye dönük uydurulmaz.

Karar kimliği strateji + sembol + kapanış + yön üzerinden üretilir. Ayar
değişmesi aynı mumun yeniden alımını mümkün kılmaz. Benzersiz DB anahtarı,
mevcut `processed` kontrolüne ek korumadır. Karar, olay, ayar sürümü ve hesap
aynı SQLite transaction'ında commit/rollback olur. UPDATE/DELETE tetikleyicileri
normal SQL üzerinden denetim kayıtlarının değiştirilmesini engeller; bu,
DB dosyasına yönetici erişimine karşı kriptografik değişmezlik değildir.

31 test geçti: yeniden başlatma, sürüm bağlantıları, kaybolan processed
işaretine rağmen tekrar alımı engelleme, olumsuz karar kaydı, atomik rollback
ve kayıt değiştirme/silme engeli dahil.

Sınırlar: girdi hash'i ham mum arşivi değildir; tek başına geçmişi yeniden
oynatmaya yetmez. Küresel sıralama, WebSocket, geçmiş test ve gerçekleşmemiş
zararı içeren günlük risk henüz uygulanmadı. Tüm olumsuz kararları kalıcı
saklamak hacmi belirgin artırır (500 parite × 288 mum/gün = 144.000 kayıt/gün;
gerçek boyut ölçülmelidir). Diskte 100 MiB altına inildiğinde yeni
`no_signal` kayıtları atlanır ve API sağlık durumunda
`negative_audit_enabled` false olur. Eski kayıtlar korunur. İşleme aday
sinyaller ve hesap hareketleri kaydedilmeye devam eder. Uzun vadeli arşivleme
henüz eklenmedi.
