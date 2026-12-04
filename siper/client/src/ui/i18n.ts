/**
 * Dil desteği: Türkçe (varsayılan) ve İngilizce.
 * HTML'de `data-i18n="anahtar"` olan öğelerin metni otomatik çevrilir;
 * kodda `t("anahtar")` kullanılır.
 */
export type Lang = "tr" | "en";

const DICT = {
  tr: {
    tagline: "Arkadaşlarınla çok oyunculu atış",
    yourName: "Adın",
    play: "OYNA",
    settings: "Ayarlar",
    installHint: "İpucu: Tarayıcı menüsünden \"Ana ekrana ekle\" dersen tam ekran açılır.",
    sensitivity: "Bakış hassasiyeti",
    quality: "Grafik kalitesi",
    qAuto: "Otomatik", qLow: "Düşük", qMedium: "Orta", qHigh: "Yüksek",
    vibration: "Titreşim",
    blood: "Kan efekti",
    adsHold: "Nişanı basılı tut (kapalıysa dokun-aç/kapa)",
    ok: "Tamam",
    leave: "Maçtan çık",
    loading: "Yükleniyor…",
    cancel: "Vazgeç",
    rotate: "Telefonu yan çevir",
    protected: "Doğuş koruması",
    reloading: "Şarjör değişiyor…",
    youDied: "Vuruldun",
    player: "Oyuncu",
    loadingAssets: "Dokular yükleniyor…",
    wakingServer: "Sunucu uyanıyor…",
    wakingDetail: "Ücretsiz sunucu boştayken uyur; ilk açılış 30-60 sn sürebilir.",
    connecting: "Odaya bağlanılıyor…",
    serverDown: "Sunucuya ulaşılamadı. İnternetini kontrol edip tekrar dene.",
    joinFailed: "Odaya girilemedi",
    disconnected: "Bağlantı koptu",
    reconnecting: "Bağlantı koptu, yeniden bağlanılıyor…",
    killedBy: "{name} seni vurdu",
    respawnIn: "{s} sn sonra yeniden doğacaksın",
    fell: "Düştün",
    matchOver: "MAÇ BİTTİ",
    winner: "Kazanan: {name}",
    nextMatch: "Yeni maç {s} sn sonra",
    scoreboard: "Skor tablosu",
    leader: "Lider: {name} ({k})",
    youLead: "Öndesin!",
    doubleKill: "ÇİFTE VURUŞ", tripleKill: "ÜÇLÜ VURUŞ", streak5: "DURDURULAMAZ", streak10: "EFSANE",
    headshot: "KAFADAN",
    you: "Sen",
    world: "dünya",
  },
  en: {
    tagline: "Multiplayer shooter with friends",
    yourName: "Your name",
    play: "PLAY",
    settings: "Settings",
    installHint: "Tip: use \"Add to Home Screen\" in your browser menu for fullscreen.",
    sensitivity: "Look sensitivity",
    quality: "Graphics quality",
    qAuto: "Auto", qLow: "Low", qMedium: "Medium", qHigh: "High",
    vibration: "Vibration",
    blood: "Blood effect",
    adsHold: "Hold to aim (off = tap to toggle)",
    ok: "OK",
    leave: "Leave match",
    loading: "Loading…",
    cancel: "Cancel",
    rotate: "Rotate your phone",
    protected: "Spawn protection",
    reloading: "Reloading…",
    youDied: "You were shot",
    player: "Player",
    loadingAssets: "Loading textures…",
    wakingServer: "Waking up the server…",
    wakingDetail: "The free server sleeps when idle; first start can take 30-60 s.",
    connecting: "Joining room…",
    serverDown: "Could not reach the server. Check your connection and retry.",
    joinFailed: "Could not join the room",
    disconnected: "Disconnected",
    reconnecting: "Connection lost, reconnecting…",
    killedBy: "{name} shot you",
    respawnIn: "Respawning in {s} s",
    fell: "You fell",
    matchOver: "MATCH OVER",
    winner: "Winner: {name}",
    nextMatch: "Next match in {s} s",
    scoreboard: "Scoreboard",
    leader: "Leader: {name} ({k})",
    youLead: "You're leading!",
    doubleKill: "DOUBLE KILL", tripleKill: "TRIPLE KILL", streak5: "UNSTOPPABLE", streak10: "LEGENDARY",
    headshot: "HEADSHOT",
    you: "You",
    world: "world",
  },
} as const;

export type I18nKey = keyof (typeof DICT)["tr"];

let lang: Lang = (localStorage.getItem("siper.lang") as Lang) || (navigator.language?.startsWith("tr") ? "tr" : "tr");

export function getLang(): Lang {
  return lang;
}

export function setLang(l: Lang): void {
  lang = l;
  localStorage.setItem("siper.lang", l);
  document.documentElement.lang = l;
  applyI18n();
}

/** Çeviri; `{ad}` biçimindeki yer tutucular `vars` ile doldurulur. */
export function t(key: I18nKey, vars?: Record<string, string | number>): string {
  let s: string = DICT[lang][key] ?? DICT.tr[key] ?? key;
  if (vars) for (const k in vars) s = s.replace(`{${k}}`, String(vars[k]));
  return s;
}

/** Sayfadaki `data-i18n` öğelerini güncel dile çevirir. */
export function applyI18n(root: ParentNode = document): void {
  root.querySelectorAll<HTMLElement>("[data-i18n]").forEach((el) => {
    const key = el.dataset.i18n as I18nKey;
    if (key in DICT.tr) el.textContent = t(key);
  });
}
