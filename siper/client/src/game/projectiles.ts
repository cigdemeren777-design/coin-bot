/**
 * FIRLATILAN CİSİMLERİN GÖRÜNÜMÜ (el bombası, sis/flaş bombası, bıçak) ve ZIRH YELEKLERİ
 *
 * Cisimler sunucuyla aynı `stepProjectile` fonksiyonuyla, aynı sabit adımla
 * ilerletilir; böylece ekranda sunucudakiyle aynı yolu izler. Patlama yerini
 * sunucu bildirir (`projEnd`).
 */
import * as THREE from "three";
import type { CollisionWorld } from "@siper/shared/physics";
import { DT } from "@siper/shared/constants";
import { THROW_FLASH, THROW_KNIFE, THROW_SMOKE } from "@siper/shared/sim";
import { fuseOf, KNIFE_LIFETIME, newProjectile, PE_BOUNCE, PE_STUCK, stepProjectile, type Projectile } from "@siper/shared/projectile";

interface Item {
  p: Projectile;
  mesh: THREE.Object3D;
  /** Çizim için önceki adım konumu (adımlar arası yumuşatma). */
  px: number; py: number; pz: number;
  spin: number;
}

export interface ProjectileEvents {
  bounce(x: number, y: number, z: number): void;
  stuck(x: number, y: number, z: number): void;
}

export class ProjectileView {
  private items = new Map<string, Item>();
  private acc = 0;
  private grenadeGeo: THREE.Group;
  private knifeGeo: THREE.Group;
  private smokeGeo: THREE.Group;
  private flashGeo: THREE.Group;
  private v = new THREE.Vector3();

  constructor(private scene: THREE.Scene, private world: CollisionWorld, private ev: ProjectileEvents) {
    // El bombası: yeşil gövde + metal üst + mandal
    const g = new THREE.Group();
    const body = new THREE.Mesh(new THREE.SphereGeometry(0.045, 12, 10), new THREE.MeshStandardMaterial({ color: 0x3d4a2c, roughness: 0.7 }));
    body.scale.set(1, 1.2, 1);
    const metal = new THREE.MeshStandardMaterial({ color: 0x777b80, metalness: 0.9, roughness: 0.35 });
    const top = new THREE.Mesh(new THREE.CylinderGeometry(0.016, 0.02, 0.03, 8), metal);
    top.position.y = 0.06;
    const lever = new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.07, 0.008), metal);
    lever.position.set(0.03, 0.035, 0);
    g.add(body, top, lever);
    g.traverse((o) => { o.castShadow = true; });
    this.grenadeGeo = g;
    // Bıçak: sap + parlak ağız (ileri = -Z)
    const k = new THREE.Group();
    const handle = new THREE.Mesh(new THREE.BoxGeometry(0.025, 0.03, 0.1), new THREE.MeshStandardMaterial({ color: 0x2a2826, roughness: 0.8 }));
    handle.position.z = 0.05;
    const blade = new THREE.Mesh(new THREE.BoxGeometry(0.004, 0.03, 0.15), new THREE.MeshStandardMaterial({ color: 0xc8ccd2, metalness: 1, roughness: 0.2 }));
    blade.position.z = -0.075;
    k.add(handle, blade);
    this.knifeGeo = k;
    // Sis bombası: gri-yeşil silindir, beyaz şerit; flaş bombası: açık gri, delikli görünümlü koyu bantlar
    const can = (color: number, band: number) => {
      const c = new THREE.Group();
      const shell = new THREE.Mesh(new THREE.CylinderGeometry(0.032, 0.032, 0.11, 12), new THREE.MeshStandardMaterial({ color, roughness: 0.6, metalness: 0.3 }));
      const b = new THREE.MeshStandardMaterial({ color: band, roughness: 0.5 });
      const b1 = new THREE.Mesh(new THREE.CylinderGeometry(0.0335, 0.0335, 0.016, 12), b);
      b1.position.y = 0.02;
      const b2 = b1.clone();
      b2.position.y = -0.025;
      const cap = top.clone();
      cap.position.y = 0.066;
      const lv = lever.clone();
      lv.position.set(0.034, 0.03, 0);
      c.add(shell, b1, b2, cap, lv);
      c.traverse((o) => { o.castShadow = true; });
      return c;
    };
    this.smokeGeo = can(0x5d6650, 0xe8e8e0);
    this.flashGeo = can(0xb4b8bc, 0x2a2c30);
  }

  /** Bomba türüne göre model. */
  private modelOf(kind: number): THREE.Group {
    return kind === THROW_KNIFE ? this.knifeGeo : kind === THROW_SMOKE ? this.smokeGeo : kind === THROW_FLASH ? this.flashGeo : this.grenadeGeo;
  }

  setWorld(world: CollisionWorld): void {
    this.world = world;
    this.clear();
  }

  /** Ön ısıtma için örnek modeller (bombalar, bıçak). */
  samples(): THREE.Object3D[] {
    return [this.grenadeGeo.clone(), this.knifeGeo.clone(), this.smokeGeo.clone(), this.flashGeo.clone()];
  }

  /** Yeni cisim (kendi atışımız veya sunucudan gelen başkasının atışı). */
  spawn(id: string, owner: string, kind: number, x: number, y: number, z: number, vx: number, vy: number, vz: number): void {
    if (this.items.has(id)) return;
    const p = newProjectile(id, owner, kind, x, y, z, vx, vy, vz);
    const mesh = this.modelOf(kind).clone();
    mesh.position.set(x, y, z);
    this.scene.add(mesh);
    this.items.set(id, { p, mesh, px: x, py: y, pz: z, spin: Math.random() * 6 });
  }

  /** Sunucu cismin bittiğini bildirdi (patlama/oyuncuya saplanma). */
  remove(id: string): void {
    const it = this.items.get(id);
    if (!it) return;
    it.mesh.removeFromParent();
    this.items.delete(id);
  }

  clear(): void {
    for (const it of this.items.values()) it.mesh.removeFromParent();
    this.items.clear();
  }

  update(dt: number): void {
    if (this.items.size === 0) { this.acc = 0; return; }
    this.acc += dt;
    let steps = 0;
    while (this.acc >= DT && steps < 5) {
      this.acc -= DT;
      steps++;
      for (const [id, it] of this.items) {
        it.px = it.p.x; it.py = it.p.y; it.pz = it.p.z;
        const r = stepProjectile(it.p, DT, this.world);
        if (r === PE_BOUNCE) this.ev.bounce(it.p.x, it.p.y, it.p.z);
        else if (r === PE_STUCK) this.ev.stuck(it.p.x, it.p.y, it.p.z);
        // Sunucunun mesajı gecikirse diye güvenlik süresi
        const life = it.p.kind === THROW_KNIFE ? KNIFE_LIFETIME : fuseOf(it.p.kind) + 1;
        if (it.p.age > life) this.remove(id);
      }
    }
    const a = this.acc / DT;
    for (const it of this.items.values()) {
      const p = it.p;
      it.mesh.position.set(it.px + (p.x - it.px) * a, it.py + (p.y - it.py) * a, it.pz + (p.z - it.pz) * a);
      if (p.kind !== THROW_KNIFE) {
        const sp = Math.hypot(p.vx, p.vz);
        it.spin += dt * sp * 3;
        it.mesh.rotation.set(it.spin, it.spin * 0.6, 0);
      } else if (!p.stuck) {
        // Bıçak uçarken ucunu yöne çevirip kendi etrafında döner
        this.v.set(p.x + p.vx, p.y + p.vy, p.z + p.vz);
        it.mesh.lookAt(this.v);
        it.mesh.rotateY(Math.PI);
        it.spin += dt * 20;
        it.mesh.rotateZ(it.spin);
      }
    }
  }
}

