/**
 * ELDİVENLİ ELLER VE KOLLAR (birinci şahıs)
 *
 * Eller avuç + parmak boğumları + başparmaktan oluşur ve tuttuğu yeri gerçekten sarar:
 * - gripHand: kabzayı tutan el (parmaklar önden dolanır, işaret parmağı tetikte,
 *   başparmak sol yanda). Bıçak sapında da kullanılır.
 * - supportHand: el koruyucuyu alttan kavrayan destek eli.
 * - pistolSupport: tabancada sağ eli saran sol el.
 * - forearm: iki nokta arasında kumaş kol + eldiven bileği.
 */
import * as THREE from "three";
import { Builder, GunMats, capsule, rbox } from "./kit.ts";

const X = new THREE.Vector3(1, 0, 0);
const Y = new THREE.Vector3(0, 1, 0);

/** Parmak boğumu: `a` noktasından `b` noktasına kapsül. */
function bone(b: Builder, mat: THREE.Material, r: number, a: THREE.Vector3, c: THREE.Vector3, parent: THREE.Object3D): void {
  const dir = c.clone().sub(a);
  const len = Math.max(0.001, dir.length() - 2 * r);
  const m = b.add(capsule(r, len, b.lo ? 6 : 8), mat, (a.x + c.x) / 2, (a.y + c.y) / 2, (a.z + c.z) / 2, parent);
  m.quaternion.setFromUnitVectors(Y, dir.normalize());
}

const v = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);

/**
 * Kabzayı tutan sağ el. Yerel düzen: kabzanın üstü (0,0,0), kabza -Y yönünde iner,
 * önü -Z, el sağda (+X). `gw` kabza genişliği, `gd` derinliği (önden arkaya).
 * `trigger`: işaret parmağı tetik deliğine girer (yoksa düz uzanır).
 */
export function gripHand(m: GunMats, gw: number, gd: number, opts: { trigger?: boolean; lo?: boolean } = {}): THREE.Group {
  const g = new THREE.Group();
  const b = new Builder(g, opts.lo);
  const hw = gw / 2, hd = gd / 2;
  // Avuç ve elin sırtı: kabzanın sağ-arka yüzünü kaplar
  b.add(rbox(0.026, 0.084, 0.07, 0.012, 3), m.glove, hw + 0.012, -0.046, 0.004, g, 0, 0.32, 0);
  // Avuç içinin arkadaki kısmı (kabzanın arkasını sarar)
  b.add(rbox(gw + 0.01, 0.07, 0.02, 0.009, 3), m.glove, 0.002, -0.05, hd + 0.008, g);
  // Elin sırtında koruyucu ped ve parmak eklemi bandı
  b.add(rbox(0.007, 0.05, 0.044, 0.003, 2), m.glovePad, hw + 0.026, -0.044, -0.004, g, 0, 0.32, 0);
  // Üç parmak (orta, yüzük, serçe): önden dolanır, uçları sol yanda geriye kıvrılır
  for (let i = 0; i < 3; i++) {
    const y = -0.026 - i * 0.021;
    const r = i === 2 ? 0.0082 : 0.0093;
    const zf = -hd - r * 0.9;
    const k0 = v(hw + 0.012, y, zf + 0.012), k1 = v(hw - 0.002, y, zf), k2 = v(-hw + 0.002, y - 0.002, zf), k3 = v(-hw - r * 0.8, y - 0.003, zf + 0.016);
    bone(b, m.glove, r, k0, k1, g);
    bone(b, m.glove, r, k1, k2, g);
    bone(b, m.glove, r * 0.95, k2, k3, g);
    b.hi(() => b.add(rbox(0.006, r * 1.6, r * 1.8, 0.002, 1), m.glovePad, hw + 0.012, y, zf + 0.012, g)); // eklem pedi
  }
  // İşaret parmağı: tetiğe uzanır ya da gövde yanında düz durur
  const iy = -0.004;
  const i0 = v(hw + 0.012, iy, -hd + 0.004), i1 = v(hw + 0.006, iy, -hd - 0.026);
  bone(b, m.glove, 0.0088, i0, i1, g);
  if (opts.trigger) bone(b, m.glove, 0.0082, i1, v(0.002, iy - 0.014, -hd - 0.036), g);
  else bone(b, m.glove, 0.0082, i1, v(hw + 0.004, iy, -hd - 0.05), g);
  // Başparmak: sol yanda öne uzanır
  const t0 = v(-hw - 0.004, -0.012, hd + 0.004), t1 = v(-hw - 0.009, -0.004, -0.002), t2 = v(-hw - 0.008, 0.0, -0.026);
  bone(b, m.glove, 0.0098, t0, t1, g);
  bone(b, m.glove, 0.009, t1, t2, g);
  return g;
}

/**
 * El koruyucuyu alttan kavrayan sol el. Yerel düzen: el koruyucu ekseni Z, merkez (0,0,0),
 * `r` yarım genişlik. Parmaklar sağ yandan yukarı sarılır, başparmak sol üstte.
 */
