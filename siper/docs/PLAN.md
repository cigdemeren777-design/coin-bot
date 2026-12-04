# SİPER: Araştırma ve Plan (Aşama 1)

> Çalışma adı **SİPER**. İstersen sonra değiştiririz.
> Tarih: 4 Aralık 2026. Sürümler bu tarihte npm'den kontrol edildi.

---

## 1. Kararlar (tek bakışta)

| Konu | Seçim | Kısa gerekçe |
|---|---|---|
| 3D motor | **Three.js r187**, varsayılan **WebGL2** | Bugün Android'de en hızlı ve en olgun yol. WebGPU ayarlarda "deneysel" seçenek olarak eklenecek (bkz. 2.2). |
| Dil ve paketleme | **TypeScript** + **Vite 8** | Hızlı geliştirme, küçük paketler, parça parça yükleme. |
| Sunucu | **Node.js 22** + **Colyseus 0.18** (Schema 5) | İstediğin sürüm. Odalar, eşleştirme ve durum eşitleme hazır geliyor. |
| Ağ kodu | Colyseus 0.18'in **yerleşik** araçları | `defineInput` + `setFixedTimestep` (30 Hz), istemci tahmini için `Predict.reconciler`, yumuşatma için `Predict` lerp (100 ms), gecikme telafisi için `allowRewindState` + `rewind.lastSeenBy()`. |
| Fizik ve çarpışma | **Kendi hafif kodumuz**: kapsül + kutu (AABB) + ışın | Aynı kod hem telefonda hem sunucuda çalışır, tahmin birebir tutar. Rapier'den çok daha hafif (bkz. 2.3). |
| Haritalar | **Kodla kurulan blok tabanlı haritalar** + Poly Haven CC0 eşyalar ve PBR dokular | Çarpışma kutularını haritanın kendisinden üretiyoruz, ayrı bir harita editörü gerekmiyor. |
| Barındırma | **Render**: statik site (oyun dosyaları, CDN) + web servisi (oyun sunucusu, **Frankfurt**) | GitHub ile giriş, kredi kartı yok, GitHub'a her gönderimde otomatik yayın. |
| Veritabanı (Aşama 6) | **Neon Postgres** (ücretsiz, Frankfurt) + `@colyseus/database` (Drizzle) | Render'ın ücretsiz diski kalıcı değil. Neon ücretsiz ve kartsız. |
| Uygulama kabuğu | **PWA** (manifest + service worker) | Ana ekrana eklenir, tam ekran ve yatay açılır. |

---

## 2. Karşılaştırmalar

### 2.1 Oyun sunucusu barındırma

