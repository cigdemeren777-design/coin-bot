/**
 * Oyuncu ayarları (tarayıcıda localStorage'da saklanır).
 */
export type Quality = "auto" | "low" | "medium" | "high";

export interface Settings {
  name: string;
  /** Bakış hassasiyeti çarpanı. */
  sens: number;
  quality: Quality;
  /** Kare hızı sınırı (FPS): 60, 90 veya 120. Ekranın yenileme hızından fazlası olamaz. */
  fps: number;
  vibrate: boolean;
  blood: boolean;
  /** true: nişan butonu basılı tutulur; false: dokun-aç/kapa. */
  adsHold: boolean;
  /**
   * Keskinlik: çizim çözünürlüğü, telefonun gerçek çözünürlüğünün yüzdesi (50..100).
   * 0 = otomatik (FPS düşerse kendiliğinden azaltılır).
   */
  sharp: number;
  /** Ana silah seçimi (0 tüfek, 2 hafif makineli, 3 pompalı, 4 keskin nişancı). */
  primary: number;
  /** Karakter: forma rengi (0..7) ve ten rengi (0..2). */
  shirt: number;
  skin: number;
  /** Silah kaplaması (0 = standart; açılmamışsa oyunda standart kullanılır). */
  camo: number;
  /** Nişan alırken (ADS) bakış hassasiyeti çarpanı (normal hassasiyetin üstüne). */
  adsSens: number;
  /** Otomatik ateş: nişangah görünen bir rakibin üstündeyken kendiliğinden ateş eder. */
  autoFire: boolean;
  /** Nişan yardımı (dokunmatik): rakip nişangaha yakınken bakış yavaşlar ve hafifçe çekilir. */
  aimAssist: boolean;
  /** Sol el modu: joystick sağda, bakış solda, düğmeler aynalanır. */
  leftHand: boolean;
  /** Ses düzeyleri (0..1): efektler (silah, adım, hava...) ve müzik (menü). */
  sfxVol: number;
  musicVol: number;
  /** Düğme düzeni: düğme kimliği → merkez (ekranın oranı, 0..1) ve boyut çarpanı. Boş = varsayılan. */
  layout: Record<string, ButtonPos>;
  /** Sesli konuşma: kapalı, bas-konuş (varsayılan) veya açık mikrofon. */
  voiceMode: VoiceMode;
  /** Arkadaşların sesinin düzeyi (0..1). */
  voiceVol: number;
}

export type VoiceMode = "off" | "ptt" | "open";

export interface ButtonPos {
  x: number;
  y: number;
  s: number;
}

const KEY = "siper.settings";

const DEFAULTS: Settings = {
  name: "",
  sens: 1,
  quality: "auto",
  fps: 60,
  vibrate: true,
  blood: true,
  adsHold: false,
  sharp: 0,
  primary: 0,
  shirt: -1,
  skin: 0,
  camo: 0,
  adsSens: 1,
  autoFire: false,
  aimAssist: true,
  leftHand: false,
  sfxVol: 0.8,
  musicVol: 0.5,
  layout: {},
  voiceMode: "ptt",
  voiceVol: 0.9,
};

function load(): Settings {
  try {
    const raw = localStorage.getItem(KEY);
    if (raw) return { ...DEFAULTS, ...JSON.parse(raw) };
  } catch {
    /* bozuk kayıt: varsayılanlara dön */
  }
  return { ...DEFAULTS };
}

export const settings: Settings = load();
// Geçersiz FPS seçimi (eski/bozuk kayıt) → 60
if (![60, 90, 120].includes(settings.fps)) settings.fps = 60;
// İlk açılışta rastgele forma rengi (herkes aynı renkte başlamasın)
if (!(settings.shirt >= 0 && settings.shirt < 8)) {
  settings.shirt = Math.floor(Math.random() * 8);
  try { localStorage.setItem(KEY, JSON.stringify(settings)); } catch { /* özel mod: kaydedilemez */ }
}

export function saveSettings(): void {
  localStorage.setItem(KEY, JSON.stringify(settings));
}
