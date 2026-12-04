/**
 * DÜNYA (harita çizimi, ışık, gökyüzü)
 *
 * Harita kutuları malzemeye göre gruplanıp tek bir geometride birleştirilir:
 * 400 kutu yerine ~10 çizim çağrısı (telefon için kritik).
 * UV'ler dünya koordinatından hesaplanır; kutu boyutu ne olursa olsun doku
 * gerçek ölçüsünde döşenir ve komşu kutularda kesintisiz devam eder.
 */
import * as THREE from "three";
import { Mat as MatId, type MapDef, type Mat } from "@siper/shared/maps/index";
import type { MaterialSet } from "./materials.ts";

export interface QualityProfile {
  shadows: boolean;
  shadowSize: number;
  /** Uzak arka plan binaları. */
  backdrop: boolean;
}

/** Haritadaki kutuları malzeme başına birleşik geometriye çevirir. */
function buildMapMeshes(map: MapDef, mats: MaterialSet): THREE.Mesh[] {
  type Buf = { pos: number[]; nrm: number[]; uv: number[]; idx: number[] };
  const bufs = new Map<Mat, Buf>();
  const get = (m: Mat): Buf => {
    let b = bufs.get(m);
    if (!b) { b = { pos: [], nrm: [], uv: [], idx: [] }; bufs.set(m, b); }
    return b;
  };

  for (const box of map.boxes) {
    const b = get(box.mat);
    const s = 1 / (mats.texSize.get(box.mat) ?? 2);
    const [x0, y0, z0] = box.min;
    const [x1, y1, z1] = box.max;
    // Her yüz: 4 köşe (saat yönünün tersi, dışa bakan normal) + UV ekseni
    const face = (
      verts: number[][], n: [number, number, number],
      uvOf: (v: number[]) => [number, number],
    ) => {
      const base = b.pos.length / 3;
      for (const v of verts) {
        b.pos.push(v[0], v[1], v[2]);
        b.nrm.push(n[0], n[1], n[2]);
        const [u, w] = uvOf(v);
        b.uv.push(u * s, w * s);
      }
      b.idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
    };
    // +X / -X (UV: z, y)
    face([[x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1]], [1, 0, 0], (v) => [-v[2], v[1]]);
    face([[x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0]], [-1, 0, 0], (v) => [v[2], v[1]]);
    // +Z / -Z (UV: x, y)
    face([[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], [0, 0, 1], (v) => [v[0], v[1]]);
    face([[x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0]], [0, 0, -1], (v) => [-v[0], v[1]]);
    // +Y (üst) (UV: x, z)
    face([[x0, y1, z1], [x1, y1, z1], [x1, y1, z0], [x0, y1, z0]], [0, 1, 0], (v) => [v[0], -v[2]]);
    // -Y (alt): yere oturan kutularda görünmez, atla
    if (y0 > 0.001) face([[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]], [0, -1, 0], (v) => [v[0], v[2]]);
  }

  const meshes: THREE.Mesh[] = [];
  for (const [mat, b] of bufs) {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(b.pos, 3));
    g.setAttribute("normal", new THREE.Float32BufferAttribute(b.nrm, 3));
    g.setAttribute("uv", new THREE.Float32BufferAttribute(b.uv, 2));
    g.setIndex(b.idx);
    g.computeBoundingSphere();
    // Normal haritası için teğet vektörleri
    g.computeTangents();
    const mesh = new THREE.Mesh(g, mats.byMat.get(mat));
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    mesh.matrixAutoUpdate = false;
    mesh.updateMatrix();
    meshes.push(mesh);
  }
  return meshes;
}

