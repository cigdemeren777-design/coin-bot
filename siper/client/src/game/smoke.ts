/**
 * SİS BULUTU GÖRÜNÜMÜ ve FLAŞ BEYAZLIĞI
 *
 * Sis: her bulut, kameraya dönük ~22 yumuşak "duman topağı"ndan (sprite) oluşur.
 * Topaklar yavaşça büyür, kendi etrafında döner, hafifçe yükselir; süre bitince
 * incelip kaybolur. Kamera bulutun içindeyse ekran ayrıca grileşir (içeriden de
 * dışarısı görünmez). Görüş kesme hesabı `@siper/shared/tactical` içindedir.
 *
 * Flaş: ekranı kaplayan beyaz katman; ilk kısımda tam beyaz, sonra yavaşça açılır.
 */
import * as THREE from "three";
import { SMOKE_DURATION, smokeRadius, type Smoke } from "@siper/shared/tactical";

/** Bir buluttaki topak sayısı (düşük grafik ayarında daha az). */
const PUFFS = 22;
const PUFFS_LOW = 12;

interface Cloud extends Smoke {
  group: THREE.Group;
  mat: THREE.SpriteMaterial[];
  /** Her topağın bulut içindeki yönü (birim küre üstünde, yassı) ve kendi hızı. */
  dirs: { x: number; y: number; z: number; spin: number; size: number; shade: number }[];
}

