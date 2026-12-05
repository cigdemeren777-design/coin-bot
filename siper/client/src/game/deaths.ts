/**
 * ÖLÜM AYRINTILARI: düşen silahlar ve ölüm türü.
 *
 * - Bir oyuncu ölünce elindeki silah yere düşer: hafifçe savrulur, döner,
 *   yerde seker ve yan yatıp durur. Birkaç saniye sonra kaybolur.
 *   Fizik basit tutuldu (tek kutu, yerçekimi, sekme), harita çarpışmasını kullanır.
 * - Ölüm türü (kafadan, patlama, bıçak, normal) karakterin nasıl düşeceğini belirler.
 */
import * as THREE from "three";
import type { CollisionWorld } from "@siper/shared/physics";

/** Ölüm türleri: karakterin düşüşünü etkiler. */
export const DEATH_NORMAL = 0;
export const DEATH_HEAD = 1;
export const DEATH_BLAST = 2;
export const DEATH_MELEE = 3;

/** Ölüm bilgisi: düşüş yönü (öldürenden uzağa, birim vektör), türü ve savrulma mesafesi (m). */
export interface DeathInfo {
  dirX: number; dirZ: number;
  kind: number;
  knock: number;
}

/** Ölüm türüne göre savrulma mesafesi (m). Ağır silahlar (pompalı, keskin nişancı) daha çok iter. */
export function knockOf(kind: number, heavy: boolean): number {
  if (kind === DEATH_BLAST) return 1.5;
  if (kind === DEATH_MELEE) return 0.15;
  if (kind === DEATH_HEAD) return heavy ? 0.35 : 0.12;
  return heavy ? 0.6 : 0.28;
}

/**
 * Düşüş yönü seçimi: istenen yönde yakında duvar varsa (karakter duvarın içine
 * yığılmasın diye) sırayla ±45°, ±90°, ±135° döndürülmüş yönler denenir.
 */
export function freeFallDir(world: CollisionWorld, hit: Parameters<CollisionWorld["raycast"]>[7], x: number, y: number, z: number, dx: number, dz: number, need = 1.7): [number, number] {
  const len = Math.hypot(dx, dz) || 1;
  dx /= len; dz /= len;
  let best: [number, number] = [dx, dz], bestFree = -1;
  for (const a of [0, 0.785, -0.785, 1.571, -1.571, 2.356, -2.356, Math.PI]) {
    const c = Math.cos(a), s = Math.sin(a);
    const rx = dx * c - dz * s, rz = dx * s + dz * c;
    // Bel ve göğüs hizasından bak (alçak sandık da sayılsın)
    let free = need;
    for (const h of [0.4, 1.0]) {
      if (world.raycast(x, y + h, z, rx, 0, rz, need, hit)) free = Math.min(free, hit.t);
    }
    if (free >= need) return [rx, rz];
    if (free > bestFree) { bestFree = free; best = [rx, rz]; }
  }
  return best;
}

interface Drop {
  obj: THREE.Object3D;
  vel: THREE.Vector3;
  spin: THREE.Vector3;
  age: number;
  resting: boolean;
  /** Yerde yatarken hangi yana yatacağı (±1). */
  side: number;
}

/** Düşen silahın yerde kalma süresi (sn) ve aynı anda en fazla sayı. */
const DROP_LIFE = 9;
const MAX_DROPS = 10;
const GRAV = 14;
const HALF = 0.06;

export class DroppedGuns {
  private list: Drop[] = [];
  private body = { x: 0, y: 0, z: 0 };
  private q = new THREE.Quaternion();
  private e = new THREE.Euler(0, 0, 0, "YXZ");

  constructor(private scene: THREE.Scene, private world: CollisionWorld) {}

  setWorld(world: CollisionWorld): void {
    this.world = world;
    this.clear();
  }

  /** Elden düşen silah: `obj` dünya konumunda hazır gelir; (dirX, dirZ) savrulma yönü. */
  add(obj: THREE.Object3D, dirX: number, dirZ: number, kind: number): void {
    if (this.list.length >= MAX_DROPS) this.remove(0);
    const push = kind === DEATH_BLAST ? 5 : 1.2;
    const vel = new THREE.Vector3(dirX * push + (Math.random() - 0.5) * 0.8, kind === DEATH_BLAST ? 4 : 1.2 + Math.random(), dirZ * push + (Math.random() - 0.5) * 0.8);
    const spin = new THREE.Vector3((Math.random() - 0.5) * 8, (Math.random() - 0.5) * 6, (Math.random() - 0.5) * 8);
    obj.traverse((o) => { o.castShadow = true; });
    this.scene.add(obj);
    this.list.push({ obj, vel, spin, age: 0, resting: false, side: Math.random() < 0.5 ? 1 : -1 });
  }

  clear(): void {
    while (this.list.length) this.remove(0);
  }

  private remove(i: number): void {
    this.list[i].obj.removeFromParent();
    this.list.splice(i, 1);
  }

  update(dt: number): void {
    dt = Math.min(dt, 0.05);
    for (let i = this.list.length - 1; i >= 0; i--) {
      const d = this.list[i];
      d.age += dt;
      if (d.age > DROP_LIFE) { this.remove(i); continue; }
      const o = d.obj;
      // Son saniyede yere gömülerek kaybolur (birden yok olmasın)
      if (d.age > DROP_LIFE - 1) { o.position.y -= dt * 0.15; continue; }
      if (d.resting) continue;
      d.vel.y -= GRAV * dt;
      const b = this.body;
      b.x = o.position.x; b.y = o.position.y - HALF; b.z = o.position.z;
      const dx = d.vel.x * dt, dy = d.vel.y * dt, dz = d.vel.z * dt;
      const mx = this.world.sweepX(b, HALF, HALF * 2, dx);
      const mz = this.world.sweepZ(b, HALF, HALF * 2, dz);
      const my = this.world.sweepY(b, HALF, HALF * 2, dy);
      o.position.set(b.x, b.y + HALF, b.z);
      if (Math.abs(mx - dx) > 1e-6) d.vel.x *= -0.3;
      if (Math.abs(mz - dz) > 1e-6) d.vel.z *= -0.3;
      const ground = Math.abs(my - dy) > 1e-6 && d.vel.y < 0;
      if (ground) {
        // Yere çarptı: seker, sürtünmeyle yavaşlar, dönüşü azalır
        d.vel.y = -d.vel.y * 0.25;
        d.vel.x *= 0.5; d.vel.z *= 0.5;
        d.spin.multiplyScalar(0.4);
        if (Math.abs(d.vel.y) < 0.6 && Math.hypot(d.vel.x, d.vel.z) < 0.4) d.vel.y = 0;
      }
      if (ground && d.vel.y === 0) {
        // Durdu: yan yatmış hale yumuşakça otursun (yönünü koru)
        this.e.setFromQuaternion(o.quaternion, "YXZ");
        this.e.set(0, this.e.y, (Math.PI / 2) * d.side, "YXZ");
        this.q.setFromEuler(this.e);
        o.quaternion.slerp(this.q, 1);
        o.position.y -= 0.02;
        d.resting = true;
        continue;
      }
      o.rotation.x += d.spin.x * dt;
      o.rotation.y += d.spin.y * dt;
      o.rotation.z += d.spin.z * dt;
    }
  }
}
