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

/** Haritanın oynanacak hali (gece seçildiyse gece temalı kopya). */
const nightCache = new Map<string, MapDef>();
export function mapVariant(id: string, night: boolean): MapDef {
  const m = getMap(id);
  if (!night) return m;
  // Aynı gece haritası her seferinde aynı nesne olsun (karşılaştırma kolay)
  let n = nightCache.get(m.id);
  if (!n) {
    n = { ...m, theme: nightTheme(m.theme), sunDir: [-0.35, 0.75, 0.55] };
    nightCache.set(m.id, n);
  }
  return n;
}

export * from "./types.ts";
