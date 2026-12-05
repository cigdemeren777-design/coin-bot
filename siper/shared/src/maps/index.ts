import type { MapDef } from "./types.ts";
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

export * from "./types.ts";
