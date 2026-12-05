/**
 * SİLAH MODELLERİ (yalnız silah; eller hands.ts'de)
 *
 * Hepsi orijinal tasarım: gerçek silah türlerinin genel çizgilerini izler ama hiçbir
 * markanın modelini, logosunu ya da yazısını taşımaz.
 *
 * Ortak düzen: namlu ekseni y=0 (tabanca ve av tüfeğinde biraz yukarıda), -Z ileri.
 * Her model şunları verir:
 * - muzzle: namlu ucu (ateş, iz mermisi)
 * - mag / slide: hareketli parçalar (şarjör değiştirme, sürgü/pompa)
 * - gripR / gripL: sağ elin kabzada, sol elin el koruyucuda durduğu nokta
 * - sightY: nişangah çizgisinin yüksekliği (nişan alınca göz bu hizaya gelir)
 *
 * `lo` (düşük ayrıntı): diğer oyuncuların elindeki silahlar için küçük ayrıntılar
 * (ray dişleri, yuvalar, vidalar) atlanır, eğriler kabalaşır.
 */
import * as THREE from "three";
import { Builder, GunMats, lathe, rbox, side, tube, type P2 } from "./kit.ts";

export interface GunModel {
  root: THREE.Group;
  muzzle: THREE.Object3D;
  mag: THREE.Group | null;
  slide: THREE.Group | null;
  gripR: THREE.Vector3;
  gripL: THREE.Vector3 | null;
  sightY: number;
}

type Build = (m: GunMats, lo: boolean) => GunModel;

/** Namlu ucu nesnesi. */
function muzzleAt(root: THREE.Object3D, y: number, z: number): THREE.Object3D {
  const o = new THREE.Object3D();
  o.position.set(0, y, z);
  root.add(o);
  return o;
}

/**
 * Tetik korkuluğu + tetik. (z0 arka, z1 ön; y0 üst, y1 alt)
 */
function triggerGroup(b: Builder, m: GunMats, z0: number, z1: number, y0: number, y1: number, w = 0.011, mat: THREE.Material = m.poly): void {
  const t = 0.0045;
  b.add(side([
    [z0, y0], [z1, y0], [z1 - 0.004, y0 - 0.008], [z1 + 0.006, y1], [z0, y1],
  ], w, { round: 0.004, bevel: 0.0015, lo: b.lo, holes: [[
    [z0 - t, y0 - 0.002], [z1 + t, y0 - 0.002], [z1 + t * 0.6, y0 - 0.009], [z1 + t + 0.005, y1 + t], [z0 - t, y1 + t],
  ]] }), mat);
  // Tetik: hafif kavisli dil
  const tz = z1 + (z0 - z1) * 0.55;
  b.add(side([
    [tz + 0.004, y0 + 0.001], [tz - 0.002, y0 + 0.001], [tz - 0.006, y0 - 0.01], [tz - 0.003, (y0 + y1) / 2 - 0.004],
    [tz + 0.002, (y0 + y1) / 2 - 0.003], [tz, y0 - 0.008],
  ], 0.0055, { round: 0.0015, bevel: 0.001, lo: b.lo }), m.steel);
}

/**
 * Kırmızı noktalı tüp nişangah (tüfek). Ray üstüne oturur, merkezi `cy` yüksekliğinde.
 */
function tubeSight(b: Builder, m: GunMats, railY: number, cy: number, zc: number, scale = 1): void {
  const g = b.group(0, 0, zc);
  g.scale.setScalar(scale);
  const R = 0.019, L = 0.068;
  const y = (cy - railY) / scale; // ray üstünden tüp merkezine (ölçekli grupta)
  g.position.y = railY;
  // Bağlantı ayağı: ray kelepçesi + yükseltici
  b.add(side([[0.026, 0], [-0.026, 0], [-0.022, y - R * 0.6], [0.022, y - R * 0.6]], 0.024, { round: 0.003, bevel: 0.0015, lo: b.lo }), m.black, 0, 0, 0, g);
  b.hi(() => b.add(rbox(0.006, 0.008, 0.012, 0.002), m.steel, 0.014, 0.004, 0.004, g));
  // Tüp: arka ve ön kenarı kalın halka, ortası ince
  b.add(lathe([[R * 0.8, 0], [R, 0], [R, 0.006], [R * 0.93, 0.008], [R * 0.93, L - 0.008], [R, L - 0.006], [R, L], [R * 0.8, L]], b.lo ? 10 : 22), m.black, 0, y, L / 2, g);
  // İç kısım koyu (içine bakınca boşluk hissi)
  // İç yüzey (uçları açık; arkadan bakınca içinden görülür)
  const inner = new THREE.CylinderGeometry(R * 0.8, R * 0.8, L - 0.002, b.lo ? 8 : 18, 1, true);
  inner.rotateX(Math.PI / 2);
  b.add(inner, new THREE.MeshStandardMaterial({ color: 0x0b0c0e, roughness: 0.8, side: THREE.BackSide }), 0, y, 0, g);
  // Ayar düğmeleri (üstte yükseklik, sağda yan)
  b.add(tube(0.008, 0.012, 12), m.black, 0, y + R + 0.004, -0.004, g, Math.PI / 2, 0, 0);
  b.add(tube(0.008, 0.012, 12), m.black, R + 0.004, y, -0.004, g, 0, Math.PI / 2, 0);
  b.hi(() => {
    b.add(tube(0.0085, 0.004, 12), m.parker, 0, y + R + 0.011, -0.004, g, Math.PI / 2, 0, 0);
    b.add(tube(0.0085, 0.004, 12), m.parker, R + 0.011, y, -0.004, g, 0, Math.PI / 2, 0);
  });
  // Ön camın yansıması (dışarıdan mavi parlar) ve arkada nokta (göze bakan)
  const lensF = b.add(new THREE.CircleGeometry(R * 0.8, 20), m.lens, 0, y, -L / 2 + 0.003, g);
  lensF.rotation.y = Math.PI;
  b.add(new THREE.CircleGeometry(R * 0.8, 20), m.glass, 0, y, L / 2 - 0.002, g);
  b.add(new THREE.CircleGeometry(0.0011 / scale, 10), m.red, 0, y, -L / 2 + 0.0045, g);
}

