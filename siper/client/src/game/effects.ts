/**
 * EFEKTLER: iz mermisi (tracer), isabet parçacıkları, mermi delikleri (decal),
 * kovanlar ve namlu ağzı ışığı.
 *
 * Hepsi önceden ayrılmış havuzlardan kullanılır: oyun sırasında yeni nesne
 * oluşturulmaz (telefonda takılma/çöp toplama duraksamasını önler).
 */
import * as THREE from "three";
import { Surface } from "@siper/shared/maps/index";
import type { CollisionWorld, RayHit } from "@siper/shared/physics";
import { newRayHit } from "@siper/shared/physics";

// ---------------------------------------------------------------------------
// Parçacıklar
// ---------------------------------------------------------------------------

/** Tek bir çizim çağrısıyla yüzlerce parçacık (nokta sprite). */
class Particles {
  readonly points: THREE.Points;
  private n: number;
  private next = 0;
  private pos: Float32Array;
  private col: Float32Array;
  private alpha: Float32Array;
  private size: Float32Array;
  private vel: Float32Array;
  private life: Float32Array;
  private maxLife: Float32Array;
  private grow: Float32Array;
  private grav: Float32Array;
  private drag: Float32Array;
  private a0: Float32Array;
  private geo: THREE.BufferGeometry;
  readonly material: THREE.ShaderMaterial;

