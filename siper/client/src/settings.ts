/**
 * Oyuncu ayarları (tarayıcıda localStorage'da saklanır).
 */
export type Quality = "auto" | "low" | "medium" | "high";

export interface Settings {
  name: string;
  /** Bakış hassasiyeti çarpanı. */
  sens: number;
  quality: Quality;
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
}

const KEY = "siper.settings";

const DEFAULTS: Settings = {
  name: "",
  sens: 1,
  quality: "auto",
  vibrate: true,
  blood: true,
  adsHold: false,
  sharp: 0,
  primary: 0,
  shirt: -1,
  skin: 0,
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
// İlk açılışta rastgele forma rengi (herkes aynı renkte başlamasın)
if (!(settings.shirt >= 0 && settings.shirt < 8)) {
  settings.shirt = Math.floor(Math.random() * 8);
  try { localStorage.setItem(KEY, JSON.stringify(settings)); } catch { /* özel mod: kaydedilemez */ }
}

export function saveSettings(): void {
  localStorage.setItem(KEY, JSON.stringify(settings));
}