/** Açık tip (pencereli) küçük nişangah (hafif makineli). */
function reflexSight(b: Builder, m: GunMats, railY: number, cy: number, zc: number): void {
  const g = b.group(0, railY, zc);
  const y = cy - railY;
  b.add(side([[0.024, 0], [-0.022, 0], [-0.022, 0.008], [0.024, 0.008]], 0.026, { round: 0.003, lo: b.lo }), m.black, 0, 0, 0, g);
  // Pencere çerçevesi: önden bakınca delikli kalkan
  const w = 0.034, h = 0.03;
  // Çerçeveyi önden görünecek şekilde: XY düzleminde delikli şekil, Z kalınlığında
  const outer = new THREE.Shape();
  const ow = w / 2, r = 0.007;
  outer.moveTo(-ow, 0.006); outer.lineTo(ow, 0.006); outer.lineTo(ow, h - r);
  outer.quadraticCurveTo(ow, h, ow - r, h); outer.lineTo(-ow + r, h); outer.quadraticCurveTo(-ow, h, -ow, h - r); outer.lineTo(-ow, 0.006);
  const hole = new THREE.Path();
  const iw = ow - 0.0035, ib = 0.009, it = h - 0.0035, ir = 0.005;
  hole.moveTo(-iw, ib); hole.lineTo(iw, ib); hole.lineTo(iw, it - ir); hole.quadraticCurveTo(iw, it, iw - ir, it);
  hole.lineTo(-iw + ir, it); hole.quadraticCurveTo(-iw, it, -iw, it - ir); hole.lineTo(-iw, ib);
  outer.holes.push(hole);
  const fg = new THREE.ExtrudeGeometry(outer, { depth: 0.008, bevelEnabled: true, bevelThickness: 0.001, bevelSize: 0.001, bevelOffset: -0.001, bevelSegments: 1, curveSegments: b.lo ? 2 : 5 });
  b.add(fg, m.black, 0, 0, -0.018, g);
  b.add(new THREE.PlaneGeometry(iw * 2, it - ib), m.glass, 0, (ib + it) / 2, -0.012, g);
  b.add(new THREE.CircleGeometry(0.001, 10), m.red, 0, y, -0.0125, g);
  // Arkada pil kutusu
  b.add(rbox(0.022, 0.012, 0.022, 0.003), m.black, 0, 0.013, 0.01, g);
}

/**
 * El koruyucu yan paneli: yuvalı (M-LOK benzeri, markasız) plaka. z0 arka, z1 ön.
 */
function slottedPanel(b: Builder, m: GunMats, z0: number, z1: number, h: number, thick: number, x: number, mat: THREE.Material): void {
  const holes: P2[][] = [];
  if (!b.lo) {
    const len = 0.03, gap = 0.012, n = Math.floor((Math.abs(z1 - z0) - 0.03) / (len + gap));
    const start = z0 - 0.022;
    for (let i = 0; i < n; i++) {
      const a = start - i * (len + gap);
      holes.push([[a, -0.0035], [a - len, -0.0035], [a - len, 0.0035], [a, 0.0035]]);
    }
  }
  b.add(side([[z0, -h / 2], [z1, -h / 2], [z1, h / 2], [z0, h / 2]], thick, { round: 0.002, bevel: 0.0008, holes, lo: b.lo }), mat, x, 0, 0);
}

