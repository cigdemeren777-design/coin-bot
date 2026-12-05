/**
 * ETKİLEŞİMLİ EŞYALAR VE ÖZEL YAPILAR (çizim)
 *
 * - Cam: yarı saydam mavi panel; kırılınca kaybolur.
 * - Patlayıcı varil: kırmızı silindir + sarı uyarı şeridi; patlayınca kaybolur,
 *   bir süre sonra (sunucu söyleyince) yeniden belirir.
 * - Kapı: menteşe noktasında dönen ahşap kanat; açılıp kapanırken yumuşak döner.
 * - El merdiveni: iki dikme + basamaklar (metal).
 * - Rampa: eğik düz yüzey (çarpışması haritadaki görünmez basamaklardır).
 *
 * Eşyaların durumu sunucudan gelir (MatchState.props); bu sınıf yalnız çizer.
 */
import * as THREE from "three";
import { Mat, PropKind, type Ladder, type MapDef, type PropDef, type Slope } from "@siper/shared/maps/index";
import type { MaterialSet } from "./materials.ts";

/** Kapının açılma/kapanma hızı (radyan/sn). */
const DOOR_SPEED = 5;

interface PropView {
  def: PropDef;
  obj: THREE.Object3D;
  /** Kapı: şu anki ve hedef açı. */
  angle: number;
  target: number;
}

/** Varil malzemeleri (gövde kırmızı, şerit sarı, kapaklar koyu). */
function barrelMaterials(): THREE.Material[] {
  return [
    new THREE.MeshStandardMaterial({ color: 0xb3241c, metalness: 0.55, roughness: 0.45 }),
    new THREE.MeshStandardMaterial({ color: 0xe8b81c, metalness: 0.4, roughness: 0.5 }),
    new THREE.MeshStandardMaterial({ color: 0x5a1410, metalness: 0.6, roughness: 0.5 }),
  ];
}

/** Bir varil: gövde + iki sarı şerit + üst kapak. Taban (0,0,0)'da. */
function buildBarrel(mats: THREE.Material[], h: number, r: number): THREE.Group {
  const g = new THREE.Group();
  const body = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, 18), mats[0]);
  body.position.y = h / 2;
  g.add(body);
  for (const y of [h * 0.3, h * 0.72]) {
    const band = new THREE.Mesh(new THREE.CylinderGeometry(r * 1.03, r * 1.03, h * 0.08, 18), mats[1]);
    band.position.y = y;
    g.add(band);
  }
  const lid = new THREE.Mesh(new THREE.CylinderGeometry(r * 0.96, r * 0.96, 0.02, 18), mats[2]);
  lid.position.y = h + 0.01;
  g.add(lid);
  g.traverse((o) => { o.castShadow = true; o.receiveShadow = true; });
  return g;
}

/** El merdiveni geometrisi (dikmeler + basamaklar, tek geometri). */
function ladderGeometry(l: Ladder): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [];
  const top = l.max[1] - 0.6 + 0.5; // tepenin biraz üstüne taşar (tutunma yeri)
  const y0 = l.min[1];
  const h = top - y0;
  const alongX = l.side === "n" || l.side === "s";
  const a = alongX ? l.min[0] : l.min[2];
  const b = alongX ? l.max[0] : l.max[2];
  // Duvar yüzünden 0.1 m açıkta
  const c = l.side === "n" ? l.min[2] + 0.1 : l.side === "s" ? l.max[2] - 0.1 : l.side === "w" ? l.min[0] + 0.1 : l.max[0] - 0.1;
  const place = (g: THREE.BufferGeometry, u: number, y: number) => {
    if (alongX) g.translate(u, y, c); else { g.rotateY(Math.PI / 2); g.translate(c, y, u); }
    parts.push(g);
  };
  // Dikmeler
  for (const u of [a + 0.04, b - 0.04]) place(new THREE.BoxGeometry(0.06, h, 0.06), u, y0 + h / 2);
  // Basamaklar (her 0.3 m)
  for (let y = y0 + 0.3; y < top - 0.05; y += 0.3) place(new THREE.BoxGeometry(b - a - 0.08, 0.04, 0.04), (a + b) / 2, y);
  return mergeSimple(parts);
}

/** Rampa: dolu kama (yan yüzleri kapalı, altı boşluk göstermez). */
function slopeMesh(s: Slope, mat: THREE.Material): THREE.Mesh {
  const dx = s.to[0] - s.from[0], dy = s.to[1] - s.from[1], dz = s.to[2] - s.from[2];
  const run = Math.hypot(dx, dz);
  // Kesit üçgeni (x: ileri, y: yukarı), genişlik boyunca uzatılır
  const shape = new THREE.Shape([new THREE.Vector2(0, 0), new THREE.Vector2(run, 0), new THREE.Vector2(run, dy)]);
  const geo = new THREE.ExtrudeGeometry(shape, { depth: s.width, bevelEnabled: false });
  geo.translate(0, 0, -s.width / 2);
  // Doku 2 m'de bir tekrar etsin (ExtrudeGeometry UV'leri metre cinsinden)
  const uv = geo.getAttribute("uv");
  for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) / 2, uv.getY(i) / 2);
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.set(s.from[0], s.from[1] + 0.005, s.from[2]);
  // Yerel +X, rampanın yükseldiği yöne
  mesh.rotation.y = Math.atan2(-dz, dx);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

