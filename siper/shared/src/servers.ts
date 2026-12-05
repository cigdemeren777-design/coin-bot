/**
 * SUNUCU LİSTESİ ve ÖZEL ODA KODLARI
 *
 * "10 sunucu" aslında tek bir oyun sunucusu sürecindeki 10 sabit odadır.
 * Liste her zaman 10 satır gösterir; içinde oyuncu olmayan odanın sunucuda
 * karşılığı yoktur, ilk giren olunca yeni ve temiz bir maç açılır. Son oyuncu
 * çıkınca oda kapanır (sıfırlanır).
 *
 * Ölçeklenme: Oyuncu sayısı artarsa aynı kod birden fazla sürece/makineye
 * dağıtılabilir (Colyseus + Redis ile). Liste API'si bu yapıyı değiştirmeden çalışır.
 */

/** Bir odadaki en fazla oyuncu. */
export const MAX_PLAYERS = 12;

/** Oyun modları. Şimdilik sadece FFA oynanabilir; diğerleri 5. aşamada gelecek. */
export const MODES = {
  ffa: { tr: "Herkes Tek", en: "Free for All" },
  tdm: { tr: "Takım Ölüm Maçı", en: "Team Deathmatch" },
  gungame: { tr: "Silah Oyunu", en: "Gun Game" },
  knife: { tr: "Sadece Bıçak", en: "Knife Only" },
} as const;
export type ModeId = keyof typeof MODES;

export interface ServerDef {
  /** 1..10 (adreste ve listede bu numara kullanılır). */
  id: number;
  name: { tr: string; en: string };
  map: string;
  mode: ModeId;
}

/** Sunuculara sırayla dağıtılan arenalar (1: Depo, 2: Şehir, 3: Çöl, 4: Depo ...). */
const MAP_ROTATION = ["depo", "sehir", "col"] as const;

/** Sabit 10 açık sunucu: "Sunucu 1" ... "Sunucu 10". Arena/mod buradan değiştirilir. */
export const PUBLIC_SERVERS: readonly ServerDef[] = Array.from({ length: 10 }, (_, i) => ({
  id: i + 1,
  name: { tr: `Sunucu ${i + 1}`, en: `Server ${i + 1}` },
  map: MAP_ROTATION[i % MAP_ROTATION.length],
  mode: "ffa" as const,
}));

export function serverById(id: number): ServerDef | undefined {
  return PUBLIC_SERVERS.find((s) => s.id === id);
}

/** Sunucu listesi API'sinin (GET /api/servers) satırı. */
export interface ServerListEntry {
  id: number;
  name: { tr: string; en: string };
  map: string;
  mode: ModeId;
  players: number;
  max: number;
}

// ---------------------------------------------------------------------------
// Özel oda kodu
// ---------------------------------------------------------------------------

/** Karışabilecek harfler yok (0/O, 1/I/L): telefonda yazarken hata az olur. */
export const CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";
export const CODE_LENGTH = 5;

/** Kullanıcının yazdığı kodu standart biçime getirir (büyük harf, boşluksuz). Geçersizse "". */
export function normalizeCode(raw: unknown): string {
  if (typeof raw !== "string") return "";
  const s = raw.toLocaleUpperCase("en-US").replace(/[^A-Z0-9]/g, "");
  if (s.length !== CODE_LENGTH) return "";
  for (const ch of s) if (!CODE_ALPHABET.includes(ch)) return "";
  return s;
}

/** Rastgele oda kodu. `rand` test için verilebilir. */
export function randomCode(rand: () => number = Math.random): string {
  let s = "";
  for (let i = 0; i < CODE_LENGTH; i++) s += CODE_ALPHABET[Math.floor(rand() * CODE_ALPHABET.length)];
  return s;
}