// ---------------------------------------------------------------------------
// TAARRUZ TÜFEĞİ: düz üstlü karabina, uzun yuvalı el koruyucu, kavisli şarjör
// ---------------------------------------------------------------------------
const rifle: Build = (m, lo) => {
  const root = new THREE.Group();
  const b = new Builder(root, lo);
  const o = { lo };
  // Üst gövde
  b.add(side([[0.118, -0.013], [0.118, 0.014], [0.11, 0.0195], [-0.118, 0.0195], [-0.118, -0.013]], 0.03, { round: 0.003, bevel: 0.002, ...o }), m.black);
  // Alt gövde: şarjör yuvası aşağı genişler
  b.add(side([
    [0.104, -0.013], [-0.106, -0.013], [-0.109, -0.03, 0.002], [-0.106, -0.066, 0.003], [-0.034, -0.07, 0.003],
    [-0.03, -0.04, 0.004], [0.072, -0.036], [0.1, -0.03], [0.106, -0.02],
  ], 0.032, { round: 0.003, bevel: 0.002, ...o }), m.black);
  b.hi(() => {
    // Şarjör yuvasının ağız kenarı (genişleyen dudak)
    b.add(side([[-0.033, -0.06], [-0.108, -0.06], [-0.108, -0.068], [-0.033, -0.071]], 0.036, { round: 0.002, bevel: 0.0015 }), m.black);
    // Kovan atma penceresi (sağda) + kapağı, kovan saptırıcı, sürgü yardımcısı
    b.add(rbox(0.002, 0.016, 0.058, 0.0008), m.hole, 0.0152, 0.002, 0.018);
    b.add(side([[0.058, 0.0], [0.076, 0.0], [0.076, 0.014], [0.064, 0.012]], 0.008, { round: 0.002 }), m.black, 0.017, 0, 0);
    b.add(lathe([[0.006, 0], [0.006, 0.016], [0.0045, 0.02], [0, 0.02]], 12), m.black, 0.018, 0.006, 0.105, root, 0, -0.35, 0);
    // Şarjör bırakma düğmesi, emniyet mandalı
    b.add(tube(0.005, 0.004, 10), m.parker, 0.017, -0.032, -0.025, root, 0, Math.PI / 2, 0);
    b.add(side([[0.07, -0.02], [0.088, -0.024], [0.09, -0.018], [0.072, -0.016]], 0.004, { round: 0.002 }), m.parker, -0.018, 0, 0);
    // Pimler
    for (const z of [0.09, -0.098]) b.add(tube(0.0028, 0.035, 8), m.parker, 0, -0.022, z, root, 0, Math.PI / 2, 0);
  });
  // Kurma kolu (arkada T)
  b.add(side([[0.13, 0.012], [0.112, 0.012], [0.112, 0.019], [0.13, 0.019]], 0.046, { round: 0.003, bevel: 0.0015, ...o }), m.black);
  triggerGroup(b, m, 0.068, -0.026, -0.036, -0.058, 0.011, m.black);
  // Tabanca kabzası (kumlamalı, parmak oyuğu)
  b.add(side([
    [0.06, -0.034], [0.1, -0.03], [0.114, -0.058], [0.13, -0.116, 0.006], [0.122, -0.127, 0.006], [0.093, -0.128, 0.006],
    [0.089, -0.112], [0.083, -0.098, 0.004], [0.086, -0.086, 0.006], [0.078, -0.07], [0.068, -0.05],
  ], 0.03, { round: 0.005, bevel: 0.0035, ...o }), m.grip);
  // Dipçik borusu, kilit somunu
  b.add(tube(0.0158, 0.2, lo ? 10 : 18), m.black, 0, -0.002, 0.205);
  b.add(lathe([[0.019, 0], [0.019, 0.008], [0.016, 0.009]], lo ? 10 : 16), m.parker, 0, -0.002, 0.118);
  // Ayarlı dipçik + lastik pabuç + yanak dayaması
  b.add(side([
    [0.19, 0.018], [0.355, 0.024], [0.364, 0.02], [0.364, -0.084], [0.352, -0.09], [0.326, -0.05],
    [0.25, -0.032], [0.215, -0.025], [0.19, -0.016],
  ], 0.042, { round: 0.006, bevel: 0.004, ...o }), m.poly);
  b.add(side([[0.362, 0.026], [0.378, 0.026], [0.378, -0.09], [0.36, -0.094]], 0.046, { round: 0.004, bevel: 0.003, ...o }), m.rubber);
  b.hi(() => b.add(side([[0.21, -0.03], [0.24, -0.036], [0.236, -0.05], [0.212, -0.044]], 0.03, { round: 0.003 }), m.poly)); // ayar kolu
  // El koruyucu: iki yan yuvalı panel + alt panel + köşe pahları; içinden namlu görünür
  const hz0 = -0.116, hz1 = -0.5, H = 0.04;
  slottedPanel(b, m, hz0, hz1, H, 0.004, 0.0205, m.black);
  slottedPanel(b, m, hz0, hz1, H, 0.004, -0.0205, m.black);
  const bottom = new THREE.Group();
  bottom.rotation.z = Math.PI / 2;
  bottom.position.y = -0.0205;
  root.add(bottom);
  const bb = new Builder(bottom, lo);
  slottedPanel(bb, m, hz0, hz1, H, 0.004, 0, m.black);
  for (const [x, y] of [[0.0185, 0.0185], [-0.0185, 0.0185], [0.0185, -0.0185], [-0.0185, -0.0185]] as const) {
    b.add(rbox(0.008, 0.008, Math.abs(hz1 - hz0), 0.002, 1), m.black, x, y, (hz0 + hz1) / 2, root, 0, 0, Math.PI / 4);
  }
  b.add(rbox(0.032, 0.006, Math.abs(hz1 - hz0), 0.002, 1), m.black, 0, 0.0185, (hz0 + hz1) / 2);
  // Üst ray: gövdeden el koruyucu ucuna kesintisiz
  b.rail(m, 0.0295, 0.112, hz1 + 0.004);
  // Namlu, gaz bloğu, namlu ağzı freni
  b.add(tube(0.0085, 0.44, lo ? 8 : 14), m.parker, 0, 0, -0.32);
  b.add(lathe([[0.022, 0], [0.022, 0.006], [0.0095, 0.008]], lo ? 10 : 18), m.black, 0, 0, hz1); // ön kapak
  b.add(lathe([[0.0115, 0], [0.0115, 0.055], [0.0105, 0.06], [0.006, 0.06]], lo ? 10 : 16), m.parker, 0, 0, -0.538);
  b.hi(() => { for (let i = 0; i < 3; i++) b.add(rbox(0.012, 0.003, 0.006, 0.001), m.hole, 0, 0.0105, -0.56 - i * 0.012); });
  b.add(new THREE.CircleGeometry(0.0045, 10), m.hole, 0, 0, -0.5985, root, 0, Math.PI, 0);
  const muzzle = muzzleAt(root, 0, -0.6);
  // Kavisli şarjör (polimer, kaburgalı)
  const mag = b.group();
  const magPts: P2[] = [
    [-0.038, -0.062], [-0.102, -0.062], [-0.108, -0.11], [-0.122, -0.16], [-0.142, -0.205],
    [-0.088, -0.226], [-0.07, -0.188], [-0.055, -0.135], [-0.045, -0.09],
  ];
  b.add(side(magPts, 0.024, { round: 0.004, bevel: 0.0025, ...o }), m.poly, 0, 0, 0, mag);
  b.add(side([[-0.142, -0.205], [-0.088, -0.226], [-0.085, -0.234], [-0.146, -0.213]], 0.03, { round: 0.003, bevel: 0.002, ...o }), m.poly, 0, 0, 0, mag);
  // Kenarları düz, ortası kumlamalı tutma yüzeyi (yanlardan hafif taşar)
  b.hi(() => b.add(side([
    [-0.05, -0.08], [-0.098, -0.08], [-0.108, -0.13], [-0.124, -0.175], [-0.09, -0.19], [-0.074, -0.16], [-0.06, -0.12],
  ], 0.0255, { round: 0.004, bevel: 0.0006 }), m.grip, 0, 0, 0, mag));
  // Tüp nişangah + katlanmış yedek arpacık
  tubeSight(b, m, 0.0295, 0.062, -0.012);
  b.hi(() => {
    b.add(side([[0.1, 0], [0.072, 0], [0.072, 0.008], [0.1, 0.006]], 0.02, { round: 0.002 }), m.black, 0, 0.0295, 0);
    b.add(side([[-0.47, 0], [-0.494, 0], [-0.494, 0.007], [-0.47, 0.005]], 0.02, { round: 0.002 }), m.black, 0, 0.0295, 0);
  });
  return { root, muzzle, mag, slide: null, gripR: new THREE.Vector3(0, -0.075, 0.1), gripL: new THREE.Vector3(0, -0.02, -0.3), sightY: 0.062 };
};

