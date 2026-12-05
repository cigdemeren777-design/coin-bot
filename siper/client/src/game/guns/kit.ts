/**
 * SİLAH YAPIM ARAÇLARI
 *
 * Silahlar dışarıdan model dosyası kullanmadan, kodla çizilir (lisans derdi yok, gerçek
 * marka/model kopyası değil). Kutulardan değil, gerçek silahlar gibi yan profilden
 * "kesilmiş" parçalardan oluşur:
 *
 * - side(): yandan görünüşü verilen parçayı kalınlık vererek keser; köşeler yuvarlatılır,
 *   kenarlara pah kırılır (ışığı yakalar, gerçekçi görünür). İçine delik açılabilir
 *   (tetik korkuluğu, el koruyucu yuvaları).
 * - lathe(): torna parçası (namlu, susturucu ucu, dürbün borusu).
 * - Dokular tuvalde üretilir: plastik kumlama, kumaş, ahşap damarı, metal lekesi.
 *
 * Eksenler: -Z ileri (namlu yönü), +Y yukarı, +X sağ. Ölçüler metre.
 */
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

/** Profil noktası: [z, y] veya köşeye özel yuvarlatma yarıçapıyla [z, y, r]. */
export type P2 = [number, number] | [number, number, number];

// ---------------------------------------------------------------------------
// Dokular (tuvalde, tekrarlanabilir)
// ---------------------------------------------------------------------------

/** Tekrarlanan (dikişsiz) gürültü yüksekliği: birkaç ölçekte yumuşatılmış rastgele değer. */
export function heightField(n: number, layers: Array<[number, number]>, seed: number): Float32Array {
  let s = seed;
  const rnd = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  const h = new Float32Array(n * n);
  for (const [cell, amp] of layers) {
    const g = Math.max(1, Math.round(n / cell));
    const grid = new Float32Array(g * g).map(() => rnd());
    for (let y = 0; y < n; y++) {
      for (let x = 0; x < n; x++) {
        const fx = (x / n) * g, fy = (y / n) * g;
        const x0 = Math.floor(fx), y0 = Math.floor(fy);
        const tx = fx - x0, ty = fy - y0;
        const sx = tx * tx * (3 - 2 * tx), sy = ty * ty * (3 - 2 * ty);
        const v = (xx: number, yy: number) => grid[((yy + g) % g) * g + ((xx + g) % g)];
        const a = v(x0, y0) + (v(x0 + 1, y0) - v(x0, y0)) * sx;
        const b = v(x0, y0 + 1) + (v(x0 + 1, y0 + 1) - v(x0, y0 + 1)) * sx;
        h[y * n + x] += (a + (b - a) * sy) * amp;
      }
    }
  }
  return h;
}

/** Yükseklikten normal haritası (kabartma dokusu). */
function normalTex(n: number, h: Float32Array, strength: number): THREE.Texture {
  const c = document.createElement("canvas");
  c.width = c.height = n;
  const g = c.getContext("2d")!;
  const img = g.createImageData(n, n);
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      const hx = h[y * n + ((x + 1) % n)] - h[y * n + ((x - 1 + n) % n)];
      const hy = h[((y + 1) % n) * n + x] - h[((y - 1 + n) % n) * n + x];
      let nx = -hx * strength, ny = -hy * strength;
      const l = Math.hypot(nx, ny, 1);
      nx /= l; ny /= l;
      const i = (y * n + x) * 4;
      img.data[i] = (nx * 0.5 + 0.5) * 255;
      img.data[i + 1] = (ny * 0.5 + 0.5) * 255;
      img.data[i + 2] = (1 / l * 0.5 + 0.5) * 255;
      img.data[i + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0);
  return finishTex(c, false);
}

