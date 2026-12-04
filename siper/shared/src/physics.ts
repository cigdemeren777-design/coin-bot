/**
 * Hafif çarpışma sistemi: harita kutuları (AABB), oyuncu gövdesi (AABB),
 * ışın (raycast) testleri ve oyuncu vuruş kutuları (kafa küresi + gövde kapsülü).
 *
 * Neden fizik motoru yok? Haritalar kutulardan oluşuyor; bu kod birkaç yüz
 * satır, telefonda ve 0.1 CPU'luk sunucuda çok hızlı ve en önemlisi istemci
 * ile sunucuda BİREBİR aynı sonucu verir (tahmin titremez).
 */
import type { MapDef } from "./maps/types.ts";
import { CROUCH_HEIGHT, PLAYER_HEIGHT } from "./constants.ts";

/** Kenar toleransı: yüzeye tam değen kutular "çarpışıyor" sayılmaz. */
const EPS = 1e-4;

export interface RayHit {
  /** Işın üzerindeki mesafe (yön birim vektörse metre). */
  t: number;
  /** Vurulan yüzeyin normali. */
  nx: number;
  ny: number;
  nz: number;
  /** Vurulan kutunun indeksi (malzeme için). -1 = yok. */
  box: number;
}

export function newRayHit(): RayHit {
  return { t: Infinity, nx: 0, ny: 0, nz: 0, box: -1 };
}

/** Sadece konum ve boyutu bilinen bir gövde (oyuncu). */
export interface BodyPos {
  x: number;
  y: number;
  z: number;
}

export class CollisionWorld {
  readonly count: number;
  /** Kutu sınırları düz dizilerde (hızlı erişim). */
  readonly minX: Float64Array;
  readonly minY: Float64Array;
  readonly minZ: Float64Array;
  readonly maxX: Float64Array;
  readonly maxY: Float64Array;
  readonly maxZ: Float64Array;
  /** Hareket çarpışmasına katılır mı (görsel kutular katılmaz). */
  readonly solid: Uint8Array;
  readonly map: MapDef;

  constructor(map: MapDef) {
    this.map = map;
    const n = map.boxes.length;
    this.count = n;
    this.minX = new Float64Array(n);
    this.minY = new Float64Array(n);
    this.minZ = new Float64Array(n);
    this.maxX = new Float64Array(n);
    this.maxY = new Float64Array(n);
    this.maxZ = new Float64Array(n);
    this.solid = new Uint8Array(n);
    map.boxes.forEach((b, i) => {
      this.minX[i] = b.min[0];
      this.minY[i] = b.min[1];
      this.minZ[i] = b.min[2];
      this.maxX[i] = b.max[0];
      this.maxY[i] = b.max[1];
      this.maxZ[i] = b.max[2];
      this.solid[i] = b.noCollide ? 0 : 1;
    });
  }

  /** Verilen kutu herhangi bir katı kutuyla çakışıyor mu? */
  overlaps(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number): boolean {
    for (let i = 0; i < this.count; i++) {
      if (!this.solid[i]) continue;
      if (this.maxX[i] <= x0 + EPS || this.minX[i] >= x1 - EPS) continue;
      if (this.maxY[i] <= y0 + EPS || this.minY[i] >= y1 - EPS) continue;
      if (this.maxZ[i] <= z0 + EPS || this.minZ[i] >= z1 - EPS) continue;
      return true;
    }
    return false;
  }

  /**
   * Gövdeyi X ekseninde `d` kadar kaydırır; bir kutuya çarparsa yüzeyinde durur.
   * Gövde: merkez (x, z), yarı genişlik hw, taban y, boy h. Gerçekte gidilen mesafeyi döndürür.
   */
  sweepX(b: BodyPos, hw: number, h: number, d: number): number {
    if (d === 0) return 0;
    const y0 = b.y, y1 = b.y + h, z0 = b.z - hw, z1 = b.z + hw;
    let allowed = d;
    for (let i = 0; i < this.count; i++) {
      if (!this.solid[i]) continue;
      if (this.maxY[i] <= y0 + EPS || this.minY[i] >= y1 - EPS) continue;
      if (this.maxZ[i] <= z0 + EPS || this.minZ[i] >= z1 - EPS) continue;
      if (d > 0) {
        const gap = this.minX[i] - (b.x + hw);
        if (gap >= -EPS * 10 && gap < allowed) allowed = Math.max(0, gap);
      } else {
        const gap = this.maxX[i] - (b.x - hw);
        if (gap <= EPS * 10 && gap > allowed) allowed = Math.min(0, gap);
      }
    }
    b.x += allowed;
    return allowed;
  }