// ---------------------------------------------------------------------------
// HAFİF MAKİNELİ: kısa, polimer gövde, düz şarjör, iskelet dipçik
// ---------------------------------------------------------------------------
const smg: Build = (m, lo) => {
  const root = new THREE.Group();
  const b = new Builder(root, lo);
  const o = { lo };
  // Üst gövde (metal) ve alt gövde (polimer, kabza bütünleşik)
  b.add(side([[0.105, -0.012], [0.105, 0.016], [0.096, 0.022], [-0.15, 0.022], [-0.158, 0.014], [-0.158, -0.012]], 0.034, { round: 0.004, bevel: 0.002, ...o }), m.black);
  b.add(side([
    [0.1, -0.012], [-0.15, -0.012], [-0.152, -0.03], [-0.09, -0.034], [-0.085, -0.062, 0.002], [-0.03, -0.062, 0.002],
    [-0.026, -0.036], [0.04, -0.034], [0.06, -0.03], [0.07, -0.05], [0.088, -0.112, 0.006], [0.082, -0.122, 0.005], [0.056, -0.122, 0.005],
    [0.05, -0.105], [0.046, -0.09, 0.004], [0.05, -0.08, 0.005], [0.042, -0.06], [0.08, -0.03], [0.1, -0.022],
  ], 0.036, { round: 0.004, bevel: 0.003, ...o }), m.poly);
  b.add(side([[0.06, -0.034], [0.07, -0.05], [0.088, -0.112], [0.082, -0.122], [0.056, -0.122], [0.05, -0.105], [0.046, -0.09], [0.05, -0.08], [0.042, -0.06]], 0.037, { round: 0.004, bevel: 0.003, ...o }), m.grip);
  triggerGroup(b, m, 0.04, -0.02, -0.034, -0.054, 0.012, m.poly);
  b.hi(() => {
    b.add(rbox(0.002, 0.014, 0.05, 0.0008), m.hole, 0.0172, 0.004, 0.0);
    // Sol tarafta kurma kolu yuvası ve kolu
    b.add(rbox(0.002, 0.006, 0.12, 0.002), m.hole, -0.0172, 0.01, -0.06);
    b.add(rbox(0.012, 0.008, 0.01, 0.003), m.parker, -0.022, 0.01, -0.12);
    b.add(side([[0.03, -0.018], [0.045, -0.02], [0.046, -0.014], [0.032, -0.012]], 0.004, { round: 0.002 }), m.parker, -0.019, 0, 0);
  });
  b.rail(m, 0.0295, 0.096, -0.15);
  // Namlu örtüsü: kısa yuvalı tüp, namlu, diş koruyucu
  b.add(lathe([[0.02, 0], [0.02, 0.1], [0.017, 0.106], [0.01, 0.106]], lo ? 10 : 18), m.black, 0, 0, -0.158);
  b.hi(() => { for (let i = 0; i < 3; i++) for (const a of [0.6, -0.6, Math.PI / 2]) {
    b.add(rbox(0.004, 0.008, 0.022, 0.0015), m.hole, Math.cos(a) * 0.019, Math.sin(a) * 0.019, -0.18 - i * 0.03, root, 0, 0, a);
  } });
  b.add(tube(0.008, 0.07, lo ? 8 : 12), m.parker, 0, 0, -0.29);
  b.add(lathe([[0.0105, 0], [0.0105, 0.03], [0.009, 0.034], [0.005, 0.034]], lo ? 10 : 16), m.parker, 0, 0, -0.322);
  b.add(new THREE.CircleGeometry(0.0045, 10), m.hole, 0, 0, -0.3555, root, 0, Math.PI, 0);
  const muzzle = muzzleAt(root, 0, -0.357);
  // Önde el durdurucu
  b.add(side([[-0.19, -0.02], [-0.215, -0.02], [-0.222, -0.04], [-0.205, -0.042]], 0.024, { round: 0.003, bevel: 0.002, ...o }), m.poly);
  // İskelet dipçik (katlanabilir görünümlü, ortası boş)
  b.add(side([
    [0.1, 0.014], [0.2, 0.012], [0.272, 0.016], [0.284, 0.012], [0.284, -0.078], [0.272, -0.084], [0.235, -0.05], [0.12, -0.026], [0.1, -0.024],
  ], 0.018, { round: 0.006, bevel: 0.003, ...o, holes: [[[0.13, 0.002], [0.255, 0.002], [0.262, -0.008], [0.262, -0.048], [0.236, -0.034], [0.135, -0.016]]] }), m.poly);
  b.add(side([[0.282, 0.018], [0.296, 0.018], [0.296, -0.084], [0.28, -0.088]], 0.03, { round: 0.004, bevel: 0.003, ...o }), m.rubber);
  // Düz şarjör (hafif öne eğik)
  const mag = b.group();
  b.add(side([[-0.034, -0.06], [-0.082, -0.06], [-0.092, -0.21], [-0.046, -0.214]], 0.022, { round: 0.003, bevel: 0.002, ...o }), m.black, 0, 0, 0, mag);
  b.add(side([[-0.096, -0.208], [-0.042, -0.212], [-0.041, -0.222], [-0.098, -0.218]], 0.027, { round: 0.003, bevel: 0.002, ...o }), m.poly, 0, 0, 0, mag);
  b.hi(() => b.add(side([[-0.05, -0.08], [-0.07, -0.08], [-0.078, -0.19], [-0.058, -0.19]], 0.0235, { round: 0.004, bevel: 0.001 }), m.parker, 0, 0, 0, mag));
  reflexSight(b, m, 0.0295, 0.052, -0.02);
  return { root, muzzle, mag, slide: null, gripR: new THREE.Vector3(0, -0.07, 0.068), gripL: new THREE.Vector3(0, -0.025, -0.2), sightY: 0.052 };
};

