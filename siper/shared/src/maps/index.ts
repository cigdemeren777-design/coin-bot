import type { MapDef } from "./types.ts";
import { DEPO } from "./depo.ts";

/** Tüm haritalar. Yeni harita eklemek için buraya kaydetmek yeterli. */
export const MAPS: Record<string, MapDef> = {
  [DEPO.id]: DEPO,
};

export function getMap(id: string): MapDef {
  return MAPS[id] ?? DEPO;
}

export * from "./types.ts";
