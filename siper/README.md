# SİPER

Telefon tarayıcısında oynanan, çok oyunculu, gerçekçi görünümlü 3D FPS (birinci şahıs atış) oyunu.

- **Plan ve araştırma:** [docs/PLAN.md](docs/PLAN.md)
- **Asset lisansları:** [CREDITS.md](CREDITS.md)

## Durum
- [x] Aşama 1: Araştırma ve plan
- [x] Aşama 2: Prototip (tek harita, tek silah, telefon kontrolleri, çok oyunculu)
- [x] Aşama 3: 10 sunuculu liste, özel oda
- [x] Paket A: 3 arena (Depo, Şehir, Çöl), Sunucu 1–10, can yenilenmesi, keskinlik ayarı, kalıcı ad
- [x] Paket C: 5 silah + bıçak, el bombası, bıçak fırlatma, arkadan bıçak, zırh yeleği, 5'li seri radarı
- [x] Paket B: özel oda ayarları (arena önizlemesi, gündüz/gece, 5/10/15 dk, 20/30/50 öldürme, 2–12 kişi, şifre), oda sahibi oyuncu atar, rövanş, maç sonu madalyaları
- [x] Paket D: animasyonlu karakter (CC0), forma/ten rengi, yağmur ve kum fırtınası, kırılan cam, patlayan varil, otomatik kapı, el merdiveni ve rampalar, yeni efekt/sesler
- [x] Paket E: düğme düzeni düzenleyici, nişan hassasiyeti, otomatik ateş, sol el modu, ayrı efekt/müzik sesi, menü müziği, oyunda "Davet et" düğmesi, sunucu sürüm kontrolü
- [x] Paket F: hazır mesajlar (8 mesaj, iki dilde), sesli konuşma (bas-konuş varsayılan, açık mikrofon seçeneği)
- [x] Paket G: oyun modları (Herkes Tek, Takım Maçı, Silah Oyunu, Sadece Bıçak), nişan yardımı
- [x] Paket H: yeni bıçak animasyonları (3'lü kombo, saplama, 3 çeşit inceleme, fırlatma), daha az takılma (ön ısıtma, ~%20 daha az çizim çağrısı)
- [x] Paket I: sis bombası (16 sn görüşü kesen duman) ve flaş bombası (göz kamaştırma + kulak çınlaması)
- [x] Paket J: gerçekçi ölüm (vurulduğu yönden uzağa düşme, savrulma, kafadan vuruşta anında yığılma, elden düşen silah, ölüm kamerası)
- [x] Paket K: bomba kurma/imha modu (rauntlu, A/B noktaları, kurma 3,2 sn, imha 5 sn, 40 sn sayaç, ölünce arkadaşı izleme)
- [x] Paket L: gerçekçi silah modelleri (profilden kesilmiş parçalar, dokular, eldivenli eller; uzaktaki oyuncularda da)
- [x] Paket M: İstanbul Depo büyüdü (88×64 m → 108×80 m alan): ambara 2. kat (asma kattan merdivenle, korkuluklu, pencereli), tren hattı ve vagonlar, el merdivenli su kulesi, iki katlı ofis, yakıt tankları ve jeneratör odası, güney yükleme sundurması
- [x] Paket N: ilerleme sistemi (XP ve 50 seviye, her gün 3 günlük görev, istatistikler, Profil ekranı, seviyeyle açılan 7 silah kaplaması; diğer oyuncular da görür). Telefonda saklanır, hesap gerekmez, yalnız görünüş ödülü
- [x] Ayarlar: FPS sınırı 60 / 90 / 120 (ekranın ölçülen yenileme hızı altında yazılır; ekran sınırı aşılamaz)
- [ ] Aşama 4: Gerçekçi asset'ler, animasyonlar, efektler, sesler
- [ ] Aşama 5: Tüm silahlar, bombalar, modlar, haritalar
- [ ] Aşama 6: İlerleme sistemi, hesaplar, görevler
- [ ] Aşama 7: Performans
- [ ] Aşama 8: Son cila

## Teknoloji
Three.js (WebGL2) · TypeScript · Vite · Node.js 22 · Colyseus 0.18 · Render (Frankfurt)

## Nasıl oynanır
- **Hızlı oyna:** OYNA'ya dokun; en kalabalık (dolu olmayan) sunucuya girersin.
- **Sunucular:** Sunucu 1–10; her birinde arena (İstanbul Depo, Şehir Meydanı, Çöl Kalesi), mod, oyuncu sayısı ve ping yazar. Birine dokunup girersin.
  Boş sunucuya ilk giren için yeni maç açılır; son oyuncu çıkınca sunucu sıfırlanır. Odada en fazla 12 kişi.
- **Özel oda:** "Özel Oda" ekranında arenayı seç, "ODA KUR" 5 haneli bir kod verir. Özel odada arkadaşların adı yeşil görünür. Oyunda sağ üstteki menü butonundan
  "Davet linkini paylaş" ile linki WhatsApp vb. ile gönder. Linke tıklayan arkadaş doğrudan katılma ekranına gelir;
  istersen kodu elle de yazabilir. Özel odalar sunucu listesinde görünmez.
  Odayı kurarken seçilenler: arena (resimli), gündüz/gece, maç süresi (5/10/15 dk), öldürme hedefi (20/30/50),
  kişi sınırı (2–12) ve isteğe bağlı şifre. Şifreli odaya katılan arkadaşa şifre kutusu çıkar.
  Odayı kuran "oda sahibi"dir: menüdeki oyuncu listesinden birini "At" ile çıkarabilir (atılan aynı maça geri dönemez,
  yeni bir girişle katılabilir); oda sahibi çıkarsa sahiplik sıradaki oyuncuya geçer.
  Maç bitince madalyalar dağıtılır (Maçın Yıldızı, Keskin Göz, Durdurulamaz, Bombacı, Bıçak Ustası, Yıkım Makinesi,
  Hayatta Kalan); oda sahibi "RÖVANŞ" ile yeni maçı hemen başlatır (basmazsa 60 sn sonra kendiliğinden başlar).
- **İlerleme (Profil):** Öldürme 100 XP (kafadan +25, bıçakla +50, bombayla +25, 3'lü seriden sonra +25),
  bomba kurma 150, imha 200, maçı bitirmek 200, kazanmak 300, madalya başına 150 XP. Her gün 3 yeni görev
  (ör. "8 kafadan vuruş"), tamamlayınca 350–450 XP. Seviyeler 1–50. Silah kaplamaları: Orman (Sv 3), Çöl (6),
  Kent (10), Kaplan (15), Dijital (20), Altın (30), Kızıl (10 görev). Kaplama Profil ekranından seçilir ve
  maçtaki herkes görür. İlerleme bu tarayıcıda saklanır (hesap yok); tarayıcı verisi silinirse sıfırlanır.
- **Telefon:** Sol başparmak = hareket (dokunduğun yerde joystick çıkar), sağ taraf = sürükleyerek bakış.
  Kırmızı büyük buton ateş eder (basılıyken sürükleyerek nişan düzeltebilirsin), solda ikinci ateş butonu var.
  Nişangah butonu = nişan alma (ADS), oklar = zıpla / eğil, dönen ok = şarjör.
- **Modlar:** Sunucu listesinde her sunucunun modu yazar; özel odada "Mod" seçilir.
  - *Herkes Tek:* herkes herkese karşı, öldürme hedefine ilk ulaşan kazanır.
  - *Takım Maçı:* Mavi ve Kırmızı takım (en fazla 5'e 5). Formalar takım renginde, takım arkadaşlarının adı yeşil ve
    mini haritada mavi nokta. Takım arkadaşına hasar yok (mermi içinden geçer). Takımların öldürmeleri toplanır.
  - *Silah Oyunu:* her öldürmede sıradaki silah: tüfek → makineli → pompalı → keskin nişancı → tabanca → bıçak.
    Bıçakla öldüren maçı kazanır. Silah seçimi ve el bombası yok.
  - *Sadece Bıçak:* herkes yalnız bıçakla; nişan düğmesi bıçak fırlatır.
  - *Bomba:* rauntlu takım modu (aşağıya bakın).
  Açık sunucular: 1, 3, 5, 10 Herkes Tek · 2, 6 Takım Maçı · 4, 9 Bomba · 7 Silah Oyunu · 8 Sadece Bıçak.
- **Bomba modu:** Bir takım saldırır, diğeri savunur; 4. rauntun ardından taraflar değişir, 5 raunt alan kazanır.
  Her raunt 4 sn hazırlıkla başlar (kıpırdanamaz, ateş edilmez), sonra 1:40 süre. Ölen raunt bitene kadar geri gelmez;
  2,5 sn sonra canlı bir takım arkadaşının gözünden izler (ateşe dokununca sıradakine geçer). Can kendiliğinden dolmaz.
  Saldıranlardan birinde bomba olur ("Bomba sende"). Haritadaki turuncu halkalı A veya B noktasına girince ateş
  düğmesinin solunda "KUR" düğmesi çıkar: 3,2 sn basılı tut (bu sırada yürüyemez, ateş edemezsin). Bombacı ölürse
  bomba yere düşer, saldıran bir arkadaş üstünden geçip alır. Kurulan bomba 40 sn sonra patlar (yakındaki herkes ölür);
  bip sesi giderek hızlanır. Savunan bombanın yanına gidip "İMHA" düğmesini 5 sn basılı tutarak söker.
  Raunt kazanma: rakibin hepsini öldürmek, bombayı patlatmak (saldıran) ya da sökmek veya süreyi bitirmek (savunan).
  Mini haritada A/B noktaları ve (saldıranlara her zaman, savunanlara kurulunca) bomba görünür.
  Bilgisayarda E basılı = kur / imha et.
- **Nişan yardımı (telefonda):** nişangah bir rakibe yakınken bakış biraz yavaşlar ve nişangah rakibe hafifçe çekilir
  (yalnız sen bakarken/yürürken; duvar arkasındakine yardım etmez). Ayarlardan kapatılabilir.
- **Silahlar:** Menüde (veya ölünce) ana silahını seç: Taarruz Tüfeği, Hafif Makineli, Pompalı, Keskin Nişancı.
  Herkeste ayrıca tabanca, bıçak ve 2 el bombası var. Değiştir düğmesi (⇄) sırayla ana silah → tabanca → bıçak.
  Bıçaktayken: ateş = bıçakla vur (arkadan tek vuruş), nişan düğmesi = bıçak fırlat (6 sn'de bir),
  şarjör düğmesi = bıçak gösterisi. Keskin nişancıda nişan = dürbün.
- **Zırh yeleği:** Haritadaki mavi halkalı yeleklerin üstünden geç: +50 zırh (hasar önce zırhtan düşer). 25 sn sonra yeniden çıkar.
- **Seri ödülü:** Ölmeden 5 kişiyi vurursan 20 sn radar: tüm rakipler mini haritada görünür.
- **Karakter:** Menüdeki "Karakter" düğmesiyle forma rengini (8 renk) ve ten rengini (3) seç; dönen önizlemede görürsün.
  Diğer oyuncular seni bu renklerle görür. Karakterler yürür, koşar, zıplar, eğilir, yukarı/aşağı bakar ve silahı iki eliyle tutar.
- **Hava:** Özel odada "Hava": Açık / Yağmur / Kum (fırtınası). Yağmur ve kum görüşü kısaltır, kendi sesi vardır.
  Sunucu 5 ve 7 yağmurlu, Sunucu 6 kum fırtınalı (listede yazar).
- **Haritadaki eşyalar:** Camlar vurulunca kırılır (kırılan camdan geçilir, ateş edilir). Kırmızı variller vurulunca/patlamada
  infilak eder (el bombası gibi hasar, yakındaki variller zincirleme patlar; 40 sn sonra yerine yenisi gelir).
  Kapılar yaklaşınca kendiliğinden açılır, kimse kalmayınca kapanır. El merdivenine doğru ileri bas = tırman,
  aşağı bakıp ileri bas veya geri bas = in. Rampalardan yürüyerek çıkılır.
- **Sis ve flaş bombası:** Her doğuşta 2 el bombası, 1 sis, 1 flaş (Silah Oyunu ve Sadece Bıçak modunda bomba yok).
  Bomba düğmesinin yanındaki küçük ⇄ düğmesi türü değiştirir (Bomba → Sis → Flaş); düğmede seçili türün resmi, adı ve
  sayısı yazar. Biten türden sonra elde kalan türe kendiliğinden geçilir.
  Sis: düştüğü yerde ~16 sn duran büyük bir duman bulutu; içinden de, arkasından da görülmez (mermi geçer).
  Dumanın arkasındaki rakibin adı görünmez, nişan yardımı ve otomatik ateş çalışmaz. İçine girersen ekran grileşir.
  Flaş: patladığında ona bakan herkesin ekranı beyazlaşır (en çok ~3,5 sn), kulak çınlar, sesler boğuklaşır.
  Yakınsa ve doğrudan bakıyorsan daha uzun sürer; arkanı dönersen az etkiler; duvar arkasındakini etkilemez.
  Takım arkadaşını ve atanı da etkiler. Bilgisayarda G seçili bombayı atar, B türünü değiştirir.
- **Ölüm:** Vurulan asker, vurulduğu yönün tersine düşer ve darbeyle biraz geriye savrulur. Kafadan vurulan anında yığılır
  (başı geriye savrulur); pompalı ve keskin nişancı daha çok iter; el bombası/varil patlaması havaya kaldırıp savurur.
  Arkası duvarsa duvarın içine değil boş yana düşer. Elindeki silah yere düşer, seker ve birkaç saniye yerde kalır.
  Kendin ölünce bakışın yere düşer, başın yana yatar ve kamera yavaşça seni vurana döner.
- **Silah görünümü:** Silahlar dışarıdan model dosyası kullanılmadan kodla çizilir; gerçek silah türlerinin çizgilerini
  izler ama hiçbir markanın modelini, logosunu ya da yazısını taşımaz. Parçalar yandan görünüşten kesilir, kenarları
  yuvarlatılır; ray dişleri, el koruyucu yuvaları, kovan penceresi, tetik korkuluğu, kumlamalı kabza, ahşap damarı,
  dürbün kuleleri gibi ayrıntılar vardır. Tüfekte kırmızı noktalı tüp nişangah, hafif makinelide pencereli nişangah,
  tabancada yeşil noktalı gez-arpacık, pompalıda boncuk arpacık. Eller eldivenli: parmaklar kabzayı sarar, işaret parmağı
  tetikte, sol el el koruyucuyu alttan kavrar. Diğer oyuncuların elinde aynı silahların hafifletilmiş hâli görünür.
- **Bıçak:** Art arda vuruşlar sağa/sola savurur, 3. hızlı vuruş öne saplamadır. Şarjör (R) düğmesi bıçağı inceletir
  (her basışta başka hareket: çevirme, havaya atıp tutma, ağzına bakma). Fırlatınca yenisi elinde belirir.
- **Akıcılık:** Harita yüklenirken tüm efektler, silahlar ve karakterler önceden hazırlanır; ilk el bombasında, ilk silah
  değiştirmede veya ilk rakip görüldüğünde takılma olmaz. Silah parçaları ve harita gölgesi birleştirilerek ekran kartına
  giden iş azaltıldı; ekranda görünmeyen karakterlerin animasyonu daha seyrek hesaplanır. Görüntü kalitesi değişmedi.
- **Can:** 5 saniye hasar almazsan can saniyede 12 dolmaya başlar.
- **Kontrol ayarları:** Ayarlar → "Düğme düzenini değiştir": düğmeleri parmakla sürükle, seçili düğmeyi kaydırıcıyla büyüt/küçült,
  "Kaydet" (Sıfırla = varsayılan yerler). "Sol el modu" joystick'i sağa alır, düğmeleri aynalar. "Nişan alırken hassasiyet"
  nişan modundaki bakış hızını ayrıca ayarlar. "Otomatik ateş" açıksa nişangah görünen bir rakibin üstündeyken silah kendiliğinden ateş eder.
  Efekt sesi ve müzik sesi ayrı ayarlanır (müzik menüde çalar).
- **Hazır mesajlar:** Üstteki balon düğmesi 8 hazır mesajlık menüyü açar ("Düşman burada!", "Yardım et!", "Güzel atış!"...).
  Mesaj herkesin ekranında gönderenin adıyla, herkesin kendi dilinde görünür. Art arda en fazla 1,5 sn'de bir mesaj.
- **Sesli konuşma:** Varsayılan "Bas-konuş": ateş düğmesinin üstündeki mikrofon düğmesini basılı tuttuğun sürece arkadaşların
  seni duyar. Ayarlar → "Sesli konuşma": Açık mikrofon (sürekli açık; düğmeye dokununca susturur) veya Kapalı.
  "Arkadaşların sesi" kaydırıcısı gelen sesin düzeyini ayarlar. Kim konuşuyorsa adı mini haritanın yanında yeşil ışıkla görünür.
  Mikrofon izni ilk konuşmak istediğinde sorulur; izin vermezsen arkadaşlarını yine duyarsın.
  Ses sunucudan geçmez, telefonlar arasında doğrudan gider (WebRTC). Bazı mobil ağlarda (özellikle 4G/5G) doğrudan bağlantı
  kurulamayabilir; o zaman bir TURN aktarıcısı gerekir (aşağıya bakın).
- **Davet:** Özel odada sağ üstteki menü (ayarlar) düğmesi → "Davet linkini paylaş": linki telefonun paylaş menüsüyle gönderir (yoksa panoya kopyalar).
- **Ayarlar:** Keskinlik (görüntü netliği) "Otomatik" ya da %50–100; yüksek değer daha net ama telefonu daha çok yorar. Adın telefonda saklanır (Safari'nin "Özel" modunda saklanamaz).
- **Bilgisayar:** WASD hareket, fare bakış (ekrana tıkla), sol tık ateş, sağ tık nişan (bıçakta fırlat), Boşluk zıpla,
  C / Ctrl eğil, R şarjör, Q sıradaki silah, 1/2/3 silah seç, G bomba at, B bomba türü, E bomba kur/imha (basılı tut), Tab skor tablosu, Esc menü,
  T hazır mesajlar (açıkken 1–8 seçer), V bas-konuş.

## Klasörler
| Klasör | İçerik |
|---|---|
| `shared/` | Sunucu ve istemcinin ortak kodu: hareket/çarpışma simülasyonu, silah ayarları (`weapons.ts`), harita, ağ şemaları |
| `server/` | Colyseus oyun sunucusu (hasar, isabet, ölüm kararlarını verir) + testler + test botları |
| `client/` | Three.js istemcisi: 3D çizim, dokunmatik kontroller, HUD, menüler, PWA |
| `tools/` | Doku indirme/küçültme betiği, karakter modeli dönüştürücü (FBX → GLB) |

## Geliştirme (bilgisayarda)
```bash
cd siper
npm install
npm run dev:server          # oyun sunucusu  → ws://localhost:2567
npm run dev:client          # oyun sayfası   → http://localhost:5173 (telefondan aynı Wi-Fi ile de açılır)
npm test                    # simülasyon ve sunucu testleri
npm run bots -w server -- ws://localhost:2567 4 60   # 4 sahte oyuncu, 60 sn (SERVER_ID=3 ile 3 numaralı sunucuya)
```
Yayın: depo kökündeki `render.yaml` (Render Blueprint). Bu dala her push'ta Render otomatik yeniden yayınlar.
Test için başka sunucuya bağlanma: oyun adresinin sonuna `?server=https://sunucu-adresi` eklenir.

Sunucusuz görüntü testi (kamera modu): `?map=depo&cam=x,y,z,yön,eğim` haritayı o noktadan çizer. Ek parametreler:
`night=1` gece, `weather=1|2` yağmur/kum, `props=0110…` eşya durumları (1 = kapı açık / cam kırık / varil patlamış),
`dolls=1` kameranın önüne farklı duruşlarda test karakterleri koyar, `view=x,y,z,yön,eğim` kamerayı ayrıca konumlar.

## Sesli konuşma için TURN aktarıcısı (isteğe bağlı)
Sesli konuşma önce doğrudan bağlantı dener (Google'ın herkese açık STUN sunucusuyla). Mobil veride bu bazen başarısız olur;
çözüm bir TURN aktarıcısıdır (ücretsiz katmanı olan servisler: ör. Metered "Open Relay", Cloudflare Calls TURN; ya da kendi coturn sunucunuz).
TURN bilgileri **koda yazılmaz**; Render'da `siper-oyun-sunucu` → Environment bölümüne ortam değişkeni olarak eklenir:
- `TURN_URL` — bir veya virgülle ayrılmış birkaç adres, ör. `turn:turn.ornek.com:3478,turns:turn.ornek.com:5349`
- `TURN_USERNAME` — kullanıcı adı
- `TURN_CREDENTIAL` — şifre

Sunucu bunları oyunculara bağlantı sırasında iletir. Değişkenleri ekledikten sonra sunucuyu yeniden yayınlayın (Manual Deploy).
