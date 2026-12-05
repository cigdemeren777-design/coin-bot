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
import { validWeather, WEATHER_CLEAR, WEATHER_RAIN, WEATHER_SAND, type Weather } from "./weather.ts";

/** Bir odadaki en fazla oyuncu. */
export const MAX_PLAYERS = 12;

/** Oyun modları (kuralları: modes.ts). */
export const MODES = {
  ffa: { tr: "Herkes Tek", en: "Free for All" },
  tdm: { tr: "Takım Maçı", en: "Team Match" },
  gungame: { tr: "Silah Oyunu", en: "Gun Game" },
  knife: { tr: "Sadece Bıçak", en: "Knife Only" },
  bomb: { tr: "Bomba", en: "Bomb" },
} as const;
export type ModeId = keyof typeof MODES;

export interface ServerDef {
  /** 1..10 (adreste ve listede bu numara kullanılır). */
  id: number;
  name: { tr: string; en: string };
  map: string;
  mode: ModeId;
  /** Hava (bkz. weather.ts). */
  weather: Weather;
}

/** Sunuculara sırayla dağıtılan arenalar (1: Depo, 2: Şehir, 3: Çöl, 4: Depo ...). */
const MAP_ROTATION = ["depo", "sehir", "col"] as const;

/** Sunucuların modları: Herkes Tek / Takım sırayla, 4 ve 9 Bomba, 7 Silah Oyunu, 8 Sadece Bıçak. */
const SERVER_MODES: readonly ModeId[] = ["ffa", "tdm", "ffa", "bomb", "ffa", "tdm", "gungame", "knife", "bomb", "ffa"];

/** Sabit 10 açık sunucu: "Sunucu 1" ... "Sunucu 10". Arena/mod buradan değiştirilir. */
export const PUBLIC_SERVERS: readonly ServerDef[] = Array.from({ length: 10 }, (_, i) => ({
  id: i + 1,
  name: { tr: `Sunucu ${i + 1}`, en: `Server ${i + 1}` },
  map: MAP_ROTATION[i % MAP_ROTATION.length],
  mode: SERVER_MODES[i],
  // Birkaç sunucuda değişik hava: 5 (Şehir) ve 7 (Depo) yağmurlu, 6 (Çöl) kum fırtınalı
  weather: (i === 4 || i === 6 ? WEATHER_RAIN : i === 5 ? WEATHER_SAND : WEATHER_CLEAR) as Weather,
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
  weather: Weather;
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

// ---------------------------------------------------------------------------
// Özel oda ayarları (oda kuran seçer)
// ---------------------------------------------------------------------------

/** Maç süresi seçenekleri (dakika). */
export const ROOM_TIMES = [5, 10, 15] as const;
/** Öldürme hedefi seçenekleri. */
export const ROOM_KILLS = [20, 30, 50] as const;
/** Oyuncu sınırı seçenekleri. */
export const ROOM_SIZES = [2, 4, 6, 8, 10, 12] as const;
/** Şifrenin en fazla uzunluğu. */
export const PASSWORD_MAX = 16;

export interface RoomSettings {
  map: string;
  /** Dakika. */
  time: number;
  kills: number;
  max: number;
  night: boolean;
  weather: Weather;
  /** "" = şifresiz. */
  password: string;
  /** Oyun modu. */
  mode: ModeId;
}

/**
 * İstemciden gelen oda ayarlarını doğrular: listede olmayan değer varsayılana döner
 * (hileli/bozuk istek oyunu bozamaz).
 */
export function cleanRoomSettings(o: Partial<Record<keyof RoomSettings, unknown>> | undefined, validMaps: readonly string[]): RoomSettings {
  const pick = <T extends number>(list: readonly T[], v: unknown, def: T): T => (list as readonly number[]).includes(Number(v)) ? Number(v) as T : def;
  const pw = typeof o?.password === "string" ? o.password.replace(/[\u0000-\u001f\u007f]/g, "").trim().slice(0, PASSWORD_MAX) : "";
  return {
    map: typeof o?.map === "string" && validMaps.includes(o.map) ? o.map : "depo",
    time: pick(ROOM_TIMES, o?.time, 10),
    kills: pick(ROOM_KILLS, o?.kills, 30),
    max: pick(ROOM_SIZES, o?.max, 12),
    night: o?.night === true,
    weather: validWeather(o?.weather),
    password: pw,
    mode: typeof o?.mode === "string" && o.mode in MODES ? o.mode as ModeId : "ffa",
  };
}