/** Gökyüzü: yukarısı mavi, ufukta pus, güneş çevresinde parlama. */
function buildSky(sunDir: THREE.Vector3): THREE.Mesh {
  const geo = new THREE.SphereGeometry(450, 32, 16);
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    uniforms: {
      zenith: { value: new THREE.Color(0x3f78c4) },
      horizon: { value: new THREE.Color(0xdbe5ea) },
      ground: { value: new THREE.Color(0x9a9a92) },
      sunDir: { value: sunDir.clone().normalize() },
      sunColor: { value: new THREE.Color(0xfff2d6) },
    },
    vertexShader: /* glsl */ `
      varying vec3 vDir;
      void main() {
        vDir = normalize(position);
        vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
        gl_Position = p.xyww; // her zaman en arkada
      }`,
    fragmentShader: /* glsl */ `
      uniform vec3 zenith, horizon, ground, sunDir, sunColor;
      varying vec3 vDir;
      void main() {
        vec3 d = normalize(vDir);
        float h = d.y;
        vec3 col = h > 0.0 ? mix(horizon, zenith, pow(h, 0.55)) : mix(horizon, ground, pow(-h, 0.4));
        float s = max(dot(d, sunDir), 0.0);
        col += sunColor * (pow(s, 900.0) * 6.0 + pow(s, 12.0) * 0.28);
        gl_FragColor = vec4(col, 1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.frustumCulled = false;
  mesh.renderOrder = -1;
  return mesh;
}

/** Uzaktaki şehir siluetleri (sadece görüntü; çarpışma yok). */
function buildBackdrop(map: MapDef, mats: MaterialSet): THREE.Mesh {
  const [minX, minZ, maxX, maxZ] = map.bounds;
  const geos: THREE.BufferGeometry[] = [];
  // Deterministik "rastgele": her açılışta aynı silüet
  let seed = 1234;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let i = 0; i < 46; i++) {
    const ang = (i / 46) * Math.PI * 2 + rnd() * 0.08;
    const r = 75 + rnd() * 70;
    const cx = Math.cos(ang) * r * ((maxX - minX) / 64);
    const cz = Math.sin(ang) * r * ((maxZ - minZ) / 48);
    const w = 12 + rnd() * 16, d = 10 + rnd() * 14, h = 10 + rnd() * 32;
    const g = new THREE.BoxGeometry(w, h, d);
    g.translate(cx, h / 2, cz);
    geos.push(g);
  }
  // Tek geometri
  const merged = mergeBoxes(geos);
  const mat = new THREE.MeshStandardMaterial({ color: new THREE.Color(1.5, 1.47, 1.42), roughness: 1, map: mats.byMat.get(MatId.ConcreteWall)?.map ?? null });
  const mesh = new THREE.Mesh(merged, mat);
  mesh.matrixAutoUpdate = false;
  return mesh;
}

/** BoxGeometry'leri tek geometride birleştirir (yalnız konum/normal/uv). */
function mergeBoxes(geos: THREE.BufferGeometry[]): THREE.BufferGeometry {
  const pos: number[] = [], nrm: number[] = [], uv: number[] = [], idx: number[] = [];
  for (const g of geos) {
    const base = pos.length / 3;
    const p = g.getAttribute("position"), n = g.getAttribute("normal");
    for (let i = 0; i < p.count; i++) {
      pos.push(p.getX(i), p.getY(i), p.getZ(i));
      nrm.push(n.getX(i), n.getY(i), n.getZ(i));
      // Binalar büyük: dokuyu 6 m'de bir tekrarla
      const ax = Math.abs(n.getX(i)) > 0.5 ? p.getZ(i) : p.getX(i);
      uv.push(ax / 6, p.getY(i) / 6);
    }
    const ind = g.getIndex()!;
    for (let i = 0; i < ind.count; i++) idx.push(base + ind.getX(i));
    g.dispose();
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  out.setAttribute("normal", new THREE.Float32BufferAttribute(nrm, 3));
  out.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
  out.setIndex(idx);
  out.computeBoundingSphere();
  return out;
}

export interface WorldView {
  sun: THREE.DirectionalLight;
  /** Kaliteyi değiştirince gölgeleri aç/kapa. */
  setShadows(on: boolean, size: number): void;
}

/** Sahneye haritayı, ışıkları ve gökyüzünü ekler. */
export function buildWorld(
  scene: THREE.Scene,
  renderer: THREE.WebGLRenderer,
  map: MapDef,
  mats: MaterialSet,
  q: QualityProfile,
): WorldView {
  const sunDir = new THREE.Vector3(...map.sunDir).normalize();

  // Gökyüzü + ondan üretilen ortam ışığı (IBL): metal ve beton yüzeyler
  // gökyüzünü yansıtır, gölgede kalan yerler de tamamen kararmaz.
  const sky = buildSky(sunDir);
  const envScene = new THREE.Scene();
  envScene.add(buildSky(sunDir));
  const pmrem = new THREE.PMREMGenerator(renderer);
  const env = pmrem.fromScene(envScene, 0.02).texture;
  pmrem.dispose();
  scene.environment = env;
  scene.environmentIntensity = 0.9;
  scene.add(sky);
  scene.fog = new THREE.Fog(0xcfd9df, 50, 210);

  // Güneş
  const sun = new THREE.DirectionalLight(0xfff0d8, 2.7);
  sun.position.copy(sunDir).multiplyScalar(80);
  sun.target.position.set(0, 0, 0);
  scene.add(sun, sun.target);
  const cam = sun.shadow.camera;
  const [minX, minZ, maxX, maxZ] = map.bounds;
  const ext = Math.max(maxX - minX, maxZ - minZ) * 0.62;
  cam.left = -ext; cam.right = ext; cam.top = ext; cam.bottom = -ext;
  cam.near = 10; cam.far = 180;
  sun.shadow.bias = -0.0005;
  sun.shadow.normalBias = 0.03;

  // Gölgeden gelen yumuşak dolgu ışığı
  scene.add(new THREE.HemisphereLight(0xcfe0ff, 0x6b6152, 0.8));

  for (const m of buildMapMeshes(map, mats)) scene.add(m);
  if (q.backdrop) scene.add(buildBackdrop(map, mats));

  const view: WorldView = {
    sun,
    setShadows(on, size) {
      renderer.shadowMap.enabled = on;
      sun.castShadow = on;
      if (on && sun.shadow.mapSize.x !== size) {
        sun.shadow.mapSize.set(size, size);
        sun.shadow.map?.dispose();
        sun.shadow.map = null;
      }
      // Malzemeler gölge açık/kapalıya göre yeniden derlenmeli
      scene.traverse((o) => {
        const m = (o as THREE.Mesh).material as THREE.Material | undefined;
        if (m) m.needsUpdate = true;
      });
    },
  };
  view.setShadows(q.shadows, q.shadowSize);
  return view;
}
