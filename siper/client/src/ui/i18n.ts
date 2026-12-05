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
    sharpness: "Keskinlik (görüntü netliği)",
    arena: "Arena",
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
    nextWeapon: "Sonraki doğuşta silah",
    weapon: "Silah",
    backstab: "ARKADAN!",
    radarOn: "RADAR AÇIK",
    radarLeft: "RADAR {s}",
    armorUp: "+50 ZIRH",
    grenadeKill: "BOMBA!",
    knifeKill: "BIÇAK!",
    you: "Sen",
    world: "dünya",
    servers: "Sunucular",
    privateRoom: "Özel Oda",
    server: "Sunucu",
    mapMode: "Harita · Mod",
    playersCol: "Oyuncu",
    back: "Geri",
    full: "Dolu",
    serverFull: "Bu sunucu dolu, başka birini seç.",
    privateHint: "Oda kur, çıkan kodu veya linki arkadaşlarına gönder. En fazla 12 kişi.",
    createRoom: "ODA KUR",
    orJoin: "veya koda katıl",
    join: "Katıl",
    roomCode: "Oda kodu",
    shareInvite: "Davet linkini paylaş",
    shareText: "Siper'de odama gel! Kod: {code}",
    linkCopied: "Davet linki kopyalandı: {code}",
    codeInvalid: "Kod 5 karakter olmalı (ör. K7P2Q).",
    codeNotFound: "Bu kodla açık oda yok. Kod doğru mu? Oda boşalınca kapanır.",
    roomFull: "Oda dolu (12/12).",
    invited: "Davet: {code} odasına katılmak için Katıl'a dokun.",
    privateLabel: "Özel oda",
    roomCreated: "Oda kuruldu! Kod: {code} — menüden davet linkini paylaş.",
    refreshing: "Güncelleniyor…",
  },
  en: {
    tagline: "Multiplayer shooter with friends",
    yourName: "Your name",
    play: "PLAY",
    settings: "Settings",
    installHint: "Tip: use \"Add to Home Screen\" in your browser menu for fullscreen.",
    sensitivity: "Look sensitivity",
    sharpness: "Sharpness (image clarity)",
    arena: "Arena",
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
    nextWeapon: "Weapon on next spawn",
    weapon: "Weapon",
    backstab: "BACKSTAB!",
    radarOn: "RADAR ON",
    radarLeft: "RADAR {s}",
    armorUp: "+50 ARMOR",
    grenadeKill: "GRENADE!",
    knifeKill: "KNIFE!",
    you: "You",
    world: "world",
    servers: "Servers",
    privateRoom: "Private Room",
    server: "Server",
    mapMode: "Map · Mode",
    playersCol: "Players",
    back: "Back",
    full: "Full",
    serverFull: "This server is full, pick another one.",
    privateHint: "Create a room and send the code or link to friends. Up to 12 players.",
    createRoom: "CREATE ROOM",
    orJoin: "or join with a code",
    join: "Join",
    roomCode: "Room code",
    shareInvite: "Share invite link",
    shareText: "Join my Siper room! Code: {code}",
    linkCopied: "Invite link copied: {code}",
    codeInvalid: "The code must be 5 characters (e.g. K7P2Q).",
    codeNotFound: "No open room with this code. Is it correct? Rooms close when empty.",
    roomFull: "Room is full (12/12).",
    invited: "Invite: tap Join to enter room {code}.",
    privateLabel: "Private room",
    roomCreated: "Room created! Code: {code} — share the invite link from the menu.",
    refreshing: "Refreshing…",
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
