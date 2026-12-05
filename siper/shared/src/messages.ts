/**
 * Sunucu → istemci mesajları (anlık olaylar). Kalıcı durum şemada,
 * tek seferlik olaylar burada.
 */

/** Başka bir oyuncunun atışı (görsel/ses için). Atan kişiye gönderilmez; o zaten tahmin ediyor. */
export interface ShotFx {
  /** Atan oyuncunun oturum kimliği. */
  s: string;
  /** Silah kimliği. */
  w: number;
  /** Çıkış noktası (göz). */
  o: [number, number, number];
  /** Her saçmanın bitiş noktası + yüzey türü + normal ekseni (düz dizi: x,y,z,surface,nx,ny,nz). */
  e: number[];
}

/** Atana: isabet onayı (hitmarker). */
export interface HitConfirm {
  /** Toplam hasar. */
  d: number;
  /** Kafa vuruşu var mı? */
  h: boolean;
  /** Öldürdü mü? */
  k: boolean;
}

/** Vurulana: hasar ve geldiği yön (hasar göstergesi). */
export interface Hurt {
  d: number;
  /** Saldıranın konumu (yön göstergesi için). */
  x: number;
  z: number;
}

/** Herkese: öldürme akışı (kill feed). */
export interface KillFeed {
  /** Öldüren oturum kimliği ("" = kendi kendine/dünya). */
  k: string;
  /** Ölen oturum kimliği. */
  v: string;
  w: number;
  h: boolean;
  /** Öldürenin güncel serisi (2 = çifte öldürme vb. bildirim için). */
  st: number;
  /** Bıçakla arkadan mı? */
  b?: boolean;
}

/** Başka oyuncunun fırlattığı cisim (el bombası/bıçak). Atana gönderilmez; o zaten tahmin ediyor. */
export interface ThrowFx {
  /** Cisim kimliği ("<oturum>:<sayaç>"). */
  i: string;
  /** Tür: 1 = el bombası, 2 = bıçak. */
  k: number;
  /** Atan oturum kimliği. */
  s: string;
  o: [number, number, number];
  v: [number, number, number];
}

/** Herkese: cismin sonu. El bombasında patlama, bıçakta oyuncuya saplanma. */
export interface ProjEnd {
  i: string;
  k: number;
  x: number; y: number; z: number;
}

/** İstemci → sunucu: bir sonraki doğuşta kullanılacak ana silah. */
export interface Loadout {
  p: number;
}

export const MSG = {
  shot: "shot",
  hit: "hit",
  hurt: "hurt",
  kill: "kill",
  throw: "throw",
  projEnd: "projEnd",
  loadout: "loadout",
  /** İstemci → sunucu (oda sahibi): oyuncuyu at { s: oturum kimliği }. */
  kick: "kick",
  /** İstemci → sunucu (oda sahibi): maç bitince rövanşı hemen başlat. */
  rematch: "rematch",
  /** Sunucu → herkes: varil patladı { x, y, z }. */
  blast: "blast",
  /** Hızlı sohbet. İstemci → sunucu { i }; sunucu → herkes { s, i } (i: QUICK_CHAT sırası). */
  chat: "chat",
  /** Sesli konuşmaya katıl/ayrıl. İstemci → sunucu { on }; sunucu → herkes { s, on }. */
  voice: "voice",
  /** Sunucu → katılan: sesli konuşmadaki diğer oyuncular { list: oturum kimlikleri, ice: STUN/TURN sunucuları }. */
  voiceList: "voiceList",
  /** WebRTC bağlantı mesajı. İstemci → sunucu { to, d }; sunucu → hedef { from, d }. */
  rtc: "rtc",
  /** Konuşuyor göstergesi. İstemci → sunucu { on }; sunucu → diğerleri { s, on }. */
  talk: "talk",
  /** Sunucu → katılan: ses için ağ sunucuları (STUN/TURN) { servers }. */
  iceCfg: "iceCfg",
  /** Sunucu → herkes: bomba modu olayları (BombEvent). */
  bomb: "bomb",
} as const;

/**
 * Bomba modu olayı. e: "round" (r: raunt, a: saldıran takım), "half" (taraf değişti),
 * "pick"/"drop" (s: oyuncu), "plant" (s, site: 0 A / 1 B), "defuse" (s),
 * "boom" (x, y, z), "end" (t: kazanan takım, w: neden bomb.ts WHY_*).
 */
export interface BombEvent {
  e: "round" | "half" | "pick" | "drop" | "plant" | "defuse" | "boom" | "end";
  s?: string;
  r?: number;
  a?: number;
  site?: number;
  x?: number; y?: number; z?: number;
  t?: number;
  w?: number;
}

/** Varil patlaması (efekt ve ses için). */
export interface Blast {
  x: number;
  y: number;
  z: number;
}

/** Oda sahibi bir oyuncuyu attığında bağlantının kapanma kodu. */
export const KICK_CODE = 4001;
