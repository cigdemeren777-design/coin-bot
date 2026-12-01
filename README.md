# CoinBot — sunucuda çalışan sanal işlem sürümü

Binance'in herkese açık spot verisini izleyen, 5 dakikalık mumlarla sinyal üreten
ve SQLite'ta sanal hesap tutan Python 3.11+ uygulaması. Ek Python paketi gerekmez.
Linux/macOS desteklenir (tek motor kilidi `fcntl` kullanır).
**Gerçek emir gönderimi bu sürümde yoktur. Binance API anahtarı eklemeyin.**

## Yerel çalıştırma

```sh
python -m coinbot.service
```

Panel: `http://127.0.0.1:3000`. Tarayıcı kapansa da Python süreci çalıştığı sürece
motor devam eder. Bilgisayar kapanırsa motor durur. 24 saat kullanım için sürekli
açık sunucu gerekir. GitHub Pages yalnızca statik dosya sunar; bu motoru çalıştıramaz.

Ortam değişkenlerinin örnekleri `.env.example` içindedir. Yerel Python komutu `.env`
dosyasını otomatik okumaz. Örneğin:

```sh
COINBOT_AUTO_BUY=false python -m coinbot.service
```

Bu ayar sinyalleri izler, yeni sanal alım yapmaz. Varsayılan sanal otomatik alım açıktır.
Sunucu çalışırken yeni alımları kalıcı duraklatmak / tekrar açmak:

```sh
python -m coinbot.service --pause on
python -m coinbot.service --pause off
```

Aynı `--db` dosyasını kullanın. Duraklatma açık pozisyonların stop/hedef/süre
çıkışlarını durdurmaz. `COINBOT_AUTO_BUY=false` ayarını açmak için süreci yeniden başlatın.

## Sunucuya hazırlık

```sh
cp .env.example .env
docker compose up -d --build
docker compose logs -f
```

Kalıcı veriler `coinbot-data` birimindedir. `docker compose down -v` verileri siler.
Yedek için SQLite online backup API kullanın veya motoru durdurup veritabanını kopyalayın.
Panel varsayılan olarak yalnızca sunucunun yerel adresine açılır. İnternete açılınca
değişiklik yapan istekler `COINBOT_ADMIN_TOKEN` ile korunur; bakiye, pozisyon ve sinyaller
ise adresi bilen herkes tarafından görüntülenebilir.

## Railway'de yayın

Depo kökündeki `railway.json` Dockerfile ile derlemeyi, tek kopya çalışmayı ve
`/healthz` sağlık kontrolünü tanımlar.

1. Railway'de **New Project → Deploy from GitHub repo** ile bu depoyu seçin.
   Servis ayarlarında (**Settings → Source**) yayınlanacak dalı seçin.
2. **Settings → Region**: Avrupa bölgesi seçin. Binance ABD IP'lerinden gelen
   istekleri engelleyebilir.
3. Servise sağ tıklayıp **Attach Volume** ile disk ekleyin, bağlama yolu: `/data`.
   Sanal hesap ve tüm işlem kayıtları bu diskte kalıcı tutulur.
4. **Variables** sekmesine ekleyin:
   - `COINBOT_ADMIN_TOKEN`: en az 16 karakter gizli anahtar
     (`python -c "import secrets;print(secrets.token_urlsafe(32))"`).
   - `RAILWAY_RUN_UID=0`: Railway diskleri root sahipliğinde bağlar; bu olmadan
     uygulama veritabanını açamaz ve çöker.
   - İsteğe bağlı: `.env.example` içindeki diğer `COINBOT_*` değişkenleri.
     `PORT` Railway tarafından verilir; elle eklemeyin.
5. **Settings → Networking → Generate Domain** ile `https://...up.railway.app`
   adresini alın. Panel bu adreste açılır; ilk ayar/alım/satışta anahtarı sorar.
6. Kontrol: `/healthz` 200 dönmeli, `/readyz` piyasa verisi gelince 200 olur.
   Loglarda `Cycle failed` sürekli tekrarlanıyorsa bölge veya ağ erişimini kontrol edin.

Diski olan serviste yeniden yayın sırasında eski kopya durdurulup yenisi başlatılır;
birkaç saniyelik kesinti olur. Açık pozisyonlar ve bakiye korunur.

## Davranış ve sınırlar

- Beş seçili USDT spot paritesi; `COINBOT_SYMBOLS` ile en fazla 20 seçilebilir.
  BTC filtresi için BTCUSDT her zaman okunur. TRY ve hacme göre dinamik seçim sonraki aşamadır.
- Ana sayfadaki EMA/RSI/MACD/hacim/kırılım puanlaması Python'a taşındı. Sinyal
  yalnızca kapanmış, kesintisiz ve güncel mumlardan üretilir. Eşik 75'tir; olasılık değildir.
- 1.000 sanal USDT; işlem başına 50; en fazla 3 açık işlem; UTC gününde kapanan net zarar
  30 USDT'ye ulaşınca yeni alım durur. Açık zarar bu limite dahil değildir.
