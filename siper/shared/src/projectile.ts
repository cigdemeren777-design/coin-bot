/**
 * FIRLATILAN CİSİMLER: el bombası ve bıçak.
 *
 * Sunucu ve istemci aynı `stepProjectile` fonksiyonunu aynı başlangıç
 * konumu/hızıyla çalıştırır; böylece cisim iki tarafta da aynı yolu izler
 * (ağdan sürekli konum göndermeye gerek kalmaz). Sonucu (patlama, isabet)
 * yalnızca sunucu belirler.
 *
 * - El bombası (ve sis/flaş bombası): yerçekimiyle kavis çizer, duvardan/yerden seker, süre
 *   dolunca patlar. Oyuncuların içinden geçer.
 * - Bıçak: hızlı ve düz gider; duvara saplanır, oyuncuya çarparsa (sunucu
 *   kontrol eder) hasar verir.
 */
import type { CollisionWorld } from "./physics.ts";
import { THROW_FLASH, THROW_KNIFE, THROW_SMOKE } from "./sim.ts";

/** El bombası patlama süresi (sn, atıştan itibaren). */
export const GRENADE_FUSE = 2.4;
/** Sis bombasının dumanı salmaya başlaması ve flaşın patlaması (sn). */
export const SMOKE_FUSE = 1.8;
export const FLASH_FUSE = 1.6;

/** Bomba türüne göre patlama süresi. */
export function fuseOf(kind: number): number {
  return kind === THROW_SMOKE ? SMOKE_FUSE : kind === THROW_FLASH ? FLASH_FUSE : GRENADE_FUSE;
}
/** Patlama yarıçapı (m): bu mesafenin dışında hasar yok. */
export const GRENADE_RADIUS = 7;
/** Patlama merkezindeki hasar (mesafeyle doğrusal azalır). */
export const GRENADE_DAMAGE = 150;
/** Saplanan bıçağın yerde kalma süresi (sn). */
export const KNIFE_LIFETIME = 4;

/** El bombası ve bıçak için yerçekimi (m/sn²): bıçak daha düz uçar. */
const GRENADE_GRAVITY = 14;
const KNIFE_GRAVITY = 5;
/** Cismin çarpışma kutusunun yarı boyu (m). */
const R = 0.07;

export interface Projectile {
  /** "<sahibin oturum kimliği>:<sayaç>" (sunucu ve istemci aynı kimliği üretir). */
  id: string;
  kind: number;
  owner: string;
  x: number; y: number; z: number;
  vx: number; vy: number; vz: number;
  /** Atıştan beri geçen süre (sn). */
  age: number;
  /** Bıçak duvara saplandı mı? */
  stuck: boolean;
}

/** Adımın sonucu: sektiyse ses için. */
export const PE_NONE = 0;
export const PE_BOUNCE = 1;
export const PE_STUCK = 2;

const body = { x: 0, y: 0, z: 0 };

/** Cismi bir adım ilerletir. */
export function stepProjectile(p: Projectile, dt: number, world: CollisionWorld): number {
  p.age += dt;
  if (p.stuck) return PE_NONE;
  const grenade = p.kind !== THROW_KNIFE;
  p.vy -= (grenade ? GRENADE_GRAVITY : KNIFE_GRAVITY) * dt;

  body.x = p.x; body.y = p.y - R; body.z = p.z;
  const dx = p.vx * dt, dy = p.vy * dt, dz = p.vz * dt;
  const mx = world.sweepX(body, R, R * 2, dx);
  const mz = world.sweepZ(body, R, R * 2, dz);
  const my = world.sweepY(body, R, R * 2, dy);
  p.x = body.x; p.y = body.y + R; p.z = body.z;
  const hitX = Math.abs(mx - dx) > 1e-6, hitZ = Math.abs(mz - dz) > 1e-6, hitY = Math.abs(my - dy) > 1e-6;
  if (!hitX && !hitY && !hitZ) return PE_NONE;

  if (!grenade) {
    p.stuck = true;
    p.vx = p.vy = p.vz = 0;
    return PE_STUCK;
  }
  // El bombası: çarptığı eksende hız tersine döner ve azalır
  const speed = Math.abs(p.vx) + Math.abs(p.vy) + Math.abs(p.vz);
  if (hitX) { p.vx = -p.vx * 0.4; p.vz *= 0.8; }
  if (hitZ) { p.vz = -p.vz * 0.4; p.vx *= 0.8; }
  if (hitY) {
    if (p.vy < 0) {
      // Yere düştü: seker, sürtünme ile yavaşlar
      p.vy = -p.vy * 0.3;
      if (p.vy < 1.2) p.vy = 0;
      p.vx *= 0.6; p.vz *= 0.6;
    } else {
      p.vy = -p.vy * 0.3;
    }
  }
  return speed > 2.5 ? PE_BOUNCE : PE_NONE;
}

/** Atış bilgisinden yeni cisim. */
export function newProjectile(id: string, owner: string, kind: number, x: number, y: number, z: number, vx: number, vy: number, vz: number): Projectile {
  return { id, kind, owner, x, y, z, vx, vy, vz, age: 0, stuck: false };
}

/** Patlama hasarı: mesafeye göre (yarıçap dışında 0). */
export function grenadeDamage(dist: number): number {
  if (dist >= GRENADE_RADIUS) return 0;
  return Math.round(GRENADE_DAMAGE * (1 - dist / GRENADE_RADIUS));
}
