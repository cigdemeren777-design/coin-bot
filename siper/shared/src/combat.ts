/**
 * Savaş yardımcıları: hasar hesabı ve doğuş noktası seçimi.
 */
import { HitPart } from "./physics.ts";
import type { MapDef, SpawnPoint } from "./maps/types.ts";
import { falloff, type WeaponDef } from "./weapons.ts";

/** Bölge ve mesafeye göre tek mermi/saçma hasarı (tam sayıya yuvarlanır). */
export function computeDamage(w: WeaponDef, part: HitPart, dist: number): number {
  let mult = 1;
  if (part === HitPart.Head) mult = w.headMult;
  else if (part === HitPart.Legs) mult = w.legMult;
  return Math.max(1, Math.round(w.damage * mult * falloff(w, dist)));
}

/**
 * Doğuş noktası seçer: diğer oyunculara en uzak olanlardan birini (biraz rastgele).
 * `others`: yaşayan diğer oyuncuların konumları. `team`: 0 ise tüm noktalar.
 */
export function pickSpawn(map: MapDef, others: ReadonlyArray<{ x: number; z: number }>, team: number, rand: () => number): SpawnPoint {
  const pool = map.spawns.filter((s) => team === 0 || s.team === team);
  const list = pool.length > 0 ? pool : map.spawns;
  if (others.length === 0) return list[Math.floor(rand() * list.length)];
  const scored = list.map((s) => {
    let nearest = Infinity;
    for (const o of others) {
      const dx = o.x - s.x, dz = o.z - s.z;
      nearest = Math.min(nearest, dx * dx + dz * dz);
    }
    return { s, nearest };
  });
  scored.sort((a, b) => b.nearest - a.nearest);
  // En uzak 3 noktadan rastgele biri: tahmin edilemez ama güvenli
  const top = scored.slice(0, Math.min(3, scored.length));
  return top[Math.floor(rand() * top.length)].s;
}