// ---------------------------------------------------------------------------
// POMPALI: çelik gövde, havalandırmalı nişan şeridi, ahşap dipçik ve pompa kolu
// ---------------------------------------------------------------------------
const shotgun: Build = (m, lo) => {
  const root = new THREE.Group();
  const b = new Builder(root, lo);
  const o = { lo };
  // Gövde: üstü yuvarlatılmış çelik blok
  b.add(side([[0.105, -0.034], [0.105, 0.012, 0.012], [0.09, 0.024, 0.01], [-0.1, 0.024], [-0.106, 0.016], [-0.106, -0.036]], 0.036, { round: 0.003, bevel: 0.003, ...o }), m.blued);
  b.hi(() => {
    b.add(rbox(0.002, 0.02, 0.06, 0.002), m.hole, 0.0172, 0.002, -0.03);  // kovan atma
    b.add(rbox(0.022, 0.002, 0.07, 0.002), m.hole, 0, -0.0355, -0.03);    // doldurma ağzı
    for (const z of [0.07, 0.03]) b.add(tube(0.0026, 0.038, 8), m.steel, 0, -0.024, z, root, 0, Math.PI / 2, 0);
  });
  triggerGroup(b, m, 0.085, 0.03, -0.035, -0.058, 0.012, m.parker);
  // Namlu + üstte havalandırmalı nişan şeridi + boncuk arpacık
  b.add(tube(0.0115, 0.52, lo ? 10 : 16), m.blued, 0, 0.01, -0.36);
  b.add(rbox(0.007, 0.004, 0.5, 0.0012, 1), m.blued, 0, 0.0285, -0.35);
  b.hi(() => { for (let i = 0; i < 12; i++) b.add(rbox(0.005, 0.006, 0.006, 0.001, 1), m.blued, 0, 0.0235, -0.13 - i * 0.04); });
  b.add(new THREE.SphereGeometry(0.0035, 10, 8), m.steel, 0, 0.0335, -0.598);
  b.add(new THREE.CircleGeometry(0.0085, 14), m.hole, 0, 0.01, -0.6205, root, 0, Math.PI, 0);
  const muzzle = muzzleAt(root, 0.01, -0.622);
  // Şarjör tüpü + uç kapağı + namlu kelepçesi
  b.add(tube(0.0105, 0.4, lo ? 10 : 14), m.blued, 0, -0.016, -0.305);
  b.add(lathe([[0.0115, 0], [0.0115, 0.014], [0.009, 0.02], [0, 0.02]], lo ? 10 : 14), m.blued, 0, -0.016, -0.505);
  b.add(side([[-0.47, 0.022], [-0.49, 0.022], [-0.49, -0.03], [-0.47, -0.03]], 0.026, { round: 0.008, bevel: 0.002, ...o }), m.parker);
  // Pompa kolu (geri-ileri kayar): ahşap, alt tarafı oluklu; yanlarda çekme kolları
  const pump = b.group(0, -0.016, -0.27);
  const pumpPts: P2[] = [[0.085, 0.013], [-0.085, 0.013], [-0.092, 0.004], [-0.092, -0.018], [-0.084, -0.028], [0.08, -0.028], [0.09, -0.018], [0.09, 0.004]];
  b.add(side(pumpPts, 0.05, { round: 0.006, bevel: 0.006, ...o }), m.wood, 0, 0, 0, pump);
  b.hi(() => { for (let i = 0; i < 7; i++) b.add(rbox(0.052, 0.0035, 0.006, 0.0015, 1), m.hole, 0, -0.004, -0.06 + i * 0.02, pump); });
  b.add(rbox(0.004, 0.006, 0.16, 0.0015, 1), m.steel, 0.016, 0.004, 0.16, pump);
  b.add(rbox(0.004, 0.006, 0.16, 0.0015, 1), m.steel, -0.016, 0.004, 0.16, pump);
  // Ahşap dipçik: kabza bileği + kundak + lastik pabuç
  b.add(side([
    [0.1, 0.016], [0.165, 0.0], [0.42, -0.008], [0.426, -0.012], [0.426, -0.13], [0.42, -0.136], [0.28, -0.09],
    [0.19, -0.072], [0.175, -0.1, 0.008], [0.15, -0.118, 0.006], [0.124, -0.108, 0.006], [0.118, -0.06], [0.1, -0.034],
  ], 0.042, { round: 0.008, bevel: 0.006, ...o }), m.wood);
  b.add(side([[0.424, -0.006], [0.442, -0.006], [0.442, -0.138], [0.424, -0.138]], 0.046, { round: 0.006, bevel: 0.004, ...o }), m.rubber);
  return { root, muzzle, mag: null, slide: pump, gripR: new THREE.Vector3(0, -0.07, 0.14), gripL: new THREE.Vector3(0, -0.04, -0.27), sightY: 0.034 };
};

