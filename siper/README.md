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
- **Telefon:** Sol başparmak = hareket (dokunduğun yerde joystick çıkar), sağ taraf = sürükleyerek bakış.
  Kırmızı büyük buton ateş eder (basılıyken sürükleyerek nişan düzeltebilirsin), solda ikinci ateş butonu var.
  Nişangah butonu = nişan alma (ADS), oklar = zıpla / eğil, dönen ok = şarjör.
- **Silahlar:** Menüde (veya ölünce) ana silahını seç: Taarruz Tüfeği, Hafif Makineli, Pompalı, Keskin Nişancı.
  Herkeste ayrıca tabanca, bıçak ve 2 el bombası var. Değiştir düğmesi (⇄) sırayla ana silah → tabanca → bıçak.
  Bıçaktayken: ateş = bıçakla vur (arkadan tek vuruş), nişan düğmesi = bıçak fırlat (6 sn'de bir),
  şarjör düğmesi = bıçak gösterisi. Keskin nişancıda nişan = dürbün.
- **Zırh yeleği:** Haritadaki mavi halkalı yeleklerin üstünden geç: +50 zırh (hasar önce zırhtan düşer). 25 sn sonra yeniden çıkar.
- **Seri ödülü:** Ölmeden 5 kişiyi vurursan 20 sn radar: tüm rakipler mini haritada görünür.
- **Can:** 5 saniye hasar almazsan can saniyede 12 dolmaya başlar.
- **Ayarlar:** Keskinlik (görüntü netliği) "Otomatik" ya da %50–100; yüksek değer daha net ama telefonu daha çok yorar. Adın telefonda saklanır (Safari'nin "Özel" modunda saklanamaz).
- **Bilgisayar:** WASD hareket, fare bakış (ekrana tıkla), sol tık ateş, sağ tık nişan (bıçakta fırlat), Boşluk zıpla,
  C / Ctrl eğil, R şarjör, Q sıradaki silah, 1/2/3 silah seç, G el bombası, Tab skor tablosu, Esc menü.

## Klasörler
| Klasör | İçerik |
|---|---|
| `shared/` | Sunucu ve istemcinin ortak kodu: hareket/çarpışma simülasyonu, silah ayarları (`weapons.ts`), harita, ağ şemaları |
| `server/` | Colyseus oyun sunucusu (hasar, isabet, ölüm kararlarını verir) + testler + test botları |
| `client/` | Three.js istemcisi: 3D çizim, dokunmatik kontroller, HUD, menüler, PWA |
| `tools/` | Doku indirme/küçültme betiği |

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