- Stop: `max(1.5 × ATR14, fiyat × %0.8)`; hedef stop mesafesinin 1.8 katı;
  süre 240 dakika, satıştan sonra aynı paritede 30 dakika bekleme.
- Alış ask, satış bid üzerinden; her yönde %0.1 komisyon ve %0.05 ek kayma.
  %0.5 üstü spread ve 15 saniyeden eski fiyatla yeni işlem açılmaz.
- Fiyatlar yaklaşık 5 saniyede, mumlar 60 saniyede sorgulanır. API gecikmeleri ve
  hata beklemeleri bu süreleri uzatır. Bu yüksek frekanslı veya saniyelik bir sistem değildir.
- Hatalarda yeni alım durur; geçerli fiyatla mevcut pozisyon çıkışları devam eder.
  Veri kesintisinde stop/target uygulanamaz. Dönüşte geçmişteki stop fiyatından
  olmuş gibi işlem yazılmaz; ilk güncel bid kullanılır. Arada kaçan sinyaller geri oynatılmaz.
- Ağ hatalarında 10–120 saniye bekleme uygulanır. Borsa sınırlamaları ve bölgesel
  erişim koşulları çalıştırılacak sunucuda ayrıca doğrulanmalıdır.
- Mum bazında tüketim ve işlem kaydı aynı veritabanı işlemiyle kaydedilir.
  Yeniden başlatma aynı mumda çift alım üretmez; aynı hesaba ikinci motor başlatılamaz.
- Açık pozisyonlar ve tüm kapanan işlemler kalıcıdır. `/api/state` son 30 olayla
  hesap durumunu sunar; tüm denetim olayları SQLite'ta kalır.
- `/healthz`: HTTP süreci yaşıyor mu; `/readyz`: piyasa motoru sağlıklı ve güncel mi.
  Paneldeki ayar kaydetme, manuel sanal alım ve manuel satış `COINBOT_ADMIN_TOKEN`
  ister (en az 16 karakter, örn. `python -c "import secrets;print(secrets.token_urlsafe(32))"`).
  Değişken ayarlı değilse bu istekler reddedilir; otomatik motor yine çalışır. Panel
  anahtarı ilk değişiklikte sorar ve o cihazın tarayıcısında saklar.
- Tüm USDT evreni 12'lik gruplarla taranır. Alım sinyalleri tarama boyunca sıraya alınır;
  tarama bitince (ya da mum 4 dakikayı geçince) puana göre sıralanıp alım kararı verilir.
  Böylece işlem sınırı alfabetik sırayla değil en yüksek puanlı sinyallerle dolar.
  Mum penceresi (5 dk) dolan sıradaki sinyal "Sinyal süresi doldu" olarak kaydedilir.
- Coin kartları kâr/zararı USDT ve yüzde olarak, tahmini çıkış maliyetleri dahil gösterir.
  Günlük sonuç UTC günündeki kapanan işlemlerden; toplam sonuç açık işlemler dahil
  hesap değerinin başlangıç bakiyesinden farkıyla hesaplanır. Bayat fiyatla açık sonuç gösterilmez.
- Grafik bilgisi düğmesi Binance mumlarını, hacmi, EMA20/EMA50 ve RSI14 bilgisini açar.
  1dk, 5dk, 15dk, 1sa, 4sa, 1gün, 7gün ve 1ay seçilebilir.
  TradingView Lightweight Charts ile iki parmakla zoom, fare tekerleği, sürükleme,
  yakınlaştırma düğmeleri ve görünümü sıfırlama desteklenir. Son 500 mum yüklenir;
  yenilemeler kullanıcının seçtiği görünümü korur. Son mum kapanmamış olabilir.
  `/api/chart?symbol=BTCUSDT&interval=5m` yalnızca izlenen pariteleri destekler,
  sonuçları 30 saniye önbellekler. Grafik seçimi stratejinin zaman dilimini değiştirmez.
- `COINBOT_MODE=live` uygulamayı başlatmaz. Sadece değişkeni değiştirmek gerçek
  işlemleri açamaz; gerçek emir adaptörü mevcut değildir.

## Mevcut eski dosyalar

`index.html`, `paper_bot.py` ve saatlik GitHub Actions görevi eski bağımsız
simülatörlerdir. Yeni motor onların hesaplarını kullanmaz veya senkronize etmez.
Eski tarayıcıdaki paranın/geçmişin yeni panele aktarılması yapılmamıştır.
Ana GitHub Pages bağlantısı değiştirilmedi. Yeni panel Python servisi tarafından sunulur.

## Doğrulama

```sh
python -m unittest discover -s tests -v
```

Muhasebe, stop/hedef, tekrar başlatma, günlük limit, bayat veri, mum doğrulama ve
API testleri ağsız çalışır. Node.js varsa eski JavaScript Core ile Python stratejisinin
puan/sinyal/stop eşleşmesi de kontrol edilir. Bunlar kârlılık kanıtı değildir.
Canlı veri ve Docker yayını hedef sunucuda ayrıca doğrulanmalıdır.

Geliştirme sırası ve gerçek emir öncesi gereksinimler: [PLAN.md](PLAN.md).