| Seçenek | Fiyat | Artısı | Eksisi |
|---|---|---|---|
| **Render (ücretsiz)** ✅ | 0 TL, kart yok | GitHub ile giriş, Frankfurt bölgesi, WebSocket var, otomatik yayın, istemci için ücretsiz statik site + CDN | 0.1 CPU / 512 MB. 15 dk hiç trafik olmazsa uyur, uyanması yaklaşık 1 dk. Disk kalıcı değil. |
| Fly.io "Free plan" (Kasım 2026'da duyuruldu) | Ayda 5 $ kullanım hakkı, **kart şart** | Uyumayan makine, daha güçlü CPU | Kart gerekiyor, kurulumu biraz daha teknik |
| Render Starter | Ayda ~7 $ | Uyumaz, 0.5 CPU | Ücretli |
| Colyseus Cloud | Ayda 15 $'dan başlıyor | Colyseus için özel | Ücretsiz katman yok |
| Railway | Deneme 5 $, sonra ücretli | Uyumaz | Kalıcı ücretsiz değil |
| Koyeb | Şubat 2026'dan beri kart istiyor | Frankfurt | Kart şart, 1 saat boşta kalınca kapanıyor |

**Karar:** Render ücretsiz ile başlıyoruz.
- Sunucu uyuyorsa oyun ekranında "Sunucu uyanıyor…" ilerlemesi gösterilecek. İlk giren yaklaşık 1 dakika bekler, sonra herkes anında girer.
- 0.1 CPU dar bir kaynak. Sunucu kodunu buna göre hafif yazacağız: boş oda CPU harcamaz, çarpışma kodu basit kutulardan oluşur.
- Yetmezse tek tıkla **Render Starter**'a geçeriz. Kod ve ayarlar aynı kalır.
- Türkiye'den Frankfurt'a ping genelde 40–60 ms civarında. Gecikme telafisi sayesinde bu bir atış oyunu için rahat bir değer.

### 2.2 WebGPU mu, WebGL2 mi?
- Three.js'in `WebGPURenderer`'ı gelişiyor, ama 2026 forum raporları bir sorun gösteriyor: çok parçalı sahnelerde CPU tarafında yaklaşık 2 kat daha yavaş, ilk kare 5–10 kat daha geç geliyor.
- Bazı Android telefonlarda WebGL2, WebGPU'dan belirgin şekilde hızlı. WebGPU'nun WebGL'e geri düşme yolu da hâlâ "deneysel" durumda.
- **Karar:** Varsayılan **WebGL2** olacak. Özel shader yazmadan standart PBR malzemeler kullanacağız, böylece ileride WebGPU'yu ayarlardan açmak kolay olacak.

### 2.3 Rapier mi, kendi çarpışma kodumuz mu?
- Rapier güçlü bir fizik motoru. Ama telefona ~1.5 MB WASM ekliyor ve sunucuda CPU yiyor. 0.1 CPU'luk sunucuda bu önemli.
- Haritalarımız kutulardan oluşacak. Kapsül-kutu çarpışması ve ışın testi birkaç yüz satırlık, çok hızlı bir kod.
- **En önemlisi:** İstemci tahmininin titremeden çalışması için aynı hareket kodunun istemcide ve sunucuda birebir çalışması gerekiyor. Kendi kodumuzla bu garanti.
- Ragdoll ve el bombası sekmesi gibi görsel fizikler telefonda basit "verlet" fiziğiyle yapılacak.

### 2.4 İstemci dosyalarını nerede yayınlayalım?
- GitHub Pages bu depoda zaten coin paneli için kullanılıyor. Ayarlarını değiştirirsem panelin otomatik güncellemeleri bozulabilir.
- **Karar:** İstemci de **Render statik site** olarak yayınlanacak. Aynı hesap, aynı panel, CDN'li ve uyumuyor. Sayfa her zaman anında açılır, sadece oyun sunucusu uyanabilir.

---

## 3. Mimari

```
Telefon (Chrome / Safari, PWA)
  │
  ├── HTTPS (oyun dosyaları) ──▶ Render Statik Site (CDN, hiç uyumaz)
  │
  └── WebSocket (oyun verisi) ─▶ Render Web Servisi (Frankfurt)
                                   Colyseus 0.18
                                   • Lobi: sunucu listesi
                                   • Maç odaları: Sunucu 1..10 + özel odalar
                                       │
                                       └── (Aşama 6) Neon Postgres (Frankfurt)
                                                     hesaplar, XP, görevler
```

### Klasör yapısı (Aşama 2'de oluşacak)
```
siper/
  package.json        npm çalışma alanları (workspaces)
  shared/             İstemci ve sunucunun ORTAK kodu
    config/weapons.ts   silah değerleri (hasar, hız, sekme, menzil, şarjör): dengeleme buradan
    config/servers.ts   "10 sunucu" listesi (ad, harita, mod)
    maps/               harita tanımları (kutular, doğuş noktaları)
    sim/                hareket + çarpışma + ışın (paylaşılan, deterministik)
  server/             Colyseus sunucusu (odalar, hasar, skor, modlar)
  client/             Three.js oyunu (görüntü, ses, dokunmatik kontroller, menüler)
  tools/              asset dönüştürme betikleri (GLB, Meshopt, KTX2)
  docs/               bu plan ve notlar
  CREDITS.md          kullanılan her asset'in kaynağı ve lisansı
```

### Ağ tasarımı (yetkili sunucu)
- **Sunucu karar verir:** hareket sonucu, mermi, şarjör ve atış hızı, isabet, hasar, ölüm, puan, yeniden doğma. İstemci sadece "girdi" gönderir (ileri/yan, bakış açısı, ateş, zıpla…).
- **Sabit adım:** Sunucu saniyede 30 kez simülasyon yapar. İstemci her adım için bir girdi gönderir.
- **İstemci tahmini:** Kendi karakterin anında hareket eder. Sunucu cevabı gelince fark varsa yumuşakça düzeltilir.
- **Uzaktaki oyuncular:** 100 ms geriden, iki görüntü arası yumuşatılarak çizilir. Işınlanma (yeniden doğma) "snap" ile kesilir.
- **Gecikme telafisi:** Ateş edildiğinde sunucu hedefleri, ateş edenin ekranında gördüğü konuma geri sarar (en fazla 500 ms) ve kafa/gövde kapsüllerine ışın atar.
- **Hile zorlaştırma:** Girdiler sunucuda sınırlanır (`sanitize`). Atış hızı ve şarjör sunucuda tutulur. Hız hilesi imkânsız, çünkü konumu sunucu hesaplıyor.

### "10 sunucu" sistemi
- `shared/config/servers.ts` içinde 10 kayıt var. Örnek: `Sunucu 1 – İstanbul Depo – Takım Maçı`.
- Her sunucu ayrı bir Colyseus odasıdır. Biri katılınca oda açılır, son kişi çıkınca kapanır ve sıfırlanır. Boş oda CPU harcamaz ama listede her zaman görünür.
- Lobi; oyuncu sayısını (6/10), haritayı ve modu canlı gösterir. Ping'i telefon kendisi ölçer.
- **Özel Oda:** 5 haneli kod üretilir (ör. `K7Q2P`). "Linki paylaş" butonu, telefonun paylaşma menüsünü açar (`?oda=K7Q2P`).
- **Büyütme:** Colyseus'un Redis sürücüsüyle birden fazla sunucu sürecine geçilebilir. Odaların tasarımı buna uygun olacak.

---

## 4. Grafik ve performans bütçesi (orta seviye Android hedefi)

| Kalem | Düşük | Orta | Yüksek |
|---|---|---|---|
| Çözünürlük ölçeği | 0.6× | 0.8× | 1.0× (en fazla 2× piksel yoğunluğu) |
| Gölge | yok (pişmiş AO) | 1024 px, tek güneş | 2048 px |
| Doku boyutu | 512 px | 1K | 2K |
| Efekt parçacığı | az | orta | çok |
| Hedef FPS | 30+ | 60 | 60 |

- **Otomatik kalite:** İlk 5 saniye FPS ölçülür, kalite seviyesi seçilir. Oyun sırasında FPS düşerse çözünürlük kendiliğinden azaltılır (dinamik çözünürlük).
- **Hedefler:** Ekranda en fazla ~150 çizim çağrısı. Tekrar eden eşyalar `InstancedMesh` ile, karakterlerde LOD (uzaktakiler sade model).
- **Asset hattı:** `gltf-transform` ile GLB'ye çevirme, Meshopt sıkıştırma, sadeleştirme ve dokuları **KTX2**'ye (Basis) çevirme. Telefonda GPU belleği az kullanılır, hızlı yüklenir.
- **Yükleme:** Önce menü ve ilk harita yüklenir, kalan silah ve haritalar arka planda gelir. İlerleme çubuğu olacak.

---

## 5. Asset kaynakları (indirirken lisanslar tek tek kontrol edilecek)

| İhtiyaç | Aday kaynak | Lisans | Not |
|---|---|---|---|
| Tabanca, keskin nişancı tüfeği, el bombası | Poly Haven `service_pistol` (27k üçgen), `bolt_action_rifle_7_62` (20k), `stick_grenade` (6k) | CC0 | Çok gerçekçi. Telefon için sadeleştirilecek. |
| Diğer silahlar (taarruz tüfeği, SMG, pompalı…) | itch.io "Free CC0 Guns & Explosives Pack" (3dmodelscc0, 19 model) | CC0 | 154 MB arşiv. İndirip seçeceğiz. |
| Silah + el (FPS) | OpenGameArt "Low Poly FPS Rifle and Hands" (Robin Lamb), "Animated FPS Hand" | CC0 | glTF ve atış animasyonu var. |
| Yedek | itch.io "Free Classic Weapons Pack" (Stein Games) | **Belirsiz** | Sayfada CC0 yazdığını doğrulayamadım. Doğrulanmazsa kullanılmayacak. |
| Karakterler + animasyonlar | Quaternius "Universal Base Characters" + "Universal Animation Library" 1 ve 2 (250+ animasyon, tek iskelet) | CC0 | Koşma, yürüme, eğilme, zıplama, ölüm… GLB formatında. |
| Dokular ve gökyüzü | Poly Haven (beton, tuğla, metal, tahta, kum, HDRI), ambientCG | CC0 | API ile otomatik iniyor. |
| Harita eşyaları | Poly Haven: ahşap/askerî sandık, varil, beton bariyer, lastik, bidon, kepenk, tel çit, cephe parçaları, sokak lambası… | CC0 | 500+ model mevcut. |
| Sesler | OpenGameArt CC0 silah ve çarpma sesleri, Kenney CC0 paketleri (itch/OGA üzerinden) | CC0 | Eksik sesler WebAudio ile üretilecek. Freesound için hesap gerekiyor, gerekirse sonra. |
| **Kullanılmayacak:** Mixamo | – | Adobe hesabı şart, ham dosyalar dağıtılamaz | Yerine Quaternius CC0 kullanıyoruz. |

Bu bulut makinesinin internet izinleri, bu proje için açılan **"coin-bot" ortamında** Poly Haven, OpenGameArt, ambientCG ve itch.io'ya açıldı. Kenney sitesi otomatik indirmeyi reddediyor, onun paketlerini itch.io veya OpenGameArt üzerinden alacağız.

---

## 6. Telefon gerçekleri (dürüst notlar)

- **iPhone + Safari tam ekran:** iPhone'da tarayıcıdan gerçek tam ekran mümkün değil (Apple sadece videolara izin veriyor). Çözüm: "Ana Ekrana Ekle" ile açılan PWA, tam ekrana yakın açılır. Oyun ilk girişte bunu adım adım gösterecek.
- **Yatay mod kilidi:** Android PWA'da manifest ile yatay açılır. iPhone kilidi her zaman uygulamıyor, telefon dik tutulursa "Telefonu yan çevir" ekranı çıkacak.
- **Titreşim:** Android Chrome'da çalışır. iPhone Safari standart titreşim API'sini desteklemiyor. iPhone'da titreşim olmayabilir.
- **Gerçekçilik:** Telefonda "orta poligonlu gerçekçi" görünüm hedefliyoruz. PBR, gölgeler ve gerçek fotoğraf tabanlı dokular olacak, ama konsol kalitesi değil.

---

## 7. Aşama planı

| Aşama | Teslim | Testler |
|---|---|---|
| **2. Prototip** | Tek harita (Depo), tek silah (taarruz tüfeği), dokunmatik kontroller (joystick, bakış, ateş, zıpla), bilgisayarda klavye-fare. 2+ kişi aynı odada birbirini görüp vurabilir. Can, ölüm, yeniden doğma. **Yayında test linki.** | Ortak kod için birim testleri, Colyseus oda testi (`@colyseus/testing`), 3 sahte oyuncuyla bağlantı testi, Playwright ile telefon boyutunda ekran görüntüsü |
| 3. Sunucular | 10 sunuculu liste (oyuncu sayısı, ping), özel oda kodu, link paylaşma | Lobi testleri, çok istemcili katılma/ayrılma |
| 4. "His" | Gerçek silah ve el modelleri, sallanma, nişan alma, şarjör ve silah değiştirme animasyonları, namlu alevi, sekme deseni, kovan, isabet işareti, mermi izi, kurşun deliği, malzemeye göre parçacık ve ses, karakter animasyonları, 3D ses | Görsel kontrol (ekran görüntüsü), FPS ölçümü |
| 5. İçerik | 6 silah + bıçak (hızlı/güçlü, arkadan tek atış), el bombası/sis/flaş, 4 mod (Takım, FFA, Silah Oyunu, Bıçak), 3 harita (Depo, Şehir, Çöl Üssü) | Mod kuralları için sunucu testleri |
| 6. İlerleme | Hesap (kullanıcı adı + şifre veya misafir), XP/seviye, silah ustalığı, günlük/haftalık görevler, seri öldürme, maç sonu ekranı, profil, arkadaş tablosu, kozmetikler. **Para yok, kutu yok.** | Veritabanı testleri |
| 7. Performans | Kalite seviyeleri, otomatik ayar, dinamik çözünürlük, LOD, instancing, KTX2 | Farklı telefon profilleriyle Playwright ölçümleri |
| 8. Cila | Eğitim (ilk giriş), menü cilası, Türkçe/İngilizce, hata düzeltmeleri | Uçtan uca testler |

### Senden istenecekler (hepsi ücretsiz)
1. **Aşama 2'de:** Render'a GitHub hesabınla giriş yapıp depoyu bağlamak (yaklaşık 5 dk). Tıklanacak yerleri o aşamada tek tek yazacağım.
2. **Aşama 6'da:** Neon'a GitHub ile üye olup veritabanı adresini Render'a yapıştırmak (yaklaşık 5 dk).

---

## 8. Kaynaklar (araştırmada kullanılanlar)
- Colyseus 0.18 duyurusu: https://colyseus.io/blog/colyseus-018-is-here/
- Colyseus 0.18 tahmin ve gecikme telafisi rehberi: `PREDICTION.md`, github.com/colyseus/colyseus
- Colyseus geçiş notları: https://docs.colyseus.io/migrating/0.18
- Render ücretsiz katman: https://render.com/docs/free
- Fly.io ücretsiz plan duyurusu: https://fly.io/changelog/introducing-the-free-plan.md
- Colyseus Cloud fiyat: https://colyseus.io/pricing
- Neon ücretsiz plan: https://neon.com/docs/introduction/plans
- Three.js WebGPURenderer: https://threejs.org/manual/en/webgpurenderer
- WebGPU performans konusu (forum): https://discourse.threejs.org/t/webgpurenderer-2x-slower-cpu-and-5-10x-slower-first-frame-than-webglrenderer-on-many-mesh-scenes-r183-same-on-both-backends/91904
- iOS PWA uyumluluğu: https://firt.dev/notes/pwa-ios/
- Poly Haven API: https://api.polyhaven.com
- Quaternius Universal Animation Library: https://quaternius.com/packs/universalanimationlibrary.html
- Free CC0 Guns & Explosives Pack: https://3dmodelscc0.itch.io/free-cc0-guns-explosives-pack
- Low Poly FPS Rifle and Hands: https://opengameart.org/content/low-poly-fps-rifle-and-hands
