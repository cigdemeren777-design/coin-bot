/**
 * DİĞER OYUNCULARIN ELİNDEKİ SİLAHLAR (üçüncü şahıs)
 *
 * Birinci şahıstaki modellerin düşük ayrıntılı hâli: her silah bir kez kurulur, tüm
 * parçaları malzemeye göre bir iki mesh'e birleştirilir (oyuncu başına 1–2 çizim çağrısı)
 * ve geometri tüm oyuncular arasında paylaşılır.
 *
 * Model, karakterin silah tutucusuna `fit` ile yerleştirilir: ölçek + sağ elin kabzaya
 * oturacağı nokta. Sol el modelin el koruyucusuna uzanır.
 */
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { GunMats } from "./kit.ts";
import { buildModel } from "./models.ts";
import { camoMaterial, isPainted } from "./camo.ts";

export interface WorldGun {
  /** Silah tutucuya doğrudan eklenecek birleşik parçalar (klonlanarak kullanılır). */
  meshes: THREE.Mesh[];
  muzzle: THREE.Vector3;
  gripR: THREE.Vector3;
  gripL: THREE.Vector3 | null;
}

/** Tutucuya yerleşim: ölçek ve sağ elin (kabza) tutucudaki yeri. */
const FIT: Record<number, { s: number; grip: [number, number, number] }> = {
  0: { s: 0.8, grip: [0, -0.09, -0.06] },
  1: { s: 0.9, grip: [0, -0.06, -0.05] },
  2: { s: 0.85, grip: [0, -0.1, -0.09] },
  3: { s: 0.8, grip: [0, -0.04, 0.12] },
  4: { s: 0.78, grip: [0, -0.05, 0.06] },
  5: { s: 0.9, grip: [0, 0, -0.02] },
};

let mats: GunMats | null = null;
/** Birinci ve üçüncü şahıs silahlarının ortak malzemeleri (dokular bir kez üretilir). */
export function sharedGunMats(): GunMats {
  return (mats ??= new GunMats());
}

const cache = new Map<number, WorldGun>();

/**
 * Uzaktan malzeme farkı seçilmez: koyu metal/plastik/lastik tek malzemede toplanır,
 * yalnız ahşap, kum rengi ve (bıçakta) parlak ağız ayrı kalır → oyuncu başına 1–2 çizim.
 */
function farMaterial(mat: THREE.Material, id: number, camo: number): THREE.Material {
  const m = sharedGunMats();
  // Kaplamalı silahta boyalı yüzeyler kaplama malzemesinde toplanır
  const cm = camoMaterial(camo);
  if (cm && isPainted(mat, m)) return cm;
  if (mat === m.wood || mat === m.fde) return mat;
  if (mat === m.steel && id === 5) return mat;
  return m.black;
}

/** Silahın üçüncü şahıs modelini verir (ilk istekte kurulur, sonra önbellekten). */
export function worldGun(id: number, camo = 0): WorldGun {
  const key = id * 8 + camo;
  const hit = cache.get(key);
  if (hit) return hit;
  const model = buildModel(id, sharedGunMats(), true);
  const fit = FIT[id] ?? FIT[0];
  // Modelin kabza noktası tutucudaki yerine gelsin
  const xf = new THREE.Matrix4().compose(
    new THREE.Vector3(...fit.grip).sub(model.gripR.clone().multiplyScalar(fit.s)),
    new THREE.Quaternion(),
    new THREE.Vector3(fit.s, fit.s, fit.s),
  );
  model.root.updateMatrixWorld(true);
  const byMat = new Map<THREE.Material, THREE.BufferGeometry[]>();
  model.root.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    const src = m.material as THREE.Material;
    // Saydam cam ve parlayan noktalar uzaktan görünmez: atla
    if ((src as THREE.MeshBasicMaterial).isMeshBasicMaterial) return;
    const mat = farMaterial(src, id, camo);
    const g = m.geometry.clone();
    for (const name of Object.keys(g.attributes)) if (!["position", "normal", "uv"].includes(name)) g.deleteAttribute(name);
    if (!g.attributes.uv) g.setAttribute("uv", new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
    const ng = g.index ? g.toNonIndexed() : g;
    ng.applyMatrix4(new THREE.Matrix4().multiplyMatrices(xf, m.matrixWorld));
    const list = byMat.get(mat) ?? [];
    list.push(ng);
    byMat.set(mat, list);
  });
  const meshes: THREE.Mesh[] = [];
  for (const [mat, geos] of byMat) {
    const merged = mergeGeometries(geos, false);
    for (const g of geos) g.dispose();
    if (!merged) continue;
    const mesh = new THREE.Mesh(merged, mat);
    mesh.castShadow = true;
    meshes.push(mesh);
  }
  const tp = (v: THREE.Vector3) => v.clone().applyMatrix4(xf);
  const out: WorldGun = {
    meshes,
    muzzle: tp(model.muzzle.getWorldPosition(new THREE.Vector3())),
    gripR: tp(model.gripR),
    gripL: model.gripL ? tp(model.gripL) : null,
  };
  cache.set(key, out);
  return out;
}
