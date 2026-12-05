/**
 * BİRİNCİ ŞAHIS SİLAH GÖRÜNÜMÜ (viewmodel)
 *
 * Silah ve kollar ayrı bir sahnede, ayrı kamerayla çizilir; böylece duvara
 * yaklaşınca silah duvarın içine girmez ve görüş açısı (FOV) değişse de
 * silah aynı boyutta kalır.
 *
 * Silahlar: taarruz tüfeği, tabanca, hafif makineli, pompalı, keskin nişancı,
 * bıçak. Hepsi kodla üretilen orijinal tasarımlar (gerçek marka/model kopyası
 * değil). 4. aşamada CC0 modellerle değişebilir.
 *
 * Hareketler (hepsi sadece görsel, oyun mantığını etkilemez):
 * - sway / bob / ADS / geri tepme / şarjör değiştirme
 * - çekme: silah değişince yeni silah aşağıdan gelir
 * - bıçak: savurma (ateş), gösteri animasyonu (şarjör düğmesi), fırlatma
 * - el bombası atma: sol kol öne savrulur
 */
import * as THREE from "three";
import { mergeStatic } from "./merge.ts";

/** Namlu ağzı ateşi dokusu (tuvalde üretilir: yıldız biçimli parlama). */
function flashTexture(): THREE.Texture {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d")!;
  const grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grd.addColorStop(0, "rgba(255,250,220,1)");
  grd.addColorStop(0.2, "rgba(255,210,120,0.95)");
  grd.addColorStop(0.5, "rgba(255,140,40,0.4)");
  grd.addColorStop(1, "rgba(255,100,0,0)");
  g.fillStyle = grd;
  g.fillRect(0, 0, 128, 128);
  g.globalCompositeOperation = "lighter";
  g.translate(64, 64);
  for (let i = 0; i < 6; i++) {
    g.rotate(Math.PI / 3);
    const l = g.createLinearGradient(0, 0, 60, 0);
    l.addColorStop(0, "rgba(255,230,160,0.9)");
    l.addColorStop(1, "rgba(255,150,40,0)");
    g.fillStyle = l;
    g.beginPath();
    g.moveTo(0, -5); g.lineTo(62, 0); g.lineTo(0, 5);
    g.fill();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/** Ortak malzemeler (tüm silah modelleri paylaşır). */
class Mats {
  metal = new THREE.MeshStandardMaterial({ color: 0x2b2e33, roughness: 0.38, metalness: 0.85 });
  poly = new THREE.MeshStandardMaterial({ color: 0x3b3a34, roughness: 0.75, metalness: 0.05 });
  dark = new THREE.MeshStandardMaterial({ color: 0x15161a, roughness: 0.5, metalness: 0.6 });
  tan = new THREE.MeshStandardMaterial({ color: 0x8a7a5a, roughness: 0.8, metalness: 0.05 });
  wood = new THREE.MeshStandardMaterial({ color: 0x6b4126, roughness: 0.6, metalness: 0.05 });
  steel = new THREE.MeshStandardMaterial({ color: 0xc8ccd2, roughness: 0.18, metalness: 1 });
  lens = new THREE.MeshStandardMaterial({ color: 0x0a1a2a, roughness: 0.05, metalness: 0.9 });
  sleeve = new THREE.MeshStandardMaterial({ color: 0x4e5d3a, roughness: 0.9 });
  glove = new THREE.MeshStandardMaterial({ color: 0x23211e, roughness: 0.8 });
  red = new THREE.MeshBasicMaterial({ color: 0xff2020 });
  glass = new THREE.MeshBasicMaterial({ color: 0x88aacc, transparent: true, opacity: 0.12, depthWrite: false });
}

/** Bir silah modelinin görünüm bilgileri. */
interface GunView {
  root: THREE.Group;
  /** Namlu ucu (ateş ve iz mermisi başlangıcı). Bıçakta yok. */
  muzzle: THREE.Object3D;
  /** Şarjör (değiştirirken hareket eder). */
  mag: THREE.Group | null;
  /** Atışta geri giden parça (tabanca kızağı, pompalı kolu). */
  slide: THREE.Object3D | null;
  /** Kalçadan ve nişanlı tutuş konumu (kameraya göre). */
  hip: THREE.Vector3;
  ads: THREE.Vector3;
  kind: "long" | "pistol" | "knife";
  /** Nişan alınca dürbün görüntüsü (silah gizlenir). */
  scope: boolean;
  /** Atış sonrası pompa/sürgü hareketi (pompalı, keskin nişancı). */
  cycle: boolean;
}

type AddFn = (geo: THREE.BufferGeometry, mat: THREE.Material, x: number, y: number, z: number, parent?: THREE.Object3D) => THREE.Mesh;

function adder(root: THREE.Object3D): AddFn {
  return (geo, mat, x, y, z, parent = root) => {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x, y, z);
    parent.add(m);
    return m;
  };
}

const box = (w: number, h: number, d: number) => new THREE.BoxGeometry(w, h, d);
/** Z ekseni boyunca uzanan silindir (namlu, boru). */
function tube(r: number, len: number, seg = 10): THREE.BufferGeometry {
  const g = new THREE.CylinderGeometry(r, r, len, seg);
  g.rotateX(Math.PI / 2);
  return g;
}

/** Kırmızı nokta nişangah (tüfek ve hafif makineli). */
function redDot(m: Mats, parent: THREE.Object3D, y: number, z: number, size = 1): void {
  const sight = new THREE.Group();
  sight.position.set(0, y, z);
  sight.scale.setScalar(size);
  parent.add(sight);
  const add = adder(sight);
  add(box(0.036, 0.012, 0.07), m.dark, 0, -0.018, 0);
  const ring = new THREE.Mesh(new THREE.TorusGeometry(0.02, 0.0045, 6, 18), m.dark);
  ring.position.set(0, 0.004, -0.02);
  sight.add(ring);
  const glass = new THREE.Mesh(new THREE.CircleGeometry(0.018, 18), m.glass);
  glass.position.set(0, 0.004, -0.02);
  sight.add(glass);
  const dot = new THREE.Mesh(new THREE.CircleGeometry(0.0014 / size, 10), m.red);
  dot.position.set(0, 0.004, -0.021);
  sight.add(dot);
}

/** Kollar: iki elle tutulan silahlar (sağ el kabzada, sol el kundakta). */
function longArms(m: Mats, root: THREE.Object3D, rightZ: number, leftZ: number, leftY = -0.045): void {
  const add = adder(root);
  const rHand = add(box(0.05, 0.07, 0.09), m.glove, 0.012, -0.095, rightZ);
  rHand.rotation.x = 0.3;
  const rArm = add(new THREE.CylinderGeometry(0.035, 0.042, 0.4, 10), m.sleeve, 0.05, -0.17, rightZ + 0.185);
  rArm.rotation.set(1.05, 0, 0.18);
  add(box(0.06, 0.05, 0.1), m.glove, -0.012, leftY, leftZ);
  const lArm = add(new THREE.CylinderGeometry(0.035, 0.042, 0.42, 10), m.sleeve, -0.11, leftY - 0.085, leftZ + 0.18);
  lArm.rotation.set(1.2, 0, -0.85);
}

// ---------------------------------------------------------------------------
// Silah modelleri
// ---------------------------------------------------------------------------

function buildRifle(m: Mats): GunView {
  const root = new THREE.Group();
  const add = adder(root);
  add(box(0.05, 0.05, 0.3), m.metal, 0, 0, 0);
  add(box(0.046, 0.04, 0.24), m.metal, 0, -0.042, 0.01);
  add(box(0.026, 0.012, 0.3), m.dark, 0, 0.031, -0.02);
  for (let i = 0; i < 9; i++) add(box(0.03, 0.006, 0.012), m.dark, 0, 0.04, -0.15 + i * 0.03);
  add(box(0.056, 0.058, 0.24), m.poly, 0, -0.008, -0.27);
  for (let i = 0; i < 5; i++) add(box(0.058, 0.01, 0.025), m.dark, 0, 0.004, -0.37 + i * 0.045);
  add(tube(0.011, 0.2), m.dark, 0, 0, -0.48);
  add(tube(0.016, 0.055, 8), m.dark, 0, 0, -0.6);
  const muzzle = new THREE.Object3D();
  muzzle.position.set(0, 0, -0.64);
  root.add(muzzle);
  const grip = add(box(0.036, 0.1, 0.045), m.poly, 0, -0.1, 0.07);
  grip.rotation.x = 0.32;
  add(box(0.008, 0.006, 0.07), m.dark, 0, -0.07, 0.01);
  add(box(0.03, 0.03, 0.12), m.dark, 0, -0.01, 0.2);
  const stock = add(box(0.042, 0.075, 0.13), m.poly, 0, -0.02, 0.3);
  stock.rotation.x = -0.05;
  const mag = new THREE.Group();
  mag.position.set(0, -0.06, -0.06);
  root.add(mag);
  add(box(0.032, 0.15, 0.07), m.metal, 0, -0.07, 0, mag).rotation.x = -0.22;
  redDot(m, root, 0.058, -0.02);
  longArms(m, root, 0.075, -0.3);
  return {
    root, muzzle, mag, slide: null, kind: "long", scope: false, cycle: false,
    hip: new THREE.Vector3(0.14, -0.145, -0.34), ads: new THREE.Vector3(0, -0.062, -0.2),
  };
}

function buildSmg(m: Mats): GunView {
  const root = new THREE.Group();
  const add = adder(root);
  // Kısa, köşeli gövde + kısa namlu, önde dikey şarjör
  add(box(0.05, 0.065, 0.26), m.dark, 0, -0.005, -0.04);
  add(box(0.024, 0.01, 0.2), m.metal, 0, 0.032, -0.05);
  add(box(0.054, 0.04, 0.12), m.poly, 0, -0.012, -0.2);
  add(tube(0.012, 0.09), m.dark, 0, 0, -0.3);
  add(tube(0.017, 0.05, 8), m.metal, 0, 0, -0.36);
  const muzzle = new THREE.Object3D();
  muzzle.position.set(0, 0, -0.39);
  root.add(muzzle);
  const grip = add(box(0.034, 0.095, 0.042), m.poly, 0, -0.085, 0.06);
  grip.rotation.x = 0.28;
  // Önde tutamak
  add(box(0.03, 0.07, 0.03), m.poly, 0, -0.06, -0.2);
  // Tel dipçik (katlanmış)
  add(box(0.006, 0.006, 0.18), m.metal, 0.018, -0.005, 0.17);
  add(box(0.006, 0.006, 0.18), m.metal, -0.018, -0.005, 0.17);
  add(box(0.042, 0.05, 0.012), m.metal, 0, -0.01, 0.26);
  const mag = new THREE.Group();
  mag.position.set(0, -0.04, -0.07);
  root.add(mag);
  add(box(0.028, 0.16, 0.04), m.metal, 0, -0.08, 0, mag).rotation.x = -0.08;
  redDot(m, root, 0.052, -0.03, 0.85);
  longArms(m, root, 0.06, -0.2, -0.06);
  return {
    root, muzzle, mag, slide: null, kind: "long", scope: false, cycle: false,
    hip: new THREE.Vector3(0.13, -0.14, -0.32), ads: new THREE.Vector3(0, -0.055, -0.19),
  };
}

function buildShotgun(m: Mats): GunView {
  const root = new THREE.Group();
  const add = adder(root);
  add(box(0.048, 0.06, 0.22), m.metal, 0, -0.01, 0);
  add(tube(0.014, 0.52), m.dark, 0, 0.01, -0.36);
  add(tube(0.012, 0.42), m.dark, 0, -0.022, -0.31);
  // Arpacık (boncuk nişangah)
  add(new THREE.SphereGeometry(0.004, 8, 6), m.steel, 0, 0.028, -0.6);
  add(box(0.01, 0.008, 0.03), m.dark, 0, 0.025, 0.06);
  const muzzle = new THREE.Object3D();
  muzzle.position.set(0, 0.01, -0.63);
  root.add(muzzle);
  // Pompa kolu (atıştan sonra geri-ileri gider)
  const pump = new THREE.Group();
  pump.position.set(0, -0.022, -0.27);
  root.add(pump);
  add(box(0.05, 0.045, 0.15), m.wood, 0, 0, 0, pump);
  for (let i = 0; i < 4; i++) add(box(0.052, 0.006, 0.012), m.dark, 0, 0.0, -0.05 + i * 0.033, pump);
  const grip = add(box(0.036, 0.1, 0.05), m.wood, 0, -0.09, 0.09);
  grip.rotation.x = 0.4;
  const stock = add(box(0.045, 0.08, 0.24), m.wood, 0, -0.04, 0.27);
  stock.rotation.x = -0.12;
  add(box(0.008, 0.006, 0.07), m.dark, 0, -0.05, 0.03);
  // Sol el pompada
  const rHand = add(box(0.05, 0.07, 0.09), m.glove, 0.012, -0.095, 0.095);
  rHand.rotation.x = 0.35;
  const rArm = add(new THREE.CylinderGeometry(0.035, 0.042, 0.4, 10), m.sleeve, 0.05, -0.17, 0.28);
  rArm.rotation.set(1.05, 0, 0.18);
  add(box(0.06, 0.05, 0.1), m.glove, -0.01, -0.045, 0, pump);
  const lArm = add(new THREE.CylinderGeometry(0.035, 0.042, 0.42, 10), m.sleeve, -0.11, -0.12, 0.18, pump);
  lArm.rotation.set(1.2, 0, -0.85);
  return {
    root, muzzle, mag: null, slide: pump, kind: "long", scope: false, cycle: true,
    hip: new THREE.Vector3(0.14, -0.14, -0.33), ads: new THREE.Vector3(0, -0.032, -0.22),
  };
}

function buildSniper(m: Mats): GunView {
  const root = new THREE.Group();
  const add = adder(root);
  add(box(0.05, 0.055, 0.3), m.tan, 0, -0.01, 0);
  add(box(0.056, 0.06, 0.3), m.tan, 0, -0.012, -0.3);
  add(tube(0.012, 0.42), m.dark, 0, 0, -0.62);
  add(tube(0.02, 0.07, 8), m.dark, 0, 0, -0.85);
  const muzzle = new THREE.Object3D();
  muzzle.position.set(0, 0, -0.89);
  root.add(muzzle);
  // Dürbün: gövde + iki objektif + ayaklar
  add(tube(0.017, 0.28, 14), m.dark, 0, 0.065, -0.02);
  add(tube(0.024, 0.06, 14), m.dark, 0, 0.065, -0.18);
  add(tube(0.021, 0.04, 14), m.dark, 0, 0.065, 0.13);
  const lensF = add(new THREE.CircleGeometry(0.021, 16), m.lens, 0, 0.065, -0.211);
  lensF.rotation.y = Math.PI;
  add(box(0.014, 0.025, 0.02), m.dark, 0, 0.04, -0.1);
  add(box(0.014, 0.025, 0.02), m.dark, 0, 0.04, 0.06);
  add(tube(0.01, 0.02), m.dark, 0.02, 0.065, -0.02).rotation.y = Math.PI / 2;
  // Sürgü kolu (atıştan sonra hareket eder)
  const bolt = new THREE.Group();
  bolt.position.set(0.03, 0.005, 0.07);
  root.add(bolt);
  add(new THREE.CylinderGeometry(0.005, 0.005, 0.05, 6), m.steel, 0.02, -0.01, 0, bolt).rotation.z = Math.PI / 2.6;
  add(new THREE.SphereGeometry(0.01, 8, 6), m.steel, 0.04, -0.02, 0, bolt);
  const grip = add(box(0.036, 0.1, 0.045), m.tan, 0, -0.09, 0.15);
  grip.rotation.x = 0.35;
  const stock = add(box(0.046, 0.09, 0.26), m.tan, 0, -0.035, 0.36);
  stock.rotation.x = -0.06;
  add(box(0.03, 0.03, 0.14), m.tan, 0, 0.025, 0.34);
  add(box(0.008, 0.006, 0.07), m.dark, 0, -0.05, 0.09);
  const mag = new THREE.Group();
  mag.position.set(0, -0.04, 0.0);
  root.add(mag);
  add(box(0.03, 0.06, 0.08), m.dark, 0, -0.03, 0, mag);
  longArms(m, root, 0.155, -0.33);
  return {
    root, muzzle, mag, slide: bolt, kind: "long", scope: true, cycle: true,
    hip: new THREE.Vector3(0.16, -0.16, -0.46), ads: new THREE.Vector3(0, -0.065, -0.2),
  };
}

function buildPistol(m: Mats): GunView {
  const root = new THREE.Group();
  const add = adder(root);
  const slide = new THREE.Group();
  root.add(slide);
  add(box(0.032, 0.034, 0.19), m.metal, 0, 0.01, -0.06, slide);
  for (let i = 0; i < 6; i++) add(box(0.034, 0.024, 0.004), m.dark, 0, 0.012, 0.0 + i * 0.006, slide);
  add(box(0.006, 0.008, 0.006), m.dark, 0, 0.031, -0.145, slide);
  add(box(0.016, 0.008, 0.006), m.dark, 0, 0.031, 0.025, slide);
  add(box(0.03, 0.026, 0.16), m.poly, 0, -0.018, -0.05);
  add(tube(0.006, 0.02), m.dark, 0, 0.008, -0.16);
  const muzzle = new THREE.Object3D();
  muzzle.position.set(0, 0.008, -0.17);
  root.add(muzzle);
  const grip = add(box(0.03, 0.11, 0.046), m.poly, 0, -0.075, 0.0);
  grip.rotation.x = 0.22;
  add(box(0.006, 0.005, 0.045), m.dark, 0, -0.036, -0.045);
  const mag = new THREE.Group();
  mag.position.set(0, -0.03, 0.005);
  root.add(mag);
  add(box(0.024, 0.1, 0.034), m.metal, 0, -0.06, 0, mag).rotation.x = 0.22;
  // İki el kabzada
  const rHand = add(box(0.048, 0.075, 0.07), m.glove, 0.012, -0.075, 0.01);
  rHand.rotation.x = 0.22;
  add(box(0.04, 0.06, 0.07), m.glove, -0.02, -0.08, 0.0).rotation.set(0.22, 0, 0.3);
  const rArm = add(new THREE.CylinderGeometry(0.034, 0.04, 0.42, 10), m.sleeve, 0.06, -0.15, 0.2);
  rArm.rotation.set(1.15, 0, 0.25);
  const lArm = add(new THREE.CylinderGeometry(0.034, 0.04, 0.42, 10), m.sleeve, -0.08, -0.15, 0.2);
  lArm.rotation.set(1.15, 0, -0.35);
  return {
    root, muzzle, mag, slide, kind: "pistol", scope: false, cycle: false,
    hip: new THREE.Vector3(0.12, -0.13, -0.33), ads: new THREE.Vector3(0, -0.034, -0.3),
  };
}

function buildKnife(m: Mats): GunView {
  const root = new THREE.Group();
  const add = adder(root);
  // Bıçak ileri ve biraz yukarı bakar; sap elde
  const knife = new THREE.Group();
  knife.rotation.set(0.35, 0, 0.2);
  root.add(knife);
  // Sap + ağız ayrı grupta: gösteri animasyonunda el sabit kalır, bıçak elde döner
  const blade = new THREE.Group();
  knife.add(blade);
  knife.userData.blade = blade;
  const kadd = adder(blade);
  kadd(box(0.026, 0.03, 0.11), m.poly, 0, 0, 0.02);
  for (let i = 0; i < 4; i++) kadd(box(0.028, 0.032, 0.006), m.dark, 0, 0, -0.01 + i * 0.022);
  kadd(box(0.05, 0.012, 0.012), m.dark, 0, 0, -0.04);
  // Ağız: geniş gövde + sivri uç (döndürülmüş kutu) + sırt dişleri
  kadd(box(0.004, 0.032, 0.15), m.steel, 0, 0.002, -0.12);
  const tip = kadd(box(0.004, 0.024, 0.024), m.steel, 0, 0.0, -0.198);
  tip.rotation.x = Math.PI / 4;
  for (let i = 0; i < 4; i++) kadd(box(0.005, 0.006, 0.008), m.steel, 0, 0.019, -0.08 - i * 0.014);
  const muzzle = new THREE.Object3D();
  muzzle.position.set(0, 0, -0.2);
  knife.add(muzzle);
  adder(knife)(box(0.05, 0.065, 0.08), m.glove, 0.005, -0.005, 0.03);
  const rArm = add(new THREE.CylinderGeometry(0.035, 0.042, 0.42, 10), m.sleeve, 0.05, -0.12, 0.2);
  rArm.rotation.set(1.1, 0, 0.2);
  return {
    root, muzzle, mag: null, slide: knife, kind: "knife", scope: false, cycle: false,
    hip: new THREE.Vector3(0.15, -0.16, -0.32), ads: new THREE.Vector3(0.15, -0.16, -0.32),
  };
}

/** Modeli kurar ve hareketsiz parçalarını birleştirir (daha az çizim çağrısı, görüntü aynı). */
function buildGun(id: number, m: Mats): GunView {
  const view = (BUILDERS[id] ?? buildRifle)(m);
  mergeStatic(view.root, new Set([view.mag, view.slide, view.muzzle].filter((o): o is THREE.Object3D => !!o)));
  return view;
}

/** Silah kimliği → model üretici. */
const BUILDERS: Record<number, (m: Mats) => GunView> = {
  0: buildRifle, 1: buildPistol, 2: buildSmg, 3: buildShotgun, 4: buildSniper, 5: buildKnife,
};

export class ViewModel {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(54, 1, 0.01, 10);
  /** Kamera önündeki taşıyıcı: tüm hareketler bunun üzerinde. */
  private rig = new THREE.Group();
  private mats = new Mats();
  private models = new Map<number, GunView>();
  private gun!: GunView;
  private weaponId = -1;
  private flash: THREE.Mesh;
  private flashLight: THREE.PointLight;
  /** El bombası atarken görünen sol el + bomba. */
  private throwHand = new THREE.Group();

  // Hareket durumları
  private swayX = 0;
  private swayY = 0;
  private bobT = 0;
  private bobAmt = 0;
  private adsK = 0;
  private kick = 0;
  private kickRot = 0;
  private kickSide = 0;
  private flashT = 0;
  private landK = 0;
  /** Çekme animasyonu (1 → 0). */
  private drawK = 0;
  /** Bıçak savurma (1 → 0) ve yönü. */
  private slashK = 0;
  private slashDir = 1;
  /**
   * Bıçak kombosu: art arda vuruşlarda sağdan sola kesik → soldan sağa kesik →
   * ileri saplama. Ara verilirse (KNIFE_COMBO_GAP) baştan başlar.
   */
  private comboStep = 0;
  private lastSlash = -10;
  private clock = 0;
  /** Bu savurmanın türü: 0 kesik, 1 saplama. */
  private slashKind = 0;
  /** Bıçak isabet sarsıntısı (1 → 0): rakibe değince el geri teper. */
  private knifeHitK = 0;
  /** Bıçak gösterisi (0 → 1, süre boyunca ilerler) ve türü (sırayla değişir). */
  private inspectK = -1;
  private inspectKind = 0;
  /** Bıçak fırlatma (1 → 0): bıçak omuz üstünden atılır, yenisi aşağıdan gelir. */
  private knifeThrowK = 0;
  /** Fırlatma (1 → 0). */
  private throwK = 0;
  /** Pompa/sürgü (1 → 0, atıştan biraz sonra başlar). */
  private cycleK = 0;
  private cycleDelay = 0;
  private slideK = 0;

  constructor() {
    this.scene.add(this.camera);
    this.camera.add(this.rig);

    const key = new THREE.DirectionalLight(0xfff0d8, 2.2);
    key.position.set(0.5, 1, 0.3);
    const fill = new THREE.HemisphereLight(0xcfe0ff, 0x4a4238, 1.1);
    this.scene.add(key, fill);

    // Namlu ağzı ateşi (namlu ucuna taşınır)
    const fmat = new THREE.MeshBasicMaterial({ map: flashTexture(), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide });
    this.flash = new THREE.Mesh(new THREE.PlaneGeometry(0.16, 0.16), fmat);
    this.flash.visible = false;
    const side = this.flash.clone();
    side.rotation.y = Math.PI / 2;
    side.scale.set(1.6, 0.6, 1);
    this.flash.add(side);
    this.flashLight = new THREE.PointLight(0xffb060, 0, 1.2, 2);

    // Atış eli: eldiven + yeşil bomba
    const m = this.mats;
    const add = adder(this.throwHand);
    add(box(0.055, 0.06, 0.08), m.glove, 0, 0, 0);
    add(new THREE.SphereGeometry(0.032, 12, 10), new THREE.MeshStandardMaterial({ color: 0x3d4a2c, roughness: 0.7 }), 0, 0.045, -0.02);
    add(new THREE.CylinderGeometry(0.035, 0.042, 0.4, 10), m.sleeve, -0.02, -0.08, 0.2).rotation.set(1.1, 0, -0.3);
    this.throwHand.visible = false;
    this.camera.add(this.throwHand);

    this.setWeapon(0, true);
  }

  /** Elde tutulan silahı değiştirir. `instant`: çekme animasyonu olmadan. */
  setWeapon(id: number, instant = false): void {
    if (id === this.weaponId) return;
    let view = this.models.get(id);
    if (!view) {
      view = buildGun(id, this.mats);
      this.models.set(id, view);
    }
    if (this.gun) this.rig.remove(this.gun.root);
    this.gun = view;
    this.rig.add(view.root);
    // Işık silahın içinde değil kamerada durur: dürbünde silah gizlenince ışık sayısı
    // değişmez (değişirse tüm shader'lar yeniden derlenir ve oyun takılır)
    view.muzzle.add(this.flash);
    if (!this.flashLight.parent) this.camera.add(this.flashLight);
    this.weaponId = id;
    this.drawK = instant ? 0 : 1;
    this.inspectK = -1;
    this.slashK = 0;
    this.knifeThrowK = 0;
    this.comboStep = 0;
    this.cycleK = 0;
  }

  /**
   * Tüm silah modellerini şimdiden kur ve derlemeye hazırla (ilk silah değiştirmede
   * takılma olmasın). Modeller geçici olarak sahneye eklenir; dönen fonksiyon geri alır.
   */
  stageAllForPrewarm(): () => void {
    const added: THREE.Object3D[] = [];
    for (const id of Object.keys(BUILDERS).map(Number)) {
      let view = this.models.get(id);
      if (!view) { view = buildGun(id, this.mats); this.models.set(id, view); }
      if (view !== this.gun) { this.rig.add(view.root); added.push(view.root); }
    }
    const hand = this.throwHand.visible;
    this.throwHand.visible = true;
    return () => {
      for (const o of added) this.rig.remove(o);
      this.throwHand.visible = hand;
    };
  }

  /** Nişan alınca dürbün mü açılıyor (keskin nişancı)? */
  get hasScope(): boolean {
    return this.gun.scope;
  }

  /** Nişan geçişinin ne kadarı tamamlandı (0..1). */
  get adsAmount(): number {
    return this.adsK;
  }

  resize(aspect: number): void {
    this.camera.aspect = aspect;
    this.camera.updateProjectionMatrix();
  }

  /** Atış: geri tepme ve namlu ağzı ateşi; bıçakta savurma. */
  fire(kick: number): void {
    if (this.gun.kind === "knife") {
      // Kombo: hızlı art arda vuruşlarda üçüncü vuruş ileri saplama
      this.comboStep = this.clock - this.lastSlash < KNIFE_COMBO_GAP ? (this.comboStep + 1) % 3 : 0;
      this.lastSlash = this.clock;
      this.slashKind = this.comboStep === 2 ? 1 : 0;
      this.slashDir = this.comboStep === 1 ? -1 : 1;
      this.slashK = 1;
      this.inspectK = -1;
      return;
    }
    this.kick = Math.min(this.kick + 0.022 * kick, 0.05);
    this.kickRot = Math.min(this.kickRot + 0.06 * kick, 0.2);
    this.kickSide = (Math.random() - 0.5) * 0.03 * kick;
    this.flashT = 0.05;
    this.flash.rotation.z = Math.random() * Math.PI;
    const sc = 0.8 + Math.random() * 0.5;
    this.flash.scale.set(sc, sc, sc);
    if (this.gun.kind === "pistol") this.slideK = 1;
    if (this.gun.cycle) { this.cycleDelay = 0.18; }
  }

  /** Bıçak gösterisi (bıçaktayken şarjör düğmesi): bıçağı elde çevirir. */
  inspect(): void {
    if (this.gun.kind === "knife" && this.inspectK < 0 && this.drawK <= 0 && this.knifeThrowK <= 0) {
      this.inspectK = 0;
      this.inspectKind = (this.inspectKind + 1) % 3;
    }
  }

  /** Bıçak rakibe değdi: el kısa bir an geri teper (vuruş hissi). */
  knifeHit(): void {
    if (this.gun.kind === "knife") this.knifeHitK = 1;
  }

  /** Fırlatma animasyonu: el bombasında boş el, bıçakta elindeki bıçak atılır. */
  throwAnim(knife = false): void {
    this.inspectK = -1;
    if (knife && this.gun.kind === "knife") { this.knifeThrowK = 1; return; }
    this.throwK = 1;
  }

  land(): void {
    this.landK = 1;
  }

  /** Namlu ucunun viewmodel sahnesindeki konumu (iz mermisi başlangıcı için). */
  muzzleWorld(out: THREE.Vector3): THREE.Vector3 {
    return this.gun.muzzle.getWorldPosition(out);
  }

  /**
   * Her kare.
   * @param lookDX/lookDY bu karedeki bakış değişimi (rad) → sway
   * @param speed yatay hız (m/sn) → bob
   * @param ads nişan alıyor mu
   * @param reloadK şarjör değiştirme ilerlemesi (0 = yok, 0..1)
   */
  update(dt: number, lookDX: number, lookDY: number, speed: number, grounded: boolean, ads: boolean, reloadK: number, crouch: number): void {
    const g = this.gun;
    const k = Math.min(1, dt * 12);
    const swayScale = ads ? 0.15 : 1;
    this.swayX += (-lookDX * 0.9 * swayScale - this.swayX) * k;
    this.swayY += (lookDY * 0.9 * swayScale - this.swayY) * k;
    this.swayX = THREE.MathUtils.clamp(this.swayX, -0.05, 0.05);
    this.swayY = THREE.MathUtils.clamp(this.swayY, -0.05, 0.05);

    const target = grounded ? Math.min(1, speed / 5.6) : 0;
    this.bobAmt += (target - this.bobAmt) * Math.min(1, dt * 8);
    this.bobT += dt * (6 + speed * 0.9);
    const bobS = ads ? 0.18 : 1;
    const bx = Math.sin(this.bobT) * 0.012 * this.bobAmt * bobS;
    const by = -Math.abs(Math.cos(this.bobT)) * 0.012 * this.bobAmt * bobS;

    const adsTarget = ads && reloadK <= 0 && g.kind !== "knife" && this.drawK <= 0 ? 1 : 0;
    this.adsK += (adsTarget - this.adsK) * Math.min(1, dt * 14);
    const a = this.adsK;

    this.kick += (0 - this.kick) * Math.min(1, dt * 16);
    this.kickRot += (0 - this.kickRot) * Math.min(1, dt * 12);
    this.kickSide += (0 - this.kickSide) * Math.min(1, dt * 10);
    this.landK += (0 - this.landK) * Math.min(1, dt * 7);
    this.drawK = Math.max(0, this.drawK - dt / 0.4);
    this.clock += dt;
    this.slashK = Math.max(0, this.slashK - dt / (this.slashKind === 1 ? 0.42 : 0.34));
    this.knifeHitK = Math.max(0, this.knifeHitK - dt / 0.18);
    this.knifeThrowK = Math.max(0, this.knifeThrowK - dt / 0.85);
    this.throwK = Math.max(0, this.throwK - dt / 0.55);
    this.slideK = Math.max(0, this.slideK - dt / 0.08);
    if (this.cycleDelay > 0) {
      this.cycleDelay -= dt;
      if (this.cycleDelay <= 0) this.cycleK = 1;
    }
    this.cycleK = Math.max(0, this.cycleK - dt / 0.45);
    if (this.inspectK >= 0) {
      this.inspectK += dt / (this.inspectKind === 1 ? 1.5 : 1.4);
      if (this.inspectK >= 1) this.inspectK = -1;
    }

    // Şarjör değiştirme: silah aşağı ve yana yatar, şarjör çıkıp girer
    const r = reloadK > 0 ? Math.sin(Math.min(1, reloadK) * Math.PI) : 0;
    const magOut = reloadK > 0 ? Math.max(0, Math.sin(Math.min(1, reloadK * 1.15) * Math.PI)) : 0;
    // Çekme: aşağıdan dönerek gelir (yumuşak bitiş)
    const d = this.drawK * this.drawK;
    // Fırlatma: silah aşağı iner, el öne savrulur
    const th = Math.sin(this.throwK * Math.PI);

    const pos = this.rig.position;
    pos.lerpVectors(g.hip, g.ads, a);
    pos.x += bx + this.swayX * (1 - a * 0.8);
    pos.y += by + this.swayY * (1 - a * 0.8) - r * 0.06 - this.landK * 0.025 - crouch * 0.01 * (1 - a) - d * 0.25 - th * 0.12;
    pos.z += this.kick * (1 - a * 0.5);
    this.rig.rotation.set(
      this.kickRot * (1 - a * 0.6) + r * 0.35 + this.swayY * 2 - d * 0.9,
      this.swayX * 2 + this.kickSide,
      r * 0.6 + bx * 2 + (1 - a) * 0.02 + d * 0.4,
    );

    // Bıçak: savurma (çapraz kesik) ve gösteri (elde çevirme)
    if (g.kind === "knife" && g.slide) this.animateKnife(g.slide, d);
    if (g.kind === "pistol" && g.slide) g.slide.position.z = this.slideK * 0.035;
    if (g.cycle && g.slide && g.kind === "long") {
      const c = Math.sin(this.cycleK * Math.PI);
      if (g.scope) g.slide.position.z = 0.07 + c * 0.06; // sürgü geri
      else g.slide.position.z = -0.27 + c * 0.08;        // pompa geri
    }
    if (g.mag) {
      const base = g.mag.userData.baseY ?? (g.mag.userData.baseY = g.mag.position.y);
      g.mag.position.y = base - magOut * 0.22;
      g.mag.visible = magOut < 0.95;
    }

    // Fırlatma eli
    this.throwHand.visible = this.throwK > 0;
    if (this.throwK > 0) {
      const t = 1 - this.throwK;
      // Geriye kurulma → öne savurma
      const wind = t < 0.35 ? t / 0.35 : 1 - (t - 0.35) / 0.65;
      this.throwHand.position.set(-0.12 + t * 0.06, -0.12 + wind * 0.1, -0.3 - (t > 0.35 ? (t - 0.35) * 0.5 : -wind * 0.05));
      this.throwHand.rotation.set(-wind * 0.8, 0, 0.3);
      this.throwHand.children[1].visible = t < 0.5; // bomba elden çıktı
    }

    // Dürbün: tam nişanda silah görünmez (ekranda dürbün görüntüsü var)
    this.rig.visible = !(g.scope && a > 0.85);

    this.flashT -= dt;
    const fOn = this.flashT > 0 && this.rig.visible;
    this.flash.visible = fOn;
    this.flashLight.intensity = fOn ? 6 : 0;
    if (fOn) {
      g.muzzle.getWorldPosition(this.lightPos);
      this.flashLight.position.copy(this.camera.worldToLocal(this.lightPos));
    }
  }

  private lightPos = new THREE.Vector3();

  /**
   * Bıçak animasyonları (öncelik sırasıyla): fırlatma, savurma/saplama, gösteri,
   * çekme sırasında elde çevirme, boşta hafif nefes salınımı.
   * @param draw çekme ilerlemesi (1 → 0, karesi alınmış)
   */
  private animateKnife(knife: THREE.Object3D, draw: number): void {
    const blade = knife.userData.blade as THREE.Group;
    const P = knife.position, Rt = knife.rotation;
    // Dinlenme duruşu + nefes (çok hafif)
    const br = Math.sin(this.clock * 1.6);
    P.set(0, br * 0.002, 0);
    Rt.set(0.35 + br * 0.015, 0, 0.2);
    blade.rotation.set(0, 0, 0);
    blade.visible = true;

    if (this.knifeThrowK > 0) {
      // Fırlatma: geriye kurulma (omuz üstü) → öne savurma, bıçak elden çıkar;
      // ardından yeni bıçak aşağıdan gelir
      const t = 1 - this.knifeThrowK;
      if (t < 0.22) {
        const w = easeOut(t / 0.22);
        P.set(0.03 * w, 0.09 * w, 0.06 * w);
        Rt.set(0.35 + 1.3 * w, 0.2 * w, 0.2 - 0.3 * w);
      } else if (t < 0.4) {
        const f = easeIn((t - 0.22) / 0.18);
        P.set(0.03 - 0.06 * f, 0.09 - 0.07 * f, 0.06 - 0.22 * f);
        Rt.set(1.65 - 2.2 * f, 0.2, -0.1);
        blade.visible = f < 0.6; // bıçak elden çıktı
      } else {
        // Boş el aşağı iner, yeni bıçak yukarı gelir
        const r = (t - 0.4) / 0.6;
        const down = r < 0.4 ? easeIn(r / 0.4) : 1 - easeOut((r - 0.4) / 0.6);
        P.set(-0.03 * (1 - r), -0.3 * down, -0.16 * (1 - r));
        Rt.set(-0.55 * (1 - r) + 0.35 * r - 0.6 * down, 0, 0.2);
        blade.visible = r >= 0.4;
      }
    } else if (this.slashK > 0) {
      const t = 1 - this.slashK;
      if (this.slashKind === 1) {
        // Saplama: kısa geri çekme → hızlı ileri itme → geri dönüş
        const back = t < 0.2 ? easeOut(t / 0.2) : 0;
        const thrust = t < 0.2 ? 0 : t < 0.45 ? easeOut((t - 0.2) / 0.25) : 1 - easeInOut((t - 0.45) / 0.55);
        P.set(-0.04 * thrust, 0.02 * thrust - 0.01 * back, 0.05 * back - 0.2 * thrust);
        Rt.set(0.35 - 0.5 * thrust + 0.2 * back, 0.15 * thrust, 0.2 - 1.5 * thrust);
      } else {
        // Kesik: hazırlık (karşı yöne kurulma) → hızlı çapraz kesik → takip ve dönüş
        const dir = this.slashDir;
        let u: number; // -1 kurulma ... +1 kesik sonu
        if (t < 0.18) u = -easeOut(t / 0.18) * 0.6;
        else if (t < 0.42) u = -0.6 + 1.6 * easeIn((t - 0.18) / 0.24);
        else u = 1 - easeInOut((t - 0.42) / 0.58);
        const arc = Math.sin(Math.min(1, Math.max(0, (u + 0.6) / 1.6)) * Math.PI); // kesiğin ortasında en önde
        P.set(-u * 0.11 * dir, u * 0.04 - arc * 0.01, -arc * 0.11);
        Rt.set(0.35 - arc * 0.7 + u * 0.15, u * 0.7 * dir, 0.2 + u * 1.25 * dir);
      }
    } else if (this.inspectK >= 0) {
      const t = this.inspectK;
      const up = easeInOut(Math.min(1, t / 0.2)) * (1 - easeInOut(Math.max(0, (t - 0.82) / 0.18)));
      if (this.inspectKind === 0) {
        // Elde çevirme: el ortaya kalkar, bıçak iki tur döner
        P.set(-0.07 * up, 0.05 * up, -0.02 * up);
        Rt.set(0.35 + 0.25 * up, -0.5 * up, 0.2 - 0.9 * up);
        const spin = t < 0.15 ? 0 : t > 0.85 ? 1 : (t - 0.15) / 0.7;
        blade.rotation.z = (1 - Math.cos(spin * Math.PI)) * Math.PI * 2;
      } else if (this.inspectKind === 1) {
        // Havaya atıp yakalama: bıçak yukarı uçar, takla atar, ele düşer
        P.set(-0.05 * up, 0.03 * up, 0);
        Rt.set(0.35 + 0.1 * up, -0.2 * up, 0.2 - 0.3 * up);
        if (t > 0.25 && t < 0.75) {
          const f = (t - 0.25) / 0.5;
          blade.position.set(0, 0.16 * 4 * f * (1 - f), 0); // parabol
          blade.rotation.x = -f * Math.PI * 2;               // tam takla
        } else blade.position.set(0, 0, 0);
        // Yakalarken el hafifçe aşağı iner
        if (t > 0.72 && t < 0.85) P.y -= Math.sin(((t - 0.72) / 0.13) * Math.PI) * 0.02;
      } else {
        // Ağzı inceleme: bıçağı yüze yaklaştırır, bileği çevirip iki yüzünü gösterir
        const turn = t < 0.25 ? 0 : t > 0.8 ? 1 : (t - 0.25) / 0.55;
        P.set(-0.09 * up, 0.06 * up, 0.04 * up);
        Rt.set(0.35 + 0.1 * up, -1.1 * up + Math.sin(turn * Math.PI * 2) * 0.5 * up, 0.2 + 1.2 * up);
        blade.rotation.z = Math.sin(turn * Math.PI) * Math.PI * up;
      }
      blade.position.y = this.inspectKind === 1 ? blade.position.y : 0;
    } else if (draw > 0) {
      // Çekme: bıçak ters tutuştan elde bir tur dönerek gelir
      blade.rotation.x = draw * Math.PI * 2;
    }
    if (this.inspectK < 0 || this.inspectKind !== 1) blade.position.set(0, 0, 0);
    // İsabet: el kısa geri teper
    if (this.knifeHitK > 0) {
      const h = Math.sin(this.knifeHitK * Math.PI);
      P.z += h * 0.025;
      Rt.x += h * 0.12;
    }
  }
}

/** Bıçak kombosunda vuruşlar arası en fazla süre (sn). */
const KNIFE_COMBO_GAP = 0.75;

const easeIn = (x: number) => x * x;
const easeOut = (x: number) => 1 - (1 - x) * (1 - x);
const easeInOut = (x: number) => (x < 0.5 ? 2 * x * x : 1 - 2 * (1 - x) * (1 - x));
