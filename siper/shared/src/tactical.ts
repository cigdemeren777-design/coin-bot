/**
 * TAKTİK BOMBALAR: sis ve flaş.
 *
 * - Sis bombası: düştüğü yerde ~16 sn duran, içinden görülmeyen bir duman bulutu.
 *   Duman yalnızca görüşü keser (mermi geçer); bu yüzden istemci tarafında
 *   hesaplanır: dumanın arkasındaki oyuncunun adı, nişan yardımı ve otomatik ateş kapanır.
 * - Flaş bombası: patladığı anda ona bakan ve arada duvar olmayan herkesin
 *   ekranı beyazlaşır, kulağı çınlar. Ne kadar yakın ve ne kadar doğrudan
 *   bakıyorsan o kadar uzun sürer. Arkanı dönmüşsen çok az etkiler.
 *   Takım arkadaşları da etkilenir (gerçekçi), atan kişi de.
 */
import type { CollisionWorld, RayHit } from "./physics.ts";

/** Dumanın toplam süresi, büyüme ve sönme süreleri (sn). */
export const SMOKE_DURATION = 16;
export const SMOKE_GROW = 1.6;
export const SMOKE_FADE = 2.5;
/** Tam büyümüş duman bulutunun yarıçapı (m). */
export const SMOKE_RADIUS = 4.2;
/** Flaşın etkili olduğu en uzak mesafe (m) ve en uzun körlük (sn). */
export const FLASH_RANGE = 22;
export const FLASH_MAX = 3.6;

export interface Smoke {
  x: number; y: number; z: number;
  /** Başladığı an (sn, istemci saati). */
  t0: number;
}

/** Dumanın o anki yarıçapı (büyür, sonda küçülür). 0 = yok. */
export function smokeRadius(s: Smoke, now: number): number {
  const age = now - s.t0;
  if (age < 0 || age >= SMOKE_DURATION) return 0;
  const grow = Math.min(1, age / SMOKE_GROW);
  const fade = Math.min(1, (SMOKE_DURATION - age) / SMOKE_FADE);
  // Büyürken yumuşak (dışa doğru yavaşlayan), sönerken incelir
  return SMOKE_RADIUS * (1 - (1 - grow) * (1 - grow)) * (0.35 + 0.65 * fade);
}

/**
 * A→B doğrusu bir duman bulutunun içinden geçiyor mu?
 * Bulut, yerden biraz yukarıda bir küre olarak düşünülür; içinden geçen yol
 * yarıçapın %40'ından uzunsa görüş kesilmiş sayılır (kenarından bakılabilir).
 */
export function smokeBlocks(smokes: readonly Smoke[], now: number, ax: number, ay: number, az: number, bx: number, by: number, bz: number): boolean {
  const dx = bx - ax, dy = by - ay, dz = bz - az;
  const len = Math.hypot(dx, dy, dz);
  if (len < 1e-4) return false;
  const ux = dx / len, uy = dy / len, uz = dz / len;
  for (const s of smokes) {
    const r = smokeRadius(s, now);
    if (r <= 0.3) continue;
    const cx = s.x - ax, cy = s.y + r * 0.45 - ay, cz = s.z - az;
    const t = cx * ux + cy * uy + cz * uz;
    const d2 = cx * cx + cy * cy + cz * cz - t * t;
    if (d2 >= r * r) continue;
    const half = Math.sqrt(r * r - d2);
    // Doğrunun küre içindeki kısmı (A ile B arasında kalan bölüm)
    const inside = Math.min(len, t + half) - Math.max(0, t - half);
    if (inside > r * 0.4) return true;
  }
  return false;
}

/**
 * Flaşın bir göze etkisi (körlük süresi, sn). 0 = etkilemedi.
 * (ex,ey,ez) göz, (fx,fy,fz) bakış yönü (birim), (px,py,pz) flaşın yeri.
 */
export function flashDuration(world: CollisionWorld, hit: RayHit, ex: number, ey: number, ez: number, fx: number, fy: number, fz: number, px: number, py: number, pz: number): number {
  const dx = px - ex, dy = py - ey, dz = pz - ez;
  const d = Math.hypot(dx, dy, dz);
  if (d >= FLASH_RANGE) return 0;
  if (d > 0.05 && world.raycast(ex, ey, ez, dx / d, dy / d, dz / d, d - 0.05, hit)) return 0;
  // Bakış açısı: tam karşıdan 1, yandan ~0.45, arkadan ~0.1
  const dot = d > 0.05 ? (dx * fx + dy * fy + dz * fz) / d : 1;
  const facing = dot > 0.5 ? 1 : dot > -0.3 ? 0.45 + 0.55 * (dot + 0.3) / 0.8 : 0.1;
  const near = 1 - d / FLASH_RANGE;
  const dur = FLASH_MAX * facing * (0.35 + 0.65 * near);
  return dur < 0.25 ? 0 : dur;
}