  /** Z ekseninde kaydırma (bkz. sweepX). */
  sweepZ(b: BodyPos, hw: number, h: number, d: number): number {
    if (d === 0) return 0;
    const y0 = b.y, y1 = b.y + h, x0 = b.x - hw, x1 = b.x + hw;
    let allowed = d;
    for (let i = 0; i < this.count; i++) {
      if (!this.solid[i]) continue;
      if (this.maxY[i] <= y0 + EPS || this.minY[i] >= y1 - EPS) continue;
      if (this.maxX[i] <= x0 + EPS || this.minX[i] >= x1 - EPS) continue;
      if (d > 0) {
        const gap = this.minZ[i] - (b.z + hw);
        if (gap >= -EPS * 10 && gap < allowed) allowed = Math.max(0, gap);
      } else {
        const gap = this.maxZ[i] - (b.z - hw);
        if (gap <= EPS * 10 && gap > allowed) allowed = Math.min(0, gap);
      }
    }
    b.z += allowed;
    return allowed;
  }

  /** Y ekseninde kaydırma (bkz. sweepX). Taban b.y, tepe b.y + h. */
  sweepY(b: BodyPos, hw: number, h: number, d: number): number {
    if (d === 0) return 0;
    const x0 = b.x - hw, x1 = b.x + hw, z0 = b.z - hw, z1 = b.z + hw;
    let allowed = d;
    for (let i = 0; i < this.count; i++) {
      if (!this.solid[i]) continue;
      if (this.maxX[i] <= x0 + EPS || this.minX[i] >= x1 - EPS) continue;
      if (this.maxZ[i] <= z0 + EPS || this.minZ[i] >= z1 - EPS) continue;
      if (d > 0) {
        const gap = this.minY[i] - (b.y + h);
        if (gap >= -EPS * 10 && gap < allowed) allowed = Math.max(0, gap);
      } else {
        const gap = this.maxY[i] - b.y;
        if (gap <= EPS * 10 && gap > allowed) allowed = Math.min(0, gap);
      }
    }
    b.y += allowed;
    return allowed;
  }

  /**
   * Işını tüm kutulara karşı test eder (slab yöntemi), en yakın isabeti `hit`e yazar.
   * (dx, dy, dz) birim vektör olmalı. İsabet varsa true.
   */
  raycast(ox: number, oy: number, oz: number, dx: number, dy: number, dz: number, maxT: number, hit: RayHit): boolean {
    let best = maxT;
    let bestBox = -1;
    let bestAxis = 0;
    let bestSign = 0;
    const ix = 1 / dx, iy = 1 / dy, iz = 1 / dz;
    for (let i = 0; i < this.count; i++) {
      let tmin = 0, tmax = best, axis = -1, sign = 0;
      // X slab
      let t1 = (this.minX[i] - ox) * ix, t2 = (this.maxX[i] - ox) * ix;
      if (t1 > t2) { const s = t1; t1 = t2; t2 = s; }
      if (t1 > tmin) { tmin = t1; axis = 0; sign = dx > 0 ? -1 : 1; }
      if (t2 < tmax) tmax = t2;
      if (tmin > tmax) continue;
      // Y slab
      t1 = (this.minY[i] - oy) * iy; t2 = (this.maxY[i] - oy) * iy;
      if (t1 > t2) { const s = t1; t1 = t2; t2 = s; }
      if (t1 > tmin) { tmin = t1; axis = 1; sign = dy > 0 ? -1 : 1; }
      if (t2 < tmax) tmax = t2;
      if (tmin > tmax) continue;
      // Z slab
      t1 = (this.minZ[i] - oz) * iz; t2 = (this.maxZ[i] - oz) * iz;
      if (t1 > t2) { const s = t1; t1 = t2; t2 = s; }
      if (t1 > tmin) { tmin = t1; axis = 2; sign = dz > 0 ? -1 : 1; }
      if (t2 < tmax) tmax = t2;
      if (tmin > tmax) continue;
      if (axis < 0) continue; // ışın kutunun içinden başlıyor: yok say
      if (tmin < best) { best = tmin; bestBox = i; bestAxis = axis; bestSign = sign; }
    }
    if (bestBox < 0) return false;
    hit.t = best;
    hit.box = bestBox;
    hit.nx = bestAxis === 0 ? bestSign : 0;
    hit.ny = bestAxis === 1 ? bestSign : 0;
    hit.nz = bestAxis === 2 ? bestSign : 0;
    return true;
  }
}

