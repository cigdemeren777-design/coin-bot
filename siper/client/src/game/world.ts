/**
 * DÜNYA (harita çizimi, ışık, gökyüzü)
 *
 * Harita kutuları malzemeye göre gruplanıp tek bir geometride birleştirilir:
 * 400 kutu yerine ~10 çizim çağrısı (telefon için kritik).
 * UV'ler dünya koordinatından hesaplanır; kutu boyutu ne olursa olsun doku
 * gerçek ölçüsünde döşenir ve komşu kutularda kesintisiz devam eder.
 */
import * as THREE from "three";
import { Mat, type MapDef, type MapTheme } from "@siper/shared/maps/index";
import { PropsView } from "./props.ts";
import type { MaterialSet } from "./materials.ts";

/** Yalnız gölge haritasına çizilen nesnelerin katmanı (ana kamera görmez). */
const SHADOW_LAYER = 1;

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
    // Rampaların altındaki görünmez basamaklar çizilmez (üstte eğik yüzey var)
    if (box.hidden) continue;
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
    // Gölgeyi bu mesh değil, aşağıdaki tek parça "gölge gövdesi" düşürür
    mesh.castShadow = false;
    mesh.receiveShadow = true;
    mesh.matrixAutoUpdate = false;
    mesh.updateMatrix();
    meshes.push(mesh);
  }
  // Gölge gövdesi: haritanın tüm kutuları tek geometride. Gölge haritası her karede
  // malzeme sayısı kadar değil tek çizimle hazırlanır; gölgeler birebir aynıdır.
  // Yalnız gölge katmanında (SHADOW_LAYER) durur: ekranda çizilmez.
  const pos: number[] = [], idx: number[] = [];
  for (const b of bufs.values()) {
    const base = pos.length / 3;
    for (let i = 0; i < b.pos.length; i++) pos.push(b.pos[i]);
    for (const i of b.idx) idx.push(base + i);
  }
  const cg = new THREE.BufferGeometry();
  cg.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  cg.setIndex(idx);
  cg.computeBoundingSphere();
  const caster = new THREE.Mesh(cg, new THREE.MeshBasicMaterial());
  caster.castShadow = true;
  caster.layers.set(SHADOW_LAYER);
  caster.matrixAutoUpdate = false;
  meshes.push(caster);
  return meshes;
}