// ---------------------------------------------------------------------------
// KESKİN NİŞANCI: sürgülü, kalın oluklu namlu, kum rengi dipçik, dürbün
// ---------------------------------------------------------------------------
const sniper: Build = (m, lo) => {
  const root = new THREE.Group();
  const b = new Builder(root, lo);
  const o = { lo };
  // Dipçik (tek parça, başparmak deliği)
  b.add(side([
    [-0.43, -0.004], [-0.43, -0.036, 0.008], [-0.12, -0.046], [0.06, -0.046], [0.096, -0.05], [0.118, -0.13, 0.008],
    [0.166, -0.136, 0.008], [0.178, -0.086], [0.46, -0.118], [0.474, -0.118, 0], [0.474, 0.03, 0], [0.27, 0.032, 0.01],
    [0.21, 0.012], [0.13, 0.002], [-0.12, 0.002],
  ], 0.05, { round: 0.006, bevel: 0.006, ...o, holes: [[[0.17, -0.058], [0.236, -0.068], [0.22, -0.034], [0.172, -0.026]]] }), m.fde);
  b.add(side([[0.472, 0.034], [0.49, 0.034], [0.49, -0.122], [0.472, -0.122]], 0.052, { round: 0.006, bevel: 0.004, ...o }), m.rubber);
  b.hi(() => {
    // Yanak dayaması ayar vidaları, sapan halkası, el koruyucu kumlama bandı
    for (const z of [0.25, 0.33]) b.add(tube(0.004, 0.054, 10), m.parker, 0, 0.018, z, root, 0, Math.PI / 2, 0);
    b.add(new THREE.TorusGeometry(0.008, 0.0018, 6, 14), m.parker, 0, -0.052, 0.4, root, 0, Math.PI / 2, 0);
  });
  triggerGroup(b, m, 0.095, 0.035, -0.046, -0.07, 0.012, m.parker);
  // Gövde (silindir), arka kapak, ray
  b.add(tube(0.0175, 0.245, lo ? 10 : 20), m.blued, 0, 0.0, 0.0);
  b.add(lathe([[0.0175, 0], [0.0175, 0.01], [0.012, 0.03], [0, 0.034]], lo ? 10 : 16), m.blued, 0, 0, 0.152, root, 0, Math.PI, 0);
  b.hi(() => b.add(rbox(0.002, 0.016, 0.07, 0.002), m.hole, 0.0165, 0.004, 0.02));
  b.rail(m, 0.0255, 0.12, -0.12);
  // Kalın namlu (incelen), oluklar, namlu freni
  b.add(lathe([[0.0145, 0], [0.0145, 0.04], [0.0115, 0.12], [0.0105, 0.63], [0.0105, 0.635]], lo ? 10 : 18), m.blued, 0, 0, -0.12);
  b.hi(() => { for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2;
    b.add(rbox(0.003, 0.0022, 0.36, 0.0009, 1), m.hole, Math.cos(a) * 0.0103, Math.sin(a) * 0.0103, -0.5, root, 0, 0, a);
  } });
  b.add(lathe([[0.0145, 0], [0.0145, 0.075], [0.012, 0.08], [0.006, 0.08]], lo ? 10 : 18), m.parker, 0, 0, -0.755);
  b.hi(() => { for (let i = 0; i < 4; i++) for (const s of [1, -1]) b.add(rbox(0.004, 0.012, 0.008, 0.0015), m.hole, s * 0.0128, 0, -0.77 - i * 0.016); });
  b.add(new THREE.CircleGeometry(0.0055, 12), m.hole, 0, 0, -0.8345, root, 0, Math.PI, 0);
  const muzzle = muzzleAt(root, 0, -0.836);
  // Katlanmış çatal ayak (el koruyucu altında)
  b.hi(() => {
    b.add(rbox(0.024, 0.014, 0.024, 0.004), m.black, 0, -0.052, -0.38);
    for (const x of [0.008, -0.008]) b.add(tube(0.0045, 0.17, 10), m.black, x, -0.058, -0.29);
  });
  // Şarjör (kısa kutu)
  const mag = b.group();
  b.add(side([[0.05, -0.044], [-0.04, -0.044], [-0.04, -0.07], [0.05, -0.07]], 0.03, { round: 0.003, bevel: 0.002, ...o }), m.black, 0, 0, 0, mag);
  // Sürgü kolu (atıştan sonra geri gider; sapı sağa çıkar, topuzlu)
  const bolt = b.group(0, 0, 0.07);
  b.add(tube(0.009, 0.03, 12), m.steel, 0, 0, 0.01, bolt);
  // Kol: gövdeden sağa ve biraz aşağı uzanır
  b.add(new THREE.CylinderGeometry(0.0036, 0.0036, 0.05, 8), m.steel, 0.034, -0.012, 0.02, bolt, 0, 0, 2.07);
  b.add(new THREE.SphereGeometry(0.0105, lo ? 8 : 14, lo ? 6 : 10), m.black, 0.058, -0.026, 0.024, bolt);
  // Dürbün: göz merceği çanı, gövde borusu, ayar kuleleri, objektif çanı, halkalar
  const sy = 0.072;
  b.add(lathe([
    [0.0195, 0], [0.021, 0.004], [0.021, 0.05], [0.017, 0.062], [0.0127, 0.072], [0.0127, 0.2], [0.016, 0.215],
    [0.024, 0.27], [0.0255, 0.278], [0.0255, 0.33], [0.023, 0.334],
  ], lo ? 12 : 26), m.black, 0, sy, 0.178);
  b.add(rbox(0.032, 0.028, 0.04, 0.008), m.black, 0, sy, 0.02);
  b.add(tube(0.0105, 0.022, lo ? 10 : 18), m.black, 0, sy + 0.022, 0.02, root, Math.PI / 2, 0, 0);
  b.add(tube(0.0105, 0.022, lo ? 10 : 18), m.black, 0.022, sy, 0.02, root, 0, Math.PI / 2, 0);
  b.hi(() => {
    for (let i = 0; i < 16; i++) {
      const a = (i / 16) * Math.PI * 2;
      b.add(rbox(0.0025, 0.016, 0.0025, 0.0008, 1), m.parker, Math.cos(a) * 0.0108, sy + 0.025, 0.02 + Math.sin(a) * 0.0108);
    }
    b.add(lathe([[0.0225, 0], [0.0225, 0.01], [0, 0.01]], 20), m.parker, 0, sy, 0.17); // göz merceği ayar halkası
  });
  for (const z of [-0.07, 0.085]) {
    b.add(lathe([[0.0155, 0], [0.0155, 0.016], [0.0128, 0.016]], lo ? 10 : 18), m.black, 0, sy, z + 0.008);
    b.add(side([[z + 0.012, 0.0255], [z - 0.012, 0.0255], [z - 0.008, sy - 0.012], [z + 0.008, sy - 0.012]], 0.018, { round: 0.003, ...o }), m.black);
  }
  const lensF = b.add(new THREE.CircleGeometry(0.023, 22), m.lens, 0, sy, -0.155);
  lensF.rotation.y = Math.PI;
  b.add(new THREE.CircleGeometry(0.0185, 22), m.lens, 0, sy, 0.177);
  return { root, muzzle, mag, slide: bolt, gripR: new THREE.Vector3(0, -0.08, 0.14), gripL: new THREE.Vector3(0, -0.03, -0.3), sightY: sy };
};