/** Birkaç BoxGeometry'yi tek geometride birleştirir. */
function mergeSimple(geos: THREE.BufferGeometry[]): THREE.BufferGeometry {
  const pos: number[] = [], nrm: number[] = [], idx: number[] = [];
  for (const g of geos) {
    const base = pos.length / 3;
    const p = g.getAttribute("position"), n = g.getAttribute("normal");
    for (let i = 0; i < p.count; i++) { pos.push(p.getX(i), p.getY(i), p.getZ(i)); nrm.push(n.getX(i), n.getY(i), n.getZ(i)); }
    const ind = g.getIndex()!;
    for (let i = 0; i < ind.count; i++) idx.push(base + ind.getX(i));
    g.dispose();
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  out.setAttribute("normal", new THREE.Float32BufferAttribute(nrm, 3));
  out.setIndex(idx);
  out.computeBoundingSphere();
  return out;
}

export class PropsView {
  readonly root = new THREE.Group();
  private views: PropView[] = [];
  private own: THREE.Material[] = [];

  constructor(map: MapDef, mats: MaterialSet) {
    this.root.name = "props";
    const glassMat = new THREE.MeshStandardMaterial({
      color: 0x9fc4d8, metalness: 0.2, roughness: 0.05, transparent: true, opacity: 0.32, depthWrite: false, side: THREE.DoubleSide,
    });
    const frameMat = new THREE.MeshStandardMaterial({ color: 0x3a3a3a, metalness: 0.5, roughness: 0.6 });
    const bMats = barrelMaterials();
    const wood = mats.byMat.get(Mat.Wood) ?? new THREE.MeshStandardMaterial({ color: 0x8a6440 });
    const metal = mats.byMat.get(Mat.Metal) ?? new THREE.MeshStandardMaterial({ color: 0x777777, metalness: 0.6 });
    this.own.push(glassMat, frameMat, ...bMats);

    for (const def of map.props) {
      const [x0, y0, z0] = def.box.min, [x1, y1, z1] = def.box.max;
      const sx = x1 - x0, sy = y1 - y0, sz = z1 - z0;
      let obj: THREE.Object3D;
      if (def.kind === PropKind.Glass) {
        const g = new THREE.Group();
        const pane = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), glassMat);
        pane.renderOrder = 2;
        g.add(pane);
        // İnce çerçeve (alt + üst)
        for (const y of [-sy / 2, sy / 2]) {
          const f = new THREE.Mesh(new THREE.BoxGeometry(sx + 0.02, 0.04, sz + 0.02), frameMat);
          f.position.y = y;
          g.add(f);
        }
        g.position.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
        obj = g;
      } else if (def.kind === PropKind.Barrel) {
        obj = buildBarrel(bMats, sy, Math.min(sx, sz) / 2);
        obj.position.set((x0 + x1) / 2, y0, (z0 + z1) / 2);
      } else {
        // Kapı: pivot menteşede, kanat kapalı kutuyu doldurur
        const pivot = new THREE.Group();
        const [hx, hz] = def.hinge ?? [x0, z0];
        pivot.position.set(hx, y0, hz);
        const leaf = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), wood);
        leaf.position.set((x0 + x1) / 2 - hx, sy / 2, (z0 + z1) / 2 - hz);
        leaf.castShadow = true;
        leaf.receiveShadow = true;
        // Kapı kolu
        const knob = new THREE.Mesh(new THREE.SphereGeometry(0.04, 8, 6), metal);
        const alongX = sx > sz;
        const farX = alongX ? ((x0 + x1) / 2 - hx) * 1.75 : 0, farZ = alongX ? 0 : ((z0 + z1) / 2 - hz) * 1.75;
        knob.position.set(farX, 1.0, farZ);
        knob.scale.set(alongX ? 1 : 3.2, 1, alongX ? 3.2 : 1);
        pivot.add(leaf, knob);
        obj = pivot;
      }
      if (def.kind !== PropKind.Door) obj.traverse((o) => { o.castShadow = def.kind !== PropKind.Glass; o.receiveShadow = true; });
      this.root.add(obj);
      this.views.push({ def, obj, angle: 0, target: 0 });
    }

    for (const l of map.ladders) {
      const m = new THREE.Mesh(ladderGeometry(l), metal);
      m.castShadow = true;
      this.root.add(m);
    }
    for (const s of map.slopes) this.root.add(slopeMesh(s, mats.byMat.get(s.mat) ?? metal));
  }

  /**
   * Eşya durumunu uygula. `instant`: animasyonsuz (ilk yükleme / yeniden bağlanma).
   */
  setState(i: number, state: number, instant = false): void {
    const v = this.views[i];
    if (!v) return;
    if (v.def.kind === PropKind.Door) {
      v.target = state ? (v.def.openAngle ?? Math.PI / 2) : 0;
      if (instant) { v.angle = v.target; v.obj.rotation.y = v.angle; }
    } else {
      v.obj.visible = state === 0;
    }
  }

  /** Kapı animasyonları. */
  update(dt: number): void {
    for (const v of this.views) {
      if (v.angle === v.target) continue;
      const d = v.target - v.angle;
      const step = DOOR_SPEED * dt;
      v.angle = Math.abs(d) <= step ? v.target : v.angle + Math.sign(d) * step;
      v.obj.rotation.y = v.angle;
    }
  }

  /** Eşyanın merkezi (efekt ve ses için). */
  center(i: number): { x: number; y: number; z: number } | null {
    const d = this.views[i]?.def;
    if (!d) return null;
    return { x: (d.box.min[0] + d.box.max[0]) / 2, y: (d.box.min[1] + d.box.max[1]) / 2, z: (d.box.min[2] + d.box.max[2]) / 2 };
  }

  kind(i: number): number {
    return this.views[i]?.def.kind ?? 0;
  }

  /** Yalnız bu sınıfa ait geometri ve malzemeleri boşalt (harita malzemeleri paylaşımlı). */
  dispose(): void {
    this.root.removeFromParent();
    this.root.traverse((o) => (o as THREE.Mesh).geometry?.dispose());
    for (const m of this.own) m.dispose();
  }
}
