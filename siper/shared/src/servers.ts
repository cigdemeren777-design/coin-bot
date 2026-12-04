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

/** Sabit 10 açık sunucu. Harita/mod çeşitlendikçe (5. aşama) buradan değiştirilir. */
export const PUBLIC_SERVERS: readonly ServerDef[] = [
  { id: 1, name: { tr: "Galata", en: "Galata" }, map: "depo", mode: "ffa" },
  { id: 2, name: { tr: "Kadıköy", en: "Kadikoy" }, map: "depo", mode: "ffa" },
  { id: 3, name: { tr: "Kapadokya", en: "Cappadocia" }, map: "depo", mode: "ffa" },
  { id: 4, name: { tr: "Efes", en: "Ephesus" }, map: "depo", mode: "ffa" },
  { id: 5, name: { tr: "Ankara", en: "Ankara" }, map: "depo", mode: "ffa" },
  { id: 6, name: { tr: "İzmir", en: "Izmir" }, map: "depo", mode: "ffa" },
  { id: 7, name: { tr: "Trabzon", en: "Trabzon" }, map: "depo", mode: "ffa" },
  { id: 8, name: { tr: "Antalya", en: "Antalya" }, map: "depo", mode: "ffa" },
  { id: 9, name: { tr: "Bursa", en: "Bursa" }, map: "depo", mode: "ffa" },
  { id: 10, name: { tr: "Konya", en: "Konya" }, map: "depo", mode: "ffa" },
];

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