// ---------------------------------------------------------------------------
// TABANCA: polimer gövdeli, kızaklı yarı otomatik
// ---------------------------------------------------------------------------
const pistol: Build = (m, lo) => {
  const root = new THREE.Group();
  const b = new Builder(root, lo);
  const o = { lo };
  // Kızak (atışta geri gider)
  const slide = b.group();
  b.add(side([
    [0.035, -0.004], [0.035, 0.022], [0.03, 0.0275], [-0.142, 0.0275], [-0.15, 0.022], [-0.152, 0.008], [-0.15, -0.004],
  ], 0.026, { round: 0.003, bevel: 0.0028, ...o }), m.black, 0, 0, 0, slide);
  b.hi(() => {
    // Tırtıllar (arka ve ön), kovan penceresi, namlu üst kapağı
    for (let i = 0; i < 7; i++) for (const x of [0.0131, -0.0131]) b.add(rbox(0.0012, 0.02, 0.002, 0.0005, 1), m.hole, x, 0.012, 0.028 - i * 0.0045, slide);
    for (let i = 0; i < 5; i++) for (const x of [0.0131, -0.0131]) b.add(rbox(0.0012, 0.016, 0.002, 0.0005, 1), m.hole, x, 0.012, -0.12 - i * 0.0045, slide);
    b.add(rbox(0.012, 0.0012, 0.04, 0.001, 1), m.hole, 0.004, 0.0278, -0.02, slide);
    b.add(rbox(0.009, 0.0016, 0.038, 0.001, 1), m.parker, -0.002, 0.0276, -0.02, slide);
    b.add(rbox(0.0012, 0.012, 0.036, 0.0005, 1), m.hole, 0.0132, 0.018, -0.02, slide);
  });
  // Gez (arka) ve arpacık (ön), açık yeşil noktalar
  for (const x of [0.0052, -0.0052]) b.add(rbox(0.006, 0.0065, 0.008, 0.001), m.black, x, 0.031, 0.026, slide);
  b.add(rbox(0.0036, 0.0065, 0.006, 0.001), m.black, 0, 0.031, -0.138, slide);
  b.add(new THREE.CircleGeometry(0.0011, 8), m.dot, 0, 0.0325, -0.1349, slide);
  b.hi(() => { for (const x of [0.0052, -0.0052]) b.add(new THREE.CircleGeometry(0.001, 8), m.dot, x, 0.032, 0.0301, slide); });
  // Namlu ağzı (kızağın önünde görünür)
  b.add(tube(0.0062, 0.01, 12), m.steel, 0, 0.012, -0.148, slide);
  b.add(new THREE.CircleGeometry(0.0043, 10), m.hole, 0, 0.012, -0.1532, slide, 0, Math.PI, 0);
  const muzzle = muzzleAt(root, 0.012, -0.156);
  // Gövde: toz kapağı (alt ray), kabza, tetik korkuluğu
  b.add(side([[0.03, -0.004], [-0.146, -0.004], [-0.146, -0.017], [-0.06, -0.02], [0.0, -0.02], [0.03, -0.012]], 0.024, { round: 0.003, bevel: 0.002, ...o }), m.poly);
  b.hi(() => { for (let i = 0; i < 3; i++) b.add(rbox(0.0244, 0.002, 0.004, 0.0005, 1), m.hole, 0, -0.0165, -0.09 - i * 0.012); });
  b.add(side([
    [0.046, -0.006], [0.03, -0.006], [0.0, -0.02], [-0.002, -0.04], [0.008, -0.094], [0.01, -0.104],
    [0.052, -0.104], [0.054, -0.094], [0.045, -0.04], [0.052, -0.016],
  ], 0.03, { round: 0.005, bevel: 0.004, ...o }), m.grip);
  b.hi(() => b.add(side([[0.002, -0.042], [0.006, -0.06], [0.0035, -0.07], [-0.003, -0.055]], 0.03, { round: 0.006, bevel: 0.004 }), m.grip)); // parmak dayanağı
  triggerGroup(b, m, 0.0, -0.05, -0.02, -0.044, 0.012, m.poly);
  b.hi(() => {
    // Kızak durdurucu, şarjör düğmesi, sökme mandalı
    b.add(side([[0.01, 0.0], [-0.03, 0.0], [-0.03, 0.006], [0.006, 0.006]], 0.003, { round: 0.002 }), m.parker, -0.0135, 0, 0);
    b.add(rbox(0.004, 0.008, 0.009, 0.002), m.poly, 0.0145, -0.026, -0.002);
    b.add(rbox(0.003, 0.004, 0.012, 0.001), m.parker, 0.0125, -0.009, -0.06);
  });
  // Şarjör: kabzanın içinde; değiştirirken aşağı iner, altı (taban plakası) görünür
  const mag = b.group();
  b.add(side([[0.042, -0.012], [0.01, -0.012], [0.012, -0.104], [0.05, -0.104]], 0.021, { round: 0.003, ...o }), m.parker, 0, 0, 0, mag);
  b.add(side([[0.054, -0.103], [0.008, -0.103], [0.006, -0.112], [0.056, -0.112]], 0.028, { round: 0.003, bevel: 0.002, ...o }), m.poly, 0, 0, 0, mag);
  return { root, muzzle, mag, slide, gripR: new THREE.Vector3(0, -0.06, 0.03), gripL: null, sightY: 0.0345 };
};