  constructor(count: number, additive: boolean) {
    this.n = count;
    this.pos = new Float32Array(count * 3);
    this.col = new Float32Array(count * 3);
    this.alpha = new Float32Array(count);
    this.size = new Float32Array(count);
    this.vel = new Float32Array(count * 3);
    this.life = new Float32Array(count);
    this.maxLife = new Float32Array(count);
    this.grow = new Float32Array(count);
    this.grav = new Float32Array(count);
    this.drag = new Float32Array(count);
    this.a0 = new Float32Array(count);
    this.geo = new THREE.BufferGeometry();
    this.geo.setAttribute("position", new THREE.BufferAttribute(this.pos, 3).setUsage(THREE.DynamicDrawUsage));
    this.geo.setAttribute("color", new THREE.BufferAttribute(this.col, 3).setUsage(THREE.DynamicDrawUsage));
    this.geo.setAttribute("alpha", new THREE.BufferAttribute(this.alpha, 1).setUsage(THREE.DynamicDrawUsage));
    this.geo.setAttribute("size", new THREE.BufferAttribute(this.size, 1).setUsage(THREE.DynamicDrawUsage));
    this.geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e5);
    this.material = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending,
      uniforms: { uScale: { value: 500 } },
      vertexShader: /* glsl */ `
        attribute float alpha;
        attribute float size;
        attribute vec3 color;
        varying vec3 vColor;
        varying float vAlpha;
        uniform float uScale;
        void main() {
          vColor = color;
          vAlpha = alpha;
          vec4 mv = modelViewMatrix * vec4(position, 1.0);
          gl_PointSize = size * uScale / max(0.1, -mv.z);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: /* glsl */ `
        varying vec3 vColor;
        varying float vAlpha;
        void main() {
          vec2 c = gl_PointCoord - 0.5;
          float d = dot(c, c) * 4.0;
          if (d > 1.0) discard;
          gl_FragColor = vec4(vColor, vAlpha * (1.0 - d));
          #include <colorspace_fragment>
        }`,
    });
    this.points = new THREE.Points(this.geo, this.material);
    this.points.frustumCulled = false;
  }

  /** Bir parçacık yayar. Renk doğrusal (linear) RGB. */
  emit(x: number, y: number, z: number, vx: number, vy: number, vz: number,
    r: number, g: number, b: number, a: number, size: number, life: number,
    grow = 0, grav = 0, drag = 0): void {
    const i = this.next;
    this.next = (this.next + 1) % this.n;
    this.pos[i * 3] = x; this.pos[i * 3 + 1] = y; this.pos[i * 3 + 2] = z;
    this.vel[i * 3] = vx; this.vel[i * 3 + 1] = vy; this.vel[i * 3 + 2] = vz;
    this.col[i * 3] = r; this.col[i * 3 + 1] = g; this.col[i * 3 + 2] = b;
    this.alpha[i] = a; this.a0[i] = a;
    this.size[i] = size;
    this.life[i] = life; this.maxLife[i] = life;
    this.grow[i] = grow; this.grav[i] = grav; this.drag[i] = drag;
  }

  update(dt: number): void {
    let any = false;
    for (let i = 0; i < this.n; i++) {
      if (this.life[i] <= 0) continue;
      any = true;
      this.life[i] -= dt;
      if (this.life[i] <= 0) { this.alpha[i] = 0; this.size[i] = 0; continue; }
      const dk = Math.max(0, 1 - this.drag[i] * dt);
      this.vel[i * 3] *= dk; this.vel[i * 3 + 1] = this.vel[i * 3 + 1] * dk - this.grav[i] * dt; this.vel[i * 3 + 2] *= dk;
      this.pos[i * 3] += this.vel[i * 3] * dt;
      this.pos[i * 3 + 1] += this.vel[i * 3 + 1] * dt;
      this.pos[i * 3 + 2] += this.vel[i * 3 + 2] * dt;
      this.size[i] += this.grow[i] * dt;
      const t = this.life[i] / this.maxLife[i];
      this.alpha[i] = this.a0[i] * t;
    }
    if (any) {
      this.geo.attributes.position.needsUpdate = true;
      this.geo.attributes.alpha.needsUpdate = true;
      this.geo.attributes.size.needsUpdate = true;
      this.geo.attributes.color.needsUpdate = true;
    }
  }
}

// ---------------------------------------------------------------------------
// Dokular
// ---------------------------------------------------------------------------

function bulletHoleTexture(): THREE.Texture {
  const c = document.createElement("canvas");
  c.width = c.height = 64;
  const g = c.getContext("2d")!;
  const grd = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grd.addColorStop(0, "rgba(10,10,10,1)");
  grd.addColorStop(0.18, "rgba(20,18,16,0.95)");
  grd.addColorStop(0.35, "rgba(60,55,50,0.55)");
  grd.addColorStop(1, "rgba(80,75,70,0)");
  g.fillStyle = grd;
  g.fillRect(0, 0, 64, 64);
  // Çatlak çizgileri
  g.strokeStyle = "rgba(20,20,20,0.5)";
  g.lineWidth = 1.2;
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2 + Math.random() * 0.5;
    g.beginPath();
    g.moveTo(32 + Math.cos(a) * 5, 32 + Math.sin(a) * 5);
    g.lineTo(32 + Math.cos(a) * (12 + Math.random() * 10), 32 + Math.sin(a) * (12 + Math.random() * 10));
    g.stroke();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

// ---------------------------------------------------------------------------
// Efekt yöneticisi
// ---------------------------------------------------------------------------

interface Tracer {
  mesh: THREE.Mesh;
  sx: number; sy: number; sz: number;
  dx: number; dy: number; dz: number;
  dist: number;
  t: number;
  active: boolean;
}

interface Shell {
  x: number; y: number; z: number;
  vx: number; vy: number; vz: number;
  rx: number; ry: number; spin: number;
  floor: number;
  life: number;
  bounces: number;
}

const TRACER_SPEED = 380; // m/sn (görsel)
const TRACER_LEN = 5;

export class Effects {
  private additive = new Particles(700, true);
  private normal = new Particles(700, false);
  private tracers: Tracer[] = [];
  private decals: THREE.InstancedMesh;
  private decalNext = 0;
  private shells: THREE.InstancedMesh;
  private shellData: Shell[] = [];
  private shellNext = 0;
  private flashLight: THREE.PointLight;
  private flashT = 0;
  /** Son parlama patlamadan mı (daha güçlü ışık)? */
  private bigFlash = false;
  private m4 = new THREE.Matrix4();
  private q = new THREE.Quaternion();
  private v = new THREE.Vector3();
  private s = new THREE.Vector3();
  private e = new THREE.Euler();
  private zAxis = new THREE.Vector3(0, 0, 1);
  private spinQ = new THREE.Quaternion();
  private ray: RayHit = newRayHit();
  /** Kan efekti ayarı. */
  blood = true;

  constructor(private scene: THREE.Scene, private world: CollisionWorld) {
    scene.add(this.additive.points, this.normal.points);

    // İz mermileri: ince parlak çubuk
    const tgeo = new THREE.BoxGeometry(0.018, 0.018, 1);
    tgeo.translate(0, 0, -0.5); // başlangıç noktası uçta
    const tmat = new THREE.MeshBasicMaterial({ color: 0xffd28a, transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending, depthWrite: false, fog: false });
    for (let i = 0; i < 32; i++) {
      const mesh = new THREE.Mesh(tgeo, tmat);
      mesh.visible = false;
      mesh.frustumCulled = false;
      scene.add(mesh);
      this.tracers.push({ mesh, sx: 0, sy: 0, sz: 0, dx: 0, dy: 0, dz: 1, dist: 0, t: 0, active: false });
    }

    // Mermi delikleri
    const dgeo = new THREE.PlaneGeometry(0.11, 0.11);
    const dmat = new THREE.MeshStandardMaterial({
      map: bulletHoleTexture(), transparent: true, depthWrite: false, roughness: 1,
      polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4,
    });
    this.decals = new THREE.InstancedMesh(dgeo, dmat, 96);
    this.decals.count = 0;
    this.decals.frustumCulled = false;
    this.decals.receiveShadow = true;
    scene.add(this.decals);

    // Kovanlar
    const sgeo = new THREE.CylinderGeometry(0.0055, 0.0055, 0.04, 6);
    sgeo.rotateZ(Math.PI / 2);
    const smat = new THREE.MeshStandardMaterial({ color: 0xc8a050, metalness: 0.9, roughness: 0.3 });
    this.shells = new THREE.InstancedMesh(sgeo, smat, 40);
    this.shells.count = 40;
    this.shells.frustumCulled = false;
    this.m4.makeScale(0, 0, 0);
    for (let i = 0; i < 40; i++) {
      this.shells.setMatrixAt(i, this.m4);
      this.shellData.push({ x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0, rx: 0, ry: 0, spin: 0, floor: 0, life: 0, bounces: 0 });
    }
    scene.add(this.shells);

    // Namlu ağzı ışığı (tek ışık, yeri değişir: ışık sayısı değişmesin diye hep sahnede)
    this.flashLight = new THREE.PointLight(0xffb060, 0, 9, 2);
    scene.add(this.flashLight);
  }

  /** Harita değişince: yeni çarpışma dünyası, eski mermi delikleri silinir. */
  setWorld(world: CollisionWorld): void {
    this.world = world;
    this.decals.count = 0;
  }

  /** Ekran yüksekliği / FOV değişince parçacık boyut ölçeği. */
  setScale(heightPx: number, fovDeg: number): void {
    const k = heightPx / (2 * Math.tan((fovDeg * Math.PI) / 360));
    this.additive.material.uniforms.uScale.value = k;
    this.normal.material.uniforms.uScale.value = k;
  }

  /** Namlu ağzı ışığı (kısa parlama). */
  muzzleLight(x: number, y: number, z: number): void {
    // Namlu dumanı: yavaşça yükselip dağılan ince gri tül
    const g = 0.55 + Math.random() * 0.15;
    this.normal.emit(x, y, z, (Math.random() - 0.5) * 0.3, 0.25 + Math.random() * 0.2, (Math.random() - 0.5) * 0.3,
      g, g, g, 0.18, 0.06, 0.7 + Math.random() * 0.4, 0.5, -0.2, 2);
    if (this.bigFlash && this.flashT > 0) return;
    this.flashLight.position.set(x, y, z);
    this.flashT = 0.05;
    this.bigFlash = false;
  }

  /** İz mermisi: (sx,sy,sz) → (ex,ey,ez). */
  tracer(sx: number, sy: number, sz: number, ex: number, ey: number, ez: number): void {
    const dx = ex - sx, dy = ey - sy, dz = ez - sz;
    const dist = Math.hypot(dx, dy, dz);
    if (dist < 1.5) return;
    let tr = this.tracers.find((t) => !t.active);
    if (!tr) tr = this.tracers[0];
    tr.sx = sx; tr.sy = sy; tr.sz = sz;
    tr.dx = dx / dist; tr.dy = dy / dist; tr.dz = dz / dist;
    tr.dist = dist;
    tr.t = 0;
    tr.active = true;
    tr.mesh.visible = true;
    // Yönü -Z ekseni ışın yönüne bakacak şekilde
    this.v.set(sx - tr.dx, sy - tr.dy, sz - tr.dz);
    tr.mesh.position.set(sx, sy, sz);
    tr.mesh.lookAt(this.v);
  }

  /** İsabet efekti: yüzey türüne göre parçacık + mermi deliği. */
  impact(x: number, y: number, z: number, surface: number, nAxis: number): void {
    // Yüzey normali
    let nx = 0, ny = 0, nz = 0;
    switch (nAxis) {
      case 1: nx = 1; break; case 2: nx = -1; break;
      case 3: ny = 1; break; case 4: ny = -1; break;
      case 5: nz = 1; break; case 6: nz = -1; break;
    }
    const P = this.additive, N = this.normal;
    const rnd = (k: number) => (Math.random() - 0.5) * k;
    const out = (speed: number) => [nx * speed + rnd(speed), ny * speed + rnd(speed) + speed * 0.3, nz * speed + rnd(speed)] as const;

    if (surface === Surface.Flesh) {
      if (this.blood) {
        for (let i = 0; i < 10; i++) {
          N.emit(x, y, z, rnd(2.2), rnd(2) + 0.6, rnd(2.2), 0.35, 0.02, 0.02, 0.85, 0.07 + Math.random() * 0.06, 0.35 + Math.random() * 0.25, 0.25, 6, 2.5);
        }
        N.emit(x, y, z, 0, 0.2, 0, 0.3, 0.02, 0.02, 0.5, 0.22, 0.4, 0.5, 0, 1);
      } else {
        for (let i = 0; i < 4; i++) N.emit(x, y, z, rnd(1.2), rnd(1.2) + 0.4, rnd(1.2), 0.6, 0.6, 0.6, 0.5, 0.08, 0.3, 0.2, 0, 2);
      }
      return;
    }
    if (surface === Surface.Metal) {
      for (let i = 0; i < 12; i++) {
        const [vx, vy, vz] = out(4 + Math.random() * 5);
        P.emit(x, y, z, vx, vy, vz, 1.0, 0.75, 0.35, 1, 0.03 + Math.random() * 0.02, 0.18 + Math.random() * 0.25, 0, 12, 1);
      }
      N.emit(x, y, z, nx * 0.4, 0.3, nz * 0.4, 0.25, 0.25, 0.25, 0.35, 0.12, 0.5, 0.5, 0, 1);
    } else if (surface === Surface.Wood) {
      for (let i = 0; i < 9; i++) {
        const [vx, vy, vz] = out(2.5 + Math.random() * 2);
        N.emit(x, y, z, vx, vy, vz, 0.32, 0.2, 0.09, 1, 0.035 + Math.random() * 0.03, 0.5 + Math.random() * 0.4, 0, 9, 1);
      }
      N.emit(x, y, z, nx * 0.5, 0.3, nz * 0.5, 0.45, 0.38, 0.28, 0.4, 0.12, 0.6, 0.45, 0, 1.5);
    } else {
      // Beton/asfalt: toz bulutu + birkaç kıvılcım + taş parçaları
      for (let i = 0; i < 7; i++) {
        const [vx, vy, vz] = out(0.8 + Math.random() * 1.2);
        N.emit(x, y, z, vx, vy, vz, 0.5, 0.48, 0.44, 0.55, 0.1 + Math.random() * 0.1, 0.6 + Math.random() * 0.6, 0.5, -0.1, 2.5);
      }
      for (let i = 0; i < 6; i++) {
        const [vx, vy, vz] = out(3 + Math.random() * 2);
        N.emit(x, y, z, vx, vy, vz, 0.2, 0.19, 0.17, 1, 0.025, 0.5, 0, 10, 0.5);
      }
      for (let i = 0; i < 3; i++) {
        const [vx, vy, vz] = out(5);
        P.emit(x, y, z, vx, vy, vz, 1, 0.7, 0.35, 0.9, 0.025, 0.1, 0, 8, 1);
      }
    }
    if (nAxis > 0) this.decal(x, y, z, nx, ny, nz);
  }

  /** El bombası patlaması: parlama, ateş topu, duman, kıvılcım ve toprak parçaları. */
  explosion(x: number, y: number, z: number, big = false): void {
    const P = this.additive, N = this.normal;
    const rnd = (k: number) => (Math.random() - 0.5) * k;
    // Varil: ek, yukarı doğru kabaran turuncu alev sütunu
    if (big) {
      for (let i = 0; i < 20; i++) {
        P.emit(x + rnd(0.8), y + 0.2 + Math.random(), z + rnd(0.8), rnd(3), 3 + Math.random() * 5, rnd(3),
          1.0, 0.4 + Math.random() * 0.2, 0.08, 1, 0.7 + Math.random() * 0.6, 0.45 + Math.random() * 0.3, 2, -2, 3);
      }
    }
    this.flashLight.position.set(x, y + 0.5, z);
    this.flashLight.color.setHex(0xffb060);
    this.flashT = 0.16;
    this.bigFlash = true;
    // Ateş topu
    for (let i = 0; i < 26; i++) {
      P.emit(x + rnd(0.6), y + 0.3 + Math.random() * 0.6, z + rnd(0.6), rnd(7), Math.random() * 6, rnd(7),
        1.0, 0.55 + Math.random() * 0.25, 0.15, 1, 0.5 + Math.random() * 0.5, 0.25 + Math.random() * 0.2, 2.5, -1, 4);
    }
    // Kıvılcımlar
    for (let i = 0; i < 24; i++) {
      P.emit(x, y + 0.3, z, rnd(22), Math.random() * 12, rnd(22), 1, 0.75, 0.35, 1, 0.04, 0.4 + Math.random() * 0.4, 0, 14, 0.8);
    }
    // Duman: koyu, büyüyerek yükselir
    for (let i = 0; i < 18; i++) {
      const gray = 0.12 + Math.random() * 0.1;
      N.emit(x + rnd(1.5), y + 0.4 + Math.random() * 1.2, z + rnd(1.5), rnd(2.5), 0.8 + Math.random() * 1.6, rnd(2.5),
        gray, gray * 0.95, gray * 0.9, 0.75, 0.8 + Math.random() * 0.6, 2.2 + Math.random() * 1.5, 1.6, -0.25, 1.2);
    }
    // Toprak/taş parçaları
    for (let i = 0; i < 16; i++) {
      N.emit(x, y + 0.2, z, rnd(12), 3 + Math.random() * 8, rnd(12), 0.18, 0.16, 0.13, 1, 0.05 + Math.random() * 0.04, 0.9 + Math.random() * 0.5, 0, 16, 0.4);
    }
  }

  /** Flaş bombası: göz alan beyaz ışık, beyaz kıvılcımlar, ince duman. */
  flashbang(x: number, y: number, z: number): void {
    const rnd = (k: number) => (Math.random() - 0.5) * k;
    this.flashLight.position.set(x, y + 0.3, z);
    this.flashLight.color.setHex(0xf2f6ff);
    this.flashT = 0.16;
    this.bigFlash = true;
    this.additive.emit(x, y + 0.2, z, 0, 0, 0, 1, 1, 1, 1, 1.6, 0.12, 4, 0, 0);
    for (let i = 0; i < 18; i++) {
      this.additive.emit(x, y + 0.2, z, rnd(16), Math.random() * 8, rnd(16), 1, 0.97, 0.9, 1, 0.04, 0.3 + Math.random() * 0.3, 0, 12, 0.8);
    }
    for (let i = 0; i < 6; i++) {
      const g = 0.55 + Math.random() * 0.1;
      this.normal.emit(x + rnd(0.5), y + 0.2, z + rnd(0.5), rnd(1), 0.5 + Math.random(), rnd(1), g, g, g, 0.45, 0.4, 1.4, 1.2, -0.2, 1);
    }
  }

  /** Sis bombası: dumanın çıktığı anda kısa fışkırma (asıl bulut SmokeView'da). */
  smokePop(x: number, y: number, z: number): void {
    const rnd = (k: number) => (Math.random() - 0.5) * k;
    for (let i = 0; i < 10; i++) {
      const g = 0.7 + Math.random() * 0.15;
      this.normal.emit(x, y + 0.1, z, rnd(4), 1 + Math.random() * 2, rnd(4), g, g, g, 0.6, 0.3, 1.2, 1.5, -0.3, 1.5);
    }
  }

  /** Cam kırılması: parlak kırıntılar yere saçılır + ince toz. */
  glass(x: number, y: number, z: number): void {
    const rnd = (k: number) => (Math.random() - 0.5) * k;
    for (let i = 0; i < 34; i++) {
      const b = 0.7 + Math.random() * 0.3;
      this.normal.emit(x + rnd(0.8), y + rnd(0.8), z + rnd(0.8), rnd(4), Math.random() * 2.5, rnd(4),
        0.6 * b, 0.78 * b, 0.85 * b, 0.9, 0.03 + Math.random() * 0.04, 0.8 + Math.random() * 0.6, 0, 9.8, 0.3);
    }
    for (let i = 0; i < 8; i++) {
      this.additive.emit(x + rnd(0.6), y + rnd(0.6), z + rnd(0.6), rnd(2), Math.random() * 1.5, rnd(2), 0.7, 0.85, 1, 0.8, 0.025, 0.3, 0, 6, 0.5);
    }
    this.normal.emit(x, y, z, 0, 0.2, 0, 0.7, 0.75, 0.78, 0.25, 0.4, 0.7, 0.8, 0, 1.5);
  }

  /** Bıçağın duvara saplanma/el bombasının sekme kıvılcımı (küçük). */
  spark(x: number, y: number, z: number): void {
    for (let i = 0; i < 5; i++) {
      this.additive.emit(x, y, z, (Math.random() - 0.5) * 4, Math.random() * 3, (Math.random() - 0.5) * 4, 1, 0.8, 0.45, 1, 0.025, 0.15, 0, 10, 1);
    }
  }

  /** Mermi deliği (en eski delik yeniden kullanılır). */
  private decal(x: number, y: number, z: number, nx: number, ny: number, nz: number): void {
    this.v.set(nx, ny, nz);
    this.q.setFromUnitVectors(this.zAxis, this.v);
    this.q.premultiply(this.spinQ.setFromAxisAngle(this.v, Math.random() * Math.PI * 2));
    const sc = 0.7 + Math.random() * 0.6;
    this.s.set(sc, sc, sc);
    this.v.set(x + nx * 0.004, y + ny * 0.004, z + nz * 0.004);
    this.m4.compose(this.v, this.q, this.s);
    this.decals.setMatrixAt(this.decalNext, this.m4);
    this.decalNext = (this.decalNext + 1) % this.decals.instanceMatrix.count;
    this.decals.count = Math.min(this.decals.instanceMatrix.count, this.decals.count + 1);
    this.decals.instanceMatrix.needsUpdate = true;
  }

  /** Kovan fırlat (dünya konumu + sağa doğru yön). */
  shell(x: number, y: number, z: number, rightX: number, rightZ: number, fwdX: number, fwdZ: number): void {
    const s = this.shellData[this.shellNext];
    this.shellNext = (this.shellNext + 1) % this.shellData.length;
    s.x = x; s.y = y; s.z = z;
    const sp = 2.2 + Math.random() * 0.8;
    s.vx = rightX * sp + fwdX * 0.3 + (Math.random() - 0.5) * 0.4;
    s.vz = rightZ * sp + fwdZ * 0.3 + (Math.random() - 0.5) * 0.4;
    s.vy = 1.6 + Math.random() * 0.8;
    s.rx = Math.random() * 6; s.ry = Math.random() * 6; s.spin = 18 + Math.random() * 10;
    s.life = 3;
    s.bounces = 0;
    // Altındaki zemin
    s.floor = this.world.raycast(x, y, z, 0, -1, 0, 10, this.ray) ? y - this.ray.t + 0.006 : -50;
  }

  update(dt: number): void {
    this.additive.update(dt);
    this.normal.update(dt);

    // İz mermileri
    for (const tr of this.tracers) {
      if (!tr.active) continue;
      tr.t += dt;
      const head = tr.t * TRACER_SPEED;
      const tail = Math.max(0, head - TRACER_LEN);
      if (tail >= tr.dist) { tr.active = false; tr.mesh.visible = false; continue; }
      const h = Math.min(head, tr.dist);
      tr.mesh.position.set(tr.sx + tr.dx * tail, tr.sy + tr.dy * tail, tr.sz + tr.dz * tail);
      tr.mesh.scale.set(1, 1, Math.max(0.01, h - tail));
    }

    // Kovanlar
    for (let i = 0; i < this.shellData.length; i++) {
      const s = this.shellData[i];
      if (s.life <= 0) continue;
      s.life -= dt;
      if (s.bounces < 3) {
        s.vy -= 9.8 * dt;
        s.x += s.vx * dt; s.y += s.vy * dt; s.z += s.vz * dt;
        s.rx += s.spin * dt; s.ry += s.spin * 0.7 * dt;
        if (s.y < s.floor) {
          s.y = s.floor;
          s.vy = -s.vy * 0.35; s.vx *= 0.5; s.vz *= 0.5; s.spin *= 0.5;
          s.bounces++;
          if (s.bounces >= 3) { s.rx = Math.PI / 2; }
        }
      }
      const sc = s.life > 0 ? 1 : 0;
      this.q.setFromEuler(this.e.set(s.rx, s.ry, 0));
      this.s.set(sc, sc, sc);
      this.v.set(s.x, s.y, s.z);
      this.m4.compose(this.v, this.q, this.s);
      this.shells.setMatrixAt(i, this.m4);
    }
    this.shells.instanceMatrix.needsUpdate = true;

    this.flashT -= dt;
    this.flashLight.intensity = this.flashT > 0 ? (this.bigFlash ? 70 * (this.flashT / 0.16) : 14) : 0;
    this.flashLight.distance = this.bigFlash ? 22 : 9;
  }
}