export function supportHand(m: GunMats, r: number, lo = false): THREE.Group {
  const g = new THREE.Group();
  const b = new Builder(g, lo);
  // Avuç: alt-sol çapraz
  b.add(rbox(0.07, 0.026, 0.074, 0.012, 3), m.glove, -0.008, -r - 0.012, 0.004, g, 0, 0, -0.35);
  b.add(rbox(0.044, 0.007, 0.05, 0.003, 2), m.glovePad, -0.022, -r - 0.026, 0.006, g, 0, 0, -0.35);
  // Dört parmak: alttan sağ yana, uçları sağ üste kıvrılır
  for (let i = 0; i < 4; i++) {
    const z = -0.028 + i * 0.019;
    const rr = i === 3 ? 0.0078 : 0.0088;
    const a = v(r * 0.55, -r - 0.006, z), c = v(r + rr * 0.8, -r * 0.2, z), d = v(r * 0.65, r * 0.62, z + 0.002);
    bone(b, m.glove, rr, a, c, g);
    bone(b, m.glove, rr * 0.94, c, d, g);
  }
  // Başparmak: sol yanda öne doğru
  const t0 = v(-r - 0.012, -r * 0.6, 0.03), t1 = v(-r - 0.008, -0.002, -0.004), t2 = v(-r * 0.75, r * 0.45, -0.03);
  bone(b, m.glove, 0.0098, t0, t1, g);
  bone(b, m.glove, 0.009, t1, t2, g);
  return g;
}

/** Tabancada sağ eli saran sol el (gripHand ile aynı yerel düzen). */
export function pistolSupport(m: GunMats, gw: number, gd: number, lo = false): THREE.Group {
  const g = new THREE.Group();
  const b = new Builder(g, lo);
  const hw = gw / 2, hd = gd / 2;
  b.add(rbox(0.026, 0.074, 0.068, 0.012, 3), m.glove, -hw - 0.022, -0.058, -0.002, g, 0, -0.3, 0);
  b.add(rbox(0.007, 0.044, 0.04, 0.003, 2), m.glovePad, -hw - 0.036, -0.058, -0.004, g, 0, -0.3, 0);
  // Parmaklar sağ elin parmaklarının üstünden önden sarar
  for (let i = 0; i < 3; i++) {
    const y = -0.034 - i * 0.02;
    const r = 0.0088;
    const zf = -hd - 0.025;
    bone(b, m.glove, r, v(-hw - 0.016, y, zf + 0.014), v(-hw - 0.002, y, zf), g);
    bone(b, m.glove, r, v(-hw - 0.002, y, zf), v(hw + 0.008, y - 0.002, zf + 0.004), g);
    bone(b, m.glove, r * 0.95, v(hw + 0.008, y - 0.002, zf + 0.004), v(hw + 0.02, y - 0.003, zf + 0.018), g);
  }
  // Başparmak: sağ başparmağın altında, gövdenin sol yanında öne uzanır
  bone(b, m.glove, 0.0098, v(-hw - 0.018, -0.03, 0.01), v(-hw - 0.012, -0.016, -0.02), g);
  bone(b, m.glove, 0.009, v(-hw - 0.012, -0.016, -0.02), v(-hw - 0.008, -0.012, -0.046), g);
  return g;
}

/**
 * Kol: `wrist` (bilek) noktasından `elbow` noktasına kumaş kol; bilekte eldiven ağzı.
 * Noktalar `parent` yerel koordinatında.
 */
export function forearm(m: GunMats, parent: THREE.Object3D, wrist: THREE.Vector3, elbow: THREE.Vector3, lo = false): void {
  const b = new Builder(parent, lo);
  const dir = elbow.clone().sub(wrist);
  const len = dir.length();
  dir.normalize();
  const q = new THREE.Quaternion().setFromUnitVectors(Y, dir);
  // Eldiven ağzı (bilek), kol (dirseğe doğru kalınlaşır), kıvrılmış kol ağzı
  const cuffGeo = new THREE.CylinderGeometry(0.03, 0.028, 0.05, lo ? 8 : 16);
  const cuff = b.add(cuffGeo, m.glove, 0, 0, 0);
  cuff.position.copy(wrist).addScaledVector(dir, 0.02);
  cuff.quaternion.copy(q);
  const sleeveGeo = new THREE.CylinderGeometry(0.044, 0.036, len - 0.03, lo ? 8 : 18);
  const sl = b.add(sleeveGeo, m.sleeve, 0, 0, 0);
  sl.position.copy(wrist).addScaledVector(dir, 0.03 + (len - 0.03) / 2);
  sl.quaternion.copy(q);
  const roll = b.add(new THREE.TorusGeometry(0.037, 0.008, lo ? 4 : 6, lo ? 10 : 18), m.sleeve, 0, 0, 0);
  roll.position.copy(wrist).addScaledVector(dir, 0.045);
  roll.quaternion.copy(q).multiply(new THREE.Quaternion().setFromAxisAngle(X, Math.PI / 2));
}