// ---------------------------------------------------------------------------
// Oyuncu vuruş kutuları (hitbox)
// ---------------------------------------------------------------------------

/** Vurulan bölge. */
export const HitPart = { None: 0, Head: 1, Body: 2, Legs: 3 } as const;
export type HitPart = (typeof HitPart)[keyof typeof HitPart];

/** Kafa küresinin yarıçapı (m). Telefonda nişan zor olduğu için hafif cömert. */
export const HEAD_RADIUS = 0.17;
/** Gövde kapsülünün yarıçapı (m). */
export const BODY_RADIUS = 0.3;

/** Eğilme oranına göre boy. */
export function bodyHeight(crouch: number): number {
  return PLAYER_HEIGHT + (CROUCH_HEIGHT - PLAYER_HEIGHT) * crouch;
}

/** Işın - küre: girişteki t (yoksa -1). */
function raySphere(ox: number, oy: number, oz: number, dx: number, dy: number, dz: number,
  cx: number, cy: number, cz: number, r: number): number {
  const lx = ox - cx, ly = oy - cy, lz = oz - cz;
  const b = lx * dx + ly * dy + lz * dz;
  const c = lx * lx + ly * ly + lz * lz - r * r;
  const disc = b * b - c;
  if (disc < 0) return -1;
  const t = -b - Math.sqrt(disc);
  return t >= 0 ? t : -1;
}

/** Işın - dikey kapsül (y0..y1 arası çizgi, yarıçap r): girişteki t (yoksa -1). */
function rayVCapsule(ox: number, oy: number, oz: number, dx: number, dy: number, dz: number,
  cx: number, y0: number, y1: number, cz: number, r: number): number {
  let best = -1;
  const lx = ox - cx, lz = oz - cz;
  const a = dx * dx + dz * dz;
  if (a > 1e-9) {
    const b = lx * dx + lz * dz;
    const c = lx * lx + lz * lz - r * r;
    const disc = b * b - a * c;
    if (disc >= 0) {
      const t = (-b - Math.sqrt(disc)) / a;
      if (t >= 0) {
        const y = oy + dy * t;
        if (y >= y0 && y <= y1) best = t;
      }
    }
  }
  const t0 = raySphere(ox, oy, oz, dx, dy, dz, cx, y0, cz, r);
  if (t0 >= 0 && (best < 0 || t0 < best)) best = t0;
  const t1 = raySphere(ox, oy, oz, dx, dy, dz, cx, y1, cz, r);
  if (t1 >= 0 && (best < 0 || t1 < best)) best = t1;
  return best;
}

export interface PlayerHit {
  t: number;
  part: HitPart;
}

/**
 * Işını bir oyuncunun vuruş kutularına karşı test eder.
 * Oyuncu konumu (px, py, pz) ayak tabanı merkezidir.
 */
export function rayPlayer(ox: number, oy: number, oz: number, dx: number, dy: number, dz: number,
  px: number, py: number, pz: number, crouch: number, maxT: number, out: PlayerHit): boolean {
  const h = bodyHeight(crouch);
  // Hızlı eleme: oyuncuyu saran küre
  const midY = py + h / 2;
  const reach = h / 2 + 0.4;
  const lx = px - ox, ly = midY - oy, lz = pz - oz;
  const proj = lx * dx + ly * dy + lz * dz;
  if (proj < -reach || proj > maxT + reach) return false;
  const d2 = lx * lx + ly * ly + lz * lz - proj * proj;
  if (d2 > reach * reach) return false;

  let bestT = maxT;
  let part: HitPart = HitPart.None;
  const headY = py + h - HEAD_RADIUS;
  const th = raySphere(ox, oy, oz, dx, dy, dz, px, headY, pz, HEAD_RADIUS);
  if (th >= 0 && th < bestT) { bestT = th; part = HitPart.Head; }
  const bodyTop = headY - HEAD_RADIUS - BODY_RADIUS * 0.6;
  const bodyBottom = py + BODY_RADIUS * 0.9;
  const tb = rayVCapsule(ox, oy, oz, dx, dy, dz, px, bodyBottom, bodyTop, pz, BODY_RADIUS);
  if (tb >= 0 && tb < bestT) {
    bestT = tb;
    const hy = oy + dy * tb;
    part = hy < py + h * 0.45 ? HitPart.Legs : HitPart.Body;
  }
  if (part === HitPart.None) return false;
  out.t = bestT;
  out.part = part;
  return true;
}