// ---------------------------------------------------------------------------
// BIÇAK: kaplamalı, uç kısmı kesilmiş (clip point) savaş bıçağı, parlak bileme kenarı
// ---------------------------------------------------------------------------
/**
 * Bıçak modeli: sap ve ağız `blade` grubunda (gösteri hareketinde elde döner).
 * root içindeki "knife" grubu el + bıçaktır.
 */
const knife: Build = (m, lo) => {
  const root = new THREE.Group();
  const b = new Builder(root, lo);
  const o = { lo };
  const kn = b.group();
  const blade = b.group(0, 0, 0, kn);
  kn.userData.blade = blade;
  // Sap: parmak oyuklu, lastik kaplı
  b.add(side([
    [0.082, 0.012], [0.05, 0.014], [-0.034, 0.0135], [-0.034, -0.0135], [-0.022, -0.017], [-0.011, -0.012],
    [0.0, -0.017], [0.012, -0.012], [0.024, -0.017], [0.036, -0.012], [0.082, -0.014],
  ], 0.025, { round: 0.004, bevel: 0.0055, ...o }), m.rubber, 0, 0, 0, blade);
  // Topuz ve siper (kaplamalı çelik)
  b.add(side([[0.08, 0.013], [0.094, 0.011], [0.096, -0.011], [0.08, -0.014]], 0.027, { round: 0.004, bevel: 0.003, ...o }), m.bladeCoat, 0, 0, 0, blade);
  b.add(side([[-0.033, 0.021], [-0.041, 0.021], [-0.041, -0.027], [-0.033, -0.022]], 0.03, { round: 0.003, bevel: 0.002, ...o }), m.bladeCoat, 0, 0, 0, blade);
  // Ağız gövdesi: kaplamalı; alt kenarda parlak bileme şeridi
  b.add(side([
    [-0.041, 0.0125], [-0.142, 0.0125], [-0.188, 0.003], [-0.196, -0.002], [-0.172, -0.007], [-0.1, -0.0105], [-0.041, -0.0095],
  ], 0.0048, { round: 0.002, bevel: 0.0012, ...o }), m.bladeCoat, 0, 0, 0, blade);
  b.add(side([
    [-0.05, -0.008], [-0.1, -0.009], [-0.172, -0.0055], [-0.198, -0.001], [-0.206, -0.004], [-0.176, -0.013], [-0.1, -0.0165], [-0.05, -0.0145],
  ], 0.003, { round: 0.002, bevel: 0.0013, ...o }), m.steel, 0, 0, 0, blade);
  // Sırt dişleri ve kan oluğu
  b.hi(() => {
    for (let i = 0; i < 5; i++) b.add(side([[0, 0], [-0.008, 0], [-0.004, 0.005]], 0.004, { round: 0, bevel: 0.0008 }), m.bladeCoat, 0, 0.0125, -0.06 - i * 0.011, blade);
    b.add(rbox(0.005, 0.003, 0.07, 0.0012, 1), m.hole, 0, 0.004, -0.09, blade);
  });
  const muzzle = muzzleAt(kn, 0, -0.2);
  return { root, muzzle, mag: null, slide: kn, gripR: new THREE.Vector3(0, 0, 0.025), gripL: null, sightY: 0 };
};

/** Silah kimliği → model. */
export const MODELS: Record<number, Build> = { 0: rifle, 1: pistol, 2: smg, 3: shotgun, 4: sniper, 5: knife };

export function buildModel(id: number, m: GunMats, lo = false): GunModel {
  return (MODELS[id] ?? rifle)(m, lo);
}
