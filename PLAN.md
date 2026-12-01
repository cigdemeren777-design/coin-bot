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
