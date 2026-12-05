import type { MapDef, MapTheme } from "./types.ts";
import { DEPO } from "./depo.ts";
import { SEHIR } from "./sehir.ts";
import { COL } from "./col.ts";

/** Tüm haritalar. Yeni harita eklemek için buraya kaydetmek yeterli. */
export const MAPS: Record<string, MapDef> = {
  [DEPO.id]: DEPO,
  [SEHIR.id]: SEHIR,
  [COL.id]: COL,
};

/** Seçim ekranlarındaki sıra. */
export const MAP_IDS = [DEPO.id, SEHIR.id, COL.id] as const;

export function getMap(id: string): MapDef {
  return MAPS[id] ?? DEPO;
}

/**
 * Gece sürümü: aynı harita, karanlık gökyüzü, ay ışığı, koyu sis.
 * Oyuncular görünür kalsın diye ortam ışığı tamamen kısılmaz.
 */
export function nightTheme(t: MapTheme): MapTheme {
  return {
    ...t,
    // Ay ışıklı gece: karanlık ama telefonda düşman seçilebilecek kadar aydınlık
    zenith: 0x070b16,
    horizon: 0x26324c,
    ground: 0x12151b,
    fog: 0x1a2234,
    fogNear: t.fogNear * 0.7,
    fogFar: t.fogFar * 0.7,
    sun: 0xa8bce8,
    sunIntensity: 1.7,
    hemiSky: 0x6a7cab,
    hemiGround: 0x22242a,
    hemiIntensity: 1.15,
    env: t.env * 0.6,
  };
}

/**
 * Hava durumu teması: yağmurda kapalı gri gök ve kısa görüş, kum fırtınasında
 * turuncu pus ve çok kısa görüş. Gece ile birlikte de çalışır.
 */
export function weatherTheme(t: MapTheme, weather: number, night: boolean): MapTheme {
  if (weather === 1) {
    return {
      ...t,
      zenith: night ? 0x0a0d12 : 0x59626c,
      horizon: night ? 0x232a33 : 0x8b939b,
      fog: night ? 0x1c2128 : 0x7c858d,
      fogNear: t.fogNear * 0.45,
      fogFar: t.fogFar * 0.5,
      sun: night ? t.sun : 0xc8d0dc,
      // Gece zaten karanlık: fazla kısma (düşman seçilebilsin)
      sunIntensity: t.sunIntensity * (night ? 0.8 : 0.45),
      hemiIntensity: t.hemiIntensity * (night ? 1.3 : 1.15),
      env: t.env * 0.75,
    };
  }
  if (weather === 2) {
    return {
      ...t,
      zenith: night ? 0x2a2014 : 0xb38c5e,
      horizon: night ? 0x4c3a26 : 0xd8b282,
      ground: night ? 0x2a2014 : 0xa88356,
      fog: night ? 0x3e3122 : 0xc7a072,
      fogNear: 2,
      fogFar: Math.min(t.fogFar * 0.35, 55),
      sun: night ? t.sun : 0xffd8a0,
      sunIntensity: t.sunIntensity * 0.55,
      hemiSky: night ? t.hemiSky : 0xe2c193,
      hemiIntensity: t.hemiIntensity * 1.1,
      env: t.env * 0.7,
    };
  }
  return t;
}

/**
 * Haritanın oynanacak hali (gece ve/veya hava temalı kopya).
 * Aynı seçim her seferinde aynı nesneyi döndürür (karşılaştırma kolay).
 */
const variantCache = new Map<string, MapDef>();
export function mapVariant(id: string, night: boolean, weather = 0): MapDef {
  const m = getMap(id);
  if (!night && !weather) return m;
  const key = `${m.id}:${night ? 1 : 0}:${weather}`;
  let n = variantCache.get(key);
  if (!n) {
    const base = night ? nightTheme(m.theme) : m.theme;
    n = { ...m, theme: weatherTheme(base, weather, night), sunDir: night ? [-0.35, 0.75, 0.55] : m.sunDir };
    variantCache.set(key, n);
  }
  return n;
}
export * from "./types.ts";