/** Zırh yelekleri: yerde dönen yelek + parlak halka. */
export class PickupView {
  private items: THREE.Group[] = [];
  private proto: THREE.Group;

  constructor(private scene: THREE.Scene) {
    const g = new THREE.Group();
    const vestMat = new THREE.MeshStandardMaterial({ color: 0x3c4a5c, roughness: 0.7 });
    const strap = new THREE.MeshStandardMaterial({ color: 0x1e2226, roughness: 0.8 });
    const front = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.48, 0.1), vestMat);
    front.position.set(0, 0.24, 0.07);
    const back = front.clone();
    back.position.z = -0.07;
    const sideL = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.3, 0.2), strap);
    sideL.position.set(0.2, 0.18, 0);
    const sideR = sideL.clone();
    sideR.position.x = -0.2;
    const pocket = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.12, 0.04), strap);
    pocket.position.set(-0.1, 0.12, 0.13);
    const pocket2 = pocket.clone();
    pocket2.position.x = 0.1;
    // Omuz askıları (yelek olduğu uzaktan anlaşılsın)
    const shoulderL = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.05, 0.24), vestMat);
    shoulderL.position.set(0.13, 0.5, 0);
    const shoulderR = shoulderL.clone();
    shoulderR.position.x = -0.13;
    const vest = new THREE.Group();
    vest.add(front, back, sideL, sideR, pocket, pocket2, shoulderL, shoulderR);
    vest.scale.setScalar(1.25);
    vest.position.y = 0.2;
    vest.traverse((o) => { o.castShadow = true; });
    const ring = new THREE.Mesh(
      new THREE.RingGeometry(0.45, 0.6, 32),
      new THREE.MeshBasicMaterial({ color: 0x5ab4ff, transparent: true, opacity: 0.55, depthWrite: false, side: THREE.DoubleSide }),
    );
    ring.rotation.x = -Math.PI / 2;
    ring.position.y = 0.03;
    g.add(vest, ring);
    this.proto = g;
  }

  /** Harita değişince yelek noktalarını kurar. */
  setPoints(points: ReadonlyArray<{ x: number; y: number; z: number }>): void {
    for (const it of this.items) it.removeFromParent();
    this.items = points.map((p) => {
      const g = this.proto.clone();
      g.position.set(p.x, p.y, p.z);
      this.scene.add(g);
      return g;
    });
  }

  update(time: number, active: (i: number) => boolean): void {
    this.items.forEach((g, i) => {
      g.visible = active(i);
      if (!g.visible) return;
      const vest = g.children[0];
      vest.rotation.y = time * 1.2;
      vest.position.y = 0.2 + Math.sin(time * 2.5 + i) * 0.06;
    });
  }
}