/** Yumuşak kenarlı duman dokusu (tuvalde çizilir: harici dosya yok). */
function puffTexture(): THREE.Texture {
  const size = 128;
  const c = document.createElement("canvas");
  c.width = c.height = size;
  const g = c.getContext("2d")!;
  // Rastgele, üst üste binen yumuşak lekeler: topak topak, dalgalı kenarlı duman
  // (sabit tohum: her açılışta aynı doku)
  let seed = 7;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  for (let i = 0; i < 26; i++) {
    const a = rnd() * Math.PI * 2;
    const r = Math.sqrt(rnd()) * size * 0.2;
    const x = size / 2 + Math.cos(a) * r, y = size / 2 + Math.sin(a) * r;
    const rad = size * (0.12 + rnd() * 0.18);
    const grd = g.createRadialGradient(x, y, 0, x, y, rad);
    const al = 0.18 + rnd() * 0.22;
    // Lekelerin bir kısmı biraz koyu: dumanda gölgeli kıvrımlar
    const v = Math.round(200 + rnd() * 55);
    grd.addColorStop(0, `rgba(${v},${v},${v},${al})`);
    grd.addColorStop(0.65, `rgba(${v},${v},${v},${al * 0.4})`);
    grd.addColorStop(1, `rgba(${v},${v},${v},0)`);
    g.fillStyle = grd;
    g.fillRect(0, 0, size, size);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

export class SmokeView {
  /** Etkin bulutlar (görüş kesme hesabı da bu listeyi kullanır). */
  readonly list: Cloud[] = [];
  private tex = puffTexture();
  private color = new THREE.Color(0xc9ccd0);
  private veil = document.getElementById("smoke-veil");
  private flashEl = document.getElementById("flash-veil");
  private flashT = 0;
  private flashDur = 0;

  constructor(private scene: THREE.Scene, private low = false) {}

  /** Gece dumanı daha koyu görünür (sprite ışıktan etkilenmez, rengi elle ayarlanır). */
  setLook(night: boolean, low: boolean): void {
    this.color.set(night ? 0x4a4f58 : 0xc9ccd0);
    this.low = low;
    // Bulutun içinden bakınca görülen renk de gece koyu
    if (this.veil) this.veil.style.background = night ? "rgba(46,50,58,0.98)" : "";
    for (const c of this.list) c.mat.forEach((m, i) => m.color.copy(this.color).multiplyScalar(c.dirs[i].shade));
  }

  /** Yeni bulut (sis bombası patladı). */
  add(x: number, y: number, z: number, now: number): void {
    const group = new THREE.Group();
    group.position.set(x, y, z);
    const n = this.low ? PUFFS_LOW : PUFFS;
    const mat: THREE.SpriteMaterial[] = [];
    const dirs: Cloud["dirs"] = [];
    for (let i = 0; i < n; i++) {
      // Yarım küreye yakın dağılım: çoğu yerden yukarı, yanlara geniş
      const a = Math.random() * Math.PI * 2;
      const up = Math.random() * 0.9;
      const h = Math.sqrt(1 - up * up);
      const k = 0.35 + Math.random() * 0.65;
      dirs.push({ x: Math.cos(a) * h * k, y: up * k * 0.8, z: Math.sin(a) * h * k, spin: (Math.random() - 0.5) * 0.4, size: 0.8 + Math.random() * 0.5, shade: 0.78 + up * 0.22 + Math.random() * 0.08 });
      const m = new THREE.SpriteMaterial({ map: this.tex, transparent: true, depthWrite: false, opacity: 0, rotation: Math.random() * 6 });
      m.color.copy(this.color).multiplyScalar(dirs[i].shade);
      mat.push(m);
      group.add(new THREE.Sprite(m));
    }
    this.scene.add(group);
    this.list.push({ x, y, z, t0: now, group, mat, dirs });
  }

  /** Harita değişti / maç bitti. */
  clear(): void {
    for (const c of this.list) this.disposeCloud(c);
    this.list.length = 0;
    if (this.veil) this.veil.style.opacity = "0";
  }

  /** Flaş: ekran `dur` saniye beyazlaşır (en güçlüsü uygulanır). */
  flash(dur: number): void {
    if (dur <= 0) return;
    const left = this.flashDur - this.flashT;
    if (dur < left) return;
    this.flashT = 0;
    this.flashDur = dur;
  }

  /** Ölünce/yeniden doğunca flaş biter. */
  clearFlash(): void {
    this.flashDur = this.flashT = 0;
    if (this.flashEl) this.flashEl.style.opacity = "0";
  }

  update(dt: number, now: number, cam: THREE.Vector3): void {
    // Flaş katmanı: süresinin ilk ~%45'i tam beyaz, sonra yumuşakça açılır
    if (this.flashDur > 0) {
      this.flashT += dt;
      const k = this.flashT / this.flashDur;
      const op = k >= 1 ? 0 : k < 0.45 ? 1 : 1 - (k - 0.45) / 0.55;
      if (this.flashEl) this.flashEl.style.opacity = (op * op * (3 - 2 * op)).toFixed(3);
      if (k >= 1) this.flashDur = this.flashT = 0;
    }
    let inside = 0;
    for (let i = this.list.length - 1; i >= 0; i--) {
      const c = this.list[i];
      const age = now - c.t0;
      if (age >= SMOKE_DURATION) { this.disposeCloud(c); this.list.splice(i, 1); continue; }
      const r = smokeRadius(c, now);
      const fade = Math.min(1, age / 0.4) * Math.min(1, (SMOKE_DURATION - age) / 2.5);
      c.group.children.forEach((s, j) => {
        const d = c.dirs[j];
        // Topaklar dışa yayılır, zamanla biraz yükselir
        s.position.set(d.x * r, 0.5 + d.y * r + age * 0.04, d.z * r);
        const sz = (1 + r * 0.6) * d.size;
        s.scale.set(sz, sz, 1);
        const m = c.mat[j];
        m.rotation += d.spin * dt;
        m.opacity = 0.95 * fade;
      });
      // Kamera bulutun içinde mi? (bulut merkezi biraz yukarıda)
      const dx = cam.x - c.x, dy = cam.y - (c.y + r * 0.45), dz = cam.z - c.z;
      const dist = Math.hypot(dx, dy, dz);
      const k = r > 0.5 && dist < r ? Math.min(1, (1 - dist / r) * 2.2) * fade : 0;
      inside = Math.max(inside, k);
      // Tam içindeyken ekranı gri perde kapatır: topakları çizmeye gerek yok (telefonda ağır)
      c.group.visible = k < 0.97;
    }
    if (this.veil) this.veil.style.opacity = inside.toFixed(3);
  }

  private disposeCloud(c: Cloud): void {
    c.group.removeFromParent();
    for (const m of c.mat) m.dispose();
  }
}