/** Yükseklikten gri tonlu harita (pürüzlülük için): değerler [lo, hi] aralığına. */
function greyTex(n: number, h: Float32Array, lo: number, hi: number): THREE.Texture {
  let mn = Infinity, mx = -Infinity;
  for (const v of h) { mn = Math.min(mn, v); mx = Math.max(mx, v); }
  const c = document.createElement("canvas");
  c.width = c.height = n;
  const g = c.getContext("2d")!;
  const img = g.createImageData(n, n);
  for (let i = 0; i < n * n; i++) {
    const v = (lo + ((h[i] - mn) / (mx - mn || 1)) * (hi - lo)) * 255;
    img.data[i * 4] = img.data[i * 4 + 1] = img.data[i * 4 + 2] = v;
    img.data[i * 4 + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  return finishTex(c, false);
}

/** Ahşap: uzunlamasına damarlar (renk dokusu). */
function woodTex(n: number): THREE.Texture {
  const c = document.createElement("canvas");
  c.width = c.height = n;
  const g = c.getContext("2d")!;
  const h = heightField(n, [[n / 2, 1], [n / 8, 0.25]], 7);
  const fine = heightField(n, [[2, 1]], 13);
  const img = g.createImageData(n, n);
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      // Damarlar X yönünde uzanır (silahın boyu): Y'ye göre dalgalanan bantlar
      const w = Math.sin((y / n) * Math.PI * 2 * 18 + h[y * n + x] * 4);
      const t = Math.pow(0.5 + 0.5 * w, 3) * 0.8 + fine[y * n + x] * 0.12;
      const i = (y * n + x) * 4;
      img.data[i] = 128 - t * 50;
      img.data[i + 1] = 74 - t * 32;
      img.data[i + 2] = 42 - t * 20;
      img.data[i + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0);
  return finishTex(c, true);
}

export function finishTex(c: HTMLCanvasElement, srgb: boolean): THREE.Texture {
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 4;
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/** Doku tekrarı: UV metre cinsinden, `size` metrede bir tekrar. */
export function rep(t: THREE.Texture, size: number): THREE.Texture {
  const c = t.clone();
  c.repeat.set(1 / size, 1 / size);
  c.needsUpdate = true;
  return c;
}

// ---------------------------------------------------------------------------
// Malzemeler
// ---------------------------------------------------------------------------

/** Tüm silahların ve ellerin paylaştığı malzemeler (bir kez üretilir). */
export class GunMats {
  /** Eloksallı siyah alüminyum (gövde, ray). */
  black: THREE.MeshStandardMaterial;
  /** Fosfat kaplı koyu çelik (namlu, küçük parçalar). */
  parker: THREE.MeshStandardMaterial;
  /** Mavileştirilmiş parlak çelik (av tüfeği gövdesi, sürgü). */
  blued: THREE.MeshStandardMaterial;
  /** Siyah polimer (dipçik, şarjör). */
  poly: THREE.MeshStandardMaterial;
  /** Kumlamalı tutamak plastiği. */
  grip: THREE.MeshStandardMaterial;
  /** Kum rengi polimer / kaplama (keskin nişancı). */
  fde: THREE.MeshStandardMaterial;
  wood: THREE.MeshStandardMaterial;
  steel: THREE.MeshStandardMaterial;
  rubber: THREE.MeshStandardMaterial;
  /** Delik içleri, yuvalar (ışık almayan koyu). */
  hole: THREE.MeshStandardMaterial;
  lens: THREE.MeshStandardMaterial;
  glass: THREE.MeshBasicMaterial;
  red: THREE.MeshBasicMaterial;
  /** Nişangah noktaları (gece görüş benzeri açık yeşil boya, ışık yaymaz). */
  dot: THREE.MeshBasicMaterial;
  glove: THREE.MeshStandardMaterial;
  glovePad: THREE.MeshStandardMaterial;
  sleeve: THREE.MeshStandardMaterial;
  bladeCoat: THREE.MeshStandardMaterial;

  constructor() {
    const N = 128;
    // Plastik kumlaması: ince, sık tanecik
    const stipple = heightField(N, [[2, 1], [5, 0.5]], 3);
    const stippleN = normalTex(N, stipple, 3.2);
    // Kaba tutamak dokusu
    const coarse = heightField(N, [[3, 1], [8, 0.6]], 11);
    const coarseN = normalTex(N, coarse, 5);
    // Metal yüzeyde hafif leke/parmak izi farkı (pürüzlülük)
    const smudge = greyTex(N, heightField(N, [[32, 1], [8, 0.4]], 5), 0.75, 1);
    // Kumaş (eldiven, kol): çapraz örgü
    const cloth = new Float32Array(N * N);
    const fuzz = heightField(N, [[2, 0.5]], 9);
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      cloth[y * N + x] = Math.sin((x + y) * Math.PI / 2) * 0.5 + Math.sin((x - y) * Math.PI / 2) * 0.5 + fuzz[y * N + x];
    }
    const clothN = normalTex(N, cloth, 1.4);

    const std = (o: THREE.MeshStandardMaterialParameters) => new THREE.MeshStandardMaterial(o);
    this.black = std({ color: 0x2a2d31, roughness: 0.4, metalness: 0.7, roughnessMap: rep(smudge, 0.12) });
    this.parker = std({ color: 0x34363a, roughness: 0.5, metalness: 0.6, roughnessMap: rep(smudge, 0.1) });
    this.blued = std({ color: 0x1a1d24, roughness: 0.26, metalness: 0.9, roughnessMap: rep(smudge, 0.15) });
    this.poly = std({ color: 0x2d2e31, roughness: 0.66, metalness: 0.05, normalMap: rep(stippleN, 0.03), normalScale: new THREE.Vector2(0.35, 0.35) });
    this.grip = std({ color: 0x292a2d, roughness: 0.8, metalness: 0.02, normalMap: rep(coarseN, 0.01), normalScale: new THREE.Vector2(0.7, 0.7) });
    this.fde = std({ color: 0x8c7a5b, roughness: 0.7, metalness: 0.05, normalMap: rep(stippleN, 0.03), normalScale: new THREE.Vector2(0.4, 0.4) });
    this.wood = std({ color: 0xffffff, map: rep(woodTex(256), 0.3), roughness: 0.48, metalness: 0.0 });
    this.steel = std({ color: 0xb9bdc3, roughness: 0.22, metalness: 1, roughnessMap: rep(smudge, 0.08) });
    this.rubber = std({ color: 0x141414, roughness: 0.92, metalness: 0, normalMap: rep(coarseN, 0.012), normalScale: new THREE.Vector2(0.55, 0.55) });
    this.hole = std({ color: 0x07080a, roughness: 0.9, metalness: 0.2 });
    this.lens = std({ color: 0x0c2236, roughness: 0.04, metalness: 0.95 });
    this.glass = new THREE.MeshBasicMaterial({ color: 0x9fc3e0, transparent: true, opacity: 0.1, depthWrite: false });
    this.red = new THREE.MeshBasicMaterial({ color: 0xff2a1a });
    this.dot = new THREE.MeshBasicMaterial({ color: 0xc8f080 });
    this.glove = std({ color: 0x2c2a26, roughness: 0.9, metalness: 0, normalMap: rep(clothN, 0.012), normalScale: new THREE.Vector2(0.7, 0.7) });
    this.glovePad = std({ color: 0x3a3833, roughness: 0.85, metalness: 0, normalMap: rep(coarseN, 0.02), normalScale: new THREE.Vector2(0.8, 0.8) });
    this.sleeve = std({ color: 0x55603f, roughness: 0.95, metalness: 0, normalMap: rep(clothN, 0.016), normalScale: new THREE.Vector2(0.8, 0.8) });
    this.bladeCoat = std({ color: 0x2a2c2f, roughness: 0.5, metalness: 0.7, roughnessMap: rep(smudge, 0.1) });
  }
}

// ---------------------------------------------------------------------------
// Geometri
// ---------------------------------------------------------------------------

/**
 * Profilin köşelerini yuvarlatır: her köşe yerine kısa bir eğri. `r` varsayılan yarıçap,
 * noktanın 3. değeri o köşeye özel yarıçap (0 = keskin köşe).
 */
export function roundPoly(pts: P2[], r: number, steps = 3): THREE.Vector2[] {
  const out: THREE.Vector2[] = [];
  const n = pts.length;
  for (let i = 0; i < n; i++) {
    const p = pts[i], a = pts[(i - 1 + n) % n], b = pts[(i + 1) % n];
    const rad = p.length > 2 ? (p as number[])[2] : r;
    const P = new THREE.Vector2(p[0], p[1]);
    if (rad <= 0) { out.push(P); continue; }
    const da = new THREE.Vector2(a[0] - p[0], a[1] - p[1]);
    const db = new THREE.Vector2(b[0] - p[0], b[1] - p[1]);
    const la = da.length(), lb = db.length();
    da.normalize(); db.normalize();
    const ang = Math.acos(THREE.MathUtils.clamp(da.dot(db), -1, 1));
    if (ang < 0.05 || ang > Math.PI - 0.05) { out.push(P); continue; }
    const d = Math.min(rad / Math.tan(ang / 2), la * 0.45, lb * 0.45);
    const p1 = P.clone().addScaledVector(da, d), p2 = P.clone().addScaledVector(db, d);
    for (let s = 0; s <= steps; s++) {
      const t = s / steps;
      // Karesel eğri: p1 → (köşe) → p2
      out.push(new THREE.Vector2(
        (1 - t) * (1 - t) * p1.x + 2 * (1 - t) * t * P.x + t * t * p2.x,
        (1 - t) * (1 - t) * p1.y + 2 * (1 - t) * t * P.y + t * t * p2.y,
      ));
    }
  }
  return out;
}

export interface SideOpts {
  /** Köşe yuvarlatma yarıçapı. */
  round?: number;
  /** Kenar pahı (yan yüzlerde ışık yakalayan yuvarlak kenar). */
  bevel?: number;
  /** İçine açılan delikler (aynı [z, y] düzleminde). */
  holes?: P2[][];
  /** Merkezin X konumu (varsayılan 0). */
  x?: number;
  /** Düşük ayrıntı (uzaktaki karakterlerin silahı). */
  lo?: boolean;
}

/**
 * Yan profilden parça: [z, y] noktaları (saat yönü fark etmez), X yönünde `width`
 * kalınlıkta, X'te ortalanmış.
 */
export function side(pts: P2[], width: number, o: SideOpts = {}): THREE.BufferGeometry {
  const round = o.round ?? 0.002;
  const steps = o.lo ? 1 : 3;
  const shape = new THREE.Shape(roundPoly(pts, round, steps));
  for (const h of o.holes ?? []) shape.holes.push(new THREE.Path(roundPoly(h, round * 0.8, steps)));
  const bevel = Math.min(o.bevel ?? 0.0015, width * 0.45);
  const geo = new THREE.ExtrudeGeometry(shape, {
    depth: Math.max(0.0002, width - 2 * bevel),
    bevelEnabled: bevel > 0,
    bevelThickness: bevel,
    bevelSize: bevel,
    bevelOffset: -bevel,
    bevelSegments: o.lo ? 1 : 2,
    curveSegments: 4,
  });
  // Şekil düzlemi (x→z, y→y), kalınlık → -x; sonra ortala
  geo.rotateY(-Math.PI / 2);
  geo.translate(width / 2 - bevel + (o.x ?? 0), 0, 0);
  return geo;
}

/**
 * Torna parçası: [yarıçap, ileri mesafe] noktaları; eksen Z, ileri (-Z) doğru uzanır,
 * başlangıç z=0. Yerleştirmek için konum verilir.
 */
export function lathe(pts: Array<[number, number]>, seg = 16): THREE.BufferGeometry {
  const g = new THREE.LatheGeometry(pts.map(([r, h]) => new THREE.Vector2(Math.max(r, 0.00001), h)), seg);
  g.rotateX(-Math.PI / 2);
  return g;
}

/** Z boyunca silindir (ortalanmış). */
export function tube(r: number, len: number, seg = 14, r2 = r): THREE.BufferGeometry {
  const g = new THREE.CylinderGeometry(r, r2, len, seg);
  g.rotateX(Math.PI / 2);
  return g;
}

/** Yuvarlak köşeli kutu. */
export function rbox(w: number, h: number, d: number, r = 0.002, seg = 2): THREE.BufferGeometry {
  return new RoundedBoxGeometry(w, h, d, seg, Math.min(r, w / 2, h / 2, d / 2) * 0.999);
}

/** Kapsül (parmaklar): Y ekseni boyunca. */
export function capsule(r: number, len: number, seg = 8): THREE.BufferGeometry {
  return new THREE.CapsuleGeometry(r, len, 3, seg);
}

/**
 * UV'leri dünya ölçeğinde yeniden üretir (kutu izdüşümü): her yüzde baskın normale göre
 * diğer iki eksen kullanılır. Böylece doku yoğunluğu her parçada aynı olur (1 birim = 1 m).
 */
export function worldUV(geo: THREE.BufferGeometry): THREE.BufferGeometry {
  const pos = geo.attributes.position, nor = geo.attributes.normal;
  if (!pos || !nor) return geo;
  const uv = new Float32Array(pos.count * 2);
  for (let i = 0; i < pos.count; i++) {
    const nx = Math.abs(nor.getX(i)), ny = Math.abs(nor.getY(i)), nz = Math.abs(nor.getZ(i));
    const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
    if (nx >= ny && nx >= nz) { uv[i * 2] = z; uv[i * 2 + 1] = y; }
    else if (ny >= nz) { uv[i * 2] = z; uv[i * 2 + 1] = x; }
    else { uv[i * 2] = x; uv[i * 2 + 1] = y; }
  }
  geo.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  return geo;
}

/** Parça ekleyici: konum + dönüş, dünya ölçekli UV. */
export class Builder {
  constructor(readonly root: THREE.Object3D, readonly lo = false) {}

  /** Yüksek ayrıntıdaysa ekler (uzaktaki silahlarda küçük ayrıntılar atlanır). */
  hi(fn: () => void): void {
    if (!this.lo) fn();
  }

  add(geo: THREE.BufferGeometry, mat: THREE.Material, x = 0, y = 0, z = 0, parent: THREE.Object3D = this.root, rx = 0, ry = 0, rz = 0): THREE.Mesh {
    if (!geo.attributes.normal) geo.computeVertexNormals();
    worldUV(geo);
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x, y, z);
    m.rotation.set(rx, ry, rz);
    parent.add(m);
    return m;
  }

  /** Yeni alt grup (hareketli parça: şarjör, sürgü). */
  group(x = 0, y = 0, z = 0, parent: THREE.Object3D = this.root): THREE.Group {
    const g = new THREE.Group();
    g.position.set(x, y, z);
    parent.add(g);
    return g;
  }

  /**
   * Picatinny ray: taban + dişler. z0 → z1 arası, üst yüzü `y` yüksekliğinde.
   * Dişler 1 cm aralıkla (gerçek standart).
   */
  rail(m: GunMats, y: number, z0: number, z1: number, w = 0.021, parent: THREE.Object3D = this.root, mat: THREE.Material = m.black): void {
    const len = Math.abs(z1 - z0), zc = (z0 + z1) / 2;
    this.add(side([[z0, y - 0.0075], [z1, y - 0.0075], [z1, y - 0.004], [z0, y - 0.004]], w, { round: 0.0005, bevel: 0.0008, lo: this.lo }), mat, 0, 0, 0, parent);
    if (this.lo) { this.add(rbox(w * 0.8, 0.004, len, 0.0008, 1), mat, 0, y - 0.002, zc, parent); return; }
    const n = Math.floor(len / 0.01);
    const start = Math.min(z0, z1) + (len - (n - 1) * 0.01) / 2;
    for (let i = 0; i < n; i++) {
      this.add(side([[-0.0028, 0], [0.0028, 0], [0.0021, 0.004], [-0.0021, 0.004]], w * 0.92, { round: 0, bevel: 0.0005 }), mat, 0, y - 0.004, start + i * 0.01, parent);
    }
  }
}
