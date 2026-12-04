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
}

export const MSG = {
  shot: "shot",
  hit: "hit",
  hurt: "hurt",
  kill: "kill",
  /** İstemci → sunucu: hızlı sohbet (ileride). */
  chat: "chat",
} as const;