/** Gökyüzü: yukarısı mavi, ufukta pus, güneş çevresinde parlama. */
function buildSky(sunDir: THREE.Vector3, th: MapTheme): THREE.Mesh {
  const geo = new THREE.SphereGeometry(450, 32, 16);
  const mat = new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    fog: false,
    uniforms: {
      zenith: { value: new THREE.Color(th.zenith) },
      horizon: { value: new THREE.Color(th.horizon) },
      ground: { value: new THREE.Color(th.ground) },
      sunDir: { value: sunDir.clone().normalize() },
      sunColor: { value: new THREE.Color(th.sun) },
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

/**
 * Uzak arka plan (sadece görüntü; çarpışma yok):
 * "city" = şehir siluetleri, "mesa" = alçak geniş kayalık tepeler.
 */
function buildBackdrop(map: MapDef, mats: MaterialSet): THREE.Mesh {
  const [minX, minZ, maxX, maxZ] = map.bounds;
  const th = map.theme;
  const geos: THREE.BufferGeometry[] = [];
  // Deterministik "rastgele": her açılışta aynı silüet
  let seed = 1234;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const sx = (maxX - minX) / 64, sz = (maxZ - minZ) / 48;
  const mesa = th.backdrop === "mesa";
  const n = mesa ? 30 : 46;
  for (let i = 0; i < n; i++) {
    const ang = (i / n) * Math.PI * 2 + rnd() * 0.08;
    const r = (mesa ? 80 : 75) + rnd() * 70;
    const cx = Math.cos(ang) * r * sx, cz = Math.sin(ang) * r * sz;
    const w = mesa ? 30 + rnd() * 40 : 12 + rnd() * 16;
    const d = mesa ? 24 + rnd() * 30 : 10 + rnd() * 14;
    const h = mesa ? 8 + rnd() * 22 : 10 + rnd() * 32;
    const g = new THREE.BoxGeometry(w, h, d);
    g.translate(cx, h / 2 - (mesa ? 1 : 0), cz);
    geos.push(g);
    if (mesa) {
      // Tepenin üstünde daha dar ikinci kat: basamaklı yayla görünümü
      const g2 = new THREE.BoxGeometry(w * 0.55, h * 0.4, d * 0.6);
      g2.translate(cx + (rnd() - 0.5) * w * 0.3, h + h * 0.2 - 1, cz + (rnd() - 0.5) * d * 0.3);
      geos.push(g2);
    }
  }
  const merged = mergeBoxes(geos, mesa ? 10 : 6);
  const mat = new THREE.MeshStandardMaterial({
    color: new THREE.Color(...th.backdropColor), roughness: 1,
    map: mats.byMat.get(th.backdropMat)?.map ?? null,
  });
  const mesh = new THREE.Mesh(merged, mat);
  mesh.matrixAutoUpdate = false;
  return mesh;
}

/** BoxGeometry'leri tek geometride birleştirir (yalnız konum/normal/uv). */
function mergeBoxes(geos: THREE.BufferGeometry[], texM: number): THREE.BufferGeometry {
  const pos: number[] = [], nrm: number[] = [], uv: number[] = [], idx: number[] = [];
  for (const g of geos) {
    const base = pos.length / 3;
    const p = g.getAttribute("position"), n = g.getAttribute("normal");
    for (let i = 0; i < p.count; i++) {
      pos.push(p.getX(i), p.getY(i), p.getZ(i));
      nrm.push(n.getX(i), n.getY(i), n.getZ(i));
      // Binalar/tepeler büyük: dokuyu texM metrede bir tekrarla
      const ax = Math.abs(n.getX(i)) > 0.5 ? p.getZ(i) : p.getX(i);
      uv.push(ax / texM, p.getY(i) / texM);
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
  /** Haritaya ait her şey bu grupta (harita değişince topluca kaldırılır). */
  root: THREE.Group;
  sun: THREE.DirectionalLight;
  /** Cam, varil, kapı, merdiven, rampa. */
  props: PropsView;
  /** Kaliteyi değiştirince gölgeleri aç/kapa. */
  setShadows(on: boolean, size: number): void;
  /** Sahneden kaldır ve GPU belleğini boşalt (malzemeler paylaşımlı, kalır). */
  dispose(): void;
}

/** Haritanın kullandığı malzemeler (dokuları önceden yüklemek için). */
export function mapMaterials(map: MapDef): Mat[] {
  const set = new Set<Mat>(map.boxes.filter((b) => !b.hidden).map((b) => b.mat));
  set.add(map.theme.backdropMat);
  // Kapılar ahşap, merdivenler metal; rampalar kendi malzemesiyle
  if (map.props.length) set.add(Mat.Wood);
  if (map.ladders.length || map.props.length) set.add(Mat.Metal);
  for (const sl of map.slopes) set.add(sl.mat);
  return [...set];
}

/** Sahneye haritayı, ışıkları ve gökyüzünü ekler. */
export function buildWorld(
  scene: THREE.Scene,
  renderer: THREE.WebGLRenderer,
  map: MapDef,
  mats: MaterialSet,
  q: QualityProfile,
): WorldView {
  const th = map.theme;
  const sunDir = new THREE.Vector3(...map.sunDir).normalize();
  const root = new THREE.Group();
  root.name = `map:${map.id}`;

  // Gökyüzü + ondan üretilen ortam ışığı (IBL): metal ve beton yüzeyler
  // gökyüzünü yansıtır, gölgede kalan yerler de tamamen kararmaz.
  const sky = buildSky(sunDir, th);
  const envScene = new THREE.Scene();
  envScene.add(buildSky(sunDir, th));
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envRT = pmrem.fromScene(envScene, 0.02);
  pmrem.dispose();
  scene.environment = envRT.texture;
  scene.environmentIntensity = th.env;
  root.add(sky);
  scene.fog = new THREE.Fog(th.fog, th.fogNear, th.fogFar);

  // Güneş
  const sun = new THREE.DirectionalLight(th.sun, th.sunIntensity);
  sun.position.copy(sunDir).multiplyScalar(90);
  sun.target.position.set(0, 0, 0);
  root.add(sun, sun.target);
  const cam = sun.shadow.camera;
  cam.layers.enable(SHADOW_LAYER); // harita gölge gövdesi
  const [minX, minZ, maxX, maxZ] = map.bounds;
  const ext = Math.hypot(maxX - minX, maxZ - minZ) * 0.5 + 4;
  cam.left = -ext; cam.right = ext; cam.top = ext; cam.bottom = -ext;
  cam.near = 10; cam.far = 200;
  sun.shadow.bias = -0.0005;
  sun.shadow.normalBias = 0.03;

  // Gölgeden gelen yumuşak dolgu ışığı
  root.add(new THREE.HemisphereLight(th.hemiSky, th.hemiGround, th.hemiIntensity));

  for (const m of buildMapMeshes(map, mats)) root.add(m);
  if (q.backdrop) root.add(buildBackdrop(map, mats));
  const props = new PropsView(map, mats);
  scene.add(root, props.root);

  const view: WorldView = {
    root,
    sun,
    props,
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
    dispose() {
      props.dispose();
      scene.remove(root);
      root.traverse((o) => {
        const mesh = o as THREE.Mesh;
        mesh.geometry?.dispose();
        // Gökyüzü ve arka plan malzemeleri haritaya özel: onları da sil
        const m = mesh.material as THREE.Material | undefined;
        if (m && !Array.from(mats.byMat.values()).includes(m as THREE.MeshStandardMaterial)) m.dispose();
      });
      sun.shadow.map?.dispose();
      envRT.dispose();
    },
  };
  view.setShadows(q.shadows, q.shadowSize);
  return view;
}
