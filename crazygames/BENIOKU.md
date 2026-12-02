# Coin Yakala: CrazyGames gönderim paketi

Bu klasördeki dosyalar:

| Dosya | Ne işe yarar |
|---|---|
| `coin-yakala-crazygames.zip` | Yüklenecek oyun dosyası (HTML5). İçinde tek bir `index.html` var. |
| `kapak-yatay-1920x1080.png` | Yatay kapak (16:9) |
| `kapak-dikey-800x1200.png` | Dikey kapak (2:3) |
| `kapak-kare-800x800.png` | Kare kapak (1:1) |
| `video-yatay-1920x1080.mp4` | 30 saniyelik oynanış videosu (yatay) |
| `video-dikey-1080x1920.mp4` | 30 saniyelik oynanış videosu (dikey) |

Oyun varsayılan olarak İngilizce açılır. Oyuncu menüdeki 🌐 düğmesinden dili değiştirebilir: English, Deutsch, Español, Français, Italiano, Português, Русский, Türkçe. Seçim kaydedilir. Çeviriler `app/scripts/i18n-en.mjs` ve `app/scripts/i18n/*.txt` içinde.

Oyunun içinde şunlar hazır:

- CrazyGames reklamları:
  - ödüllü reklamlar: ücretsiz devam, 2 kat coin, ücretsiz çark
  - her 3 oyunda bir ara reklam
- Oyuncunun ilerlemesi CrazyGames hesabına kaydedilir.
- Reklam sırasında oyunun sesi kapanır.

Oyunu `oyun/kaynak.html` içinde düzenle, sonra yeniden üret: `cd app && npm run build:game`

## Gönderim adımları

1. https://developer.crazygames.com adresinden ücretsiz geliştirici hesabı aç.
2. **Submit game** (Oyun gönder) seç. Motor olarak **HTML5** seç.
3. `coin-yakala-crazygames.zip` dosyasını yükle.
4. Önizleme sayfasında oyunu dene. Bu sayfada reklamlar örnek reklam olarak çıkar.
5. Kapakları ve videoları yükle, aşağıdaki bilgileri kopyala-yapıştır yap.
6. Gönder. CrazyGames ekibi inceleyip e-postayla dönüş yapar.

## Form bilgileri (İngilizce, kopyala-yapıştır)

**Title:** Coin Yakala

**Category:** Casual (tags: arcade, catch, coins, 1 player, mouse, mobile)

**Orientation / devices:** Portrait. Works on desktop (mouse/keyboard) and mobile (touch).

**Short description:**
Catch falling coins with your basket, dodge the bombs and unlock new baskets, themes and pets!

**Description:**
Coin Yakala is a fast and colorful arcade catching game. Move your basket to catch falling coins, gems and treasure chests, but watch out for bombs and ice crystals! Grab power-ups like the magnet, slow-mo, double coins and shield to push your high score even further.

Play three modes: Classic, a 60-second race against the clock, and a new Daily Challenge with special rules every day. Spend your coins in the shop on new baskets, themes and helpful pets. Come back every day for login rewards, daily missions, the lucky wheel and the weekly Star Road with an exclusive basket at the end. Collect 21 badges and beat your own records!

**Controls:**
- Mouse / touch: move the basket left and right
- Arrow keys or A / D: move the basket
- P or Esc: pause
- Enter / Space: start or play again

## Bilmen gerekenler

- **Kabul garanti değil.** CrazyGames oyunları kalite ve oynanabilirlik açısından inceliyor. Ret ya da düzeltme isteği gelirse e-postayı bana göster, düzeltirim.
- **Gelir:** Reklam gelirinin bir kısmı sana ödenir. Ödeme bilgilerini geliştirici panelinden girersin.
- **Başka yerde yayın:** Bazı portallar ilk yayın için özel anlaşma (exclusivity) teklif edebilir. Kabul etmeden önce şartları okumalısın.
