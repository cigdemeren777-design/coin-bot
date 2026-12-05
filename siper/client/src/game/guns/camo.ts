/**
 * SİLAH KAPLAMALARI (ilerleme ödülü)
 *
 * Desenler tuvalde kodla üretilir (dışarıdan resim yok). Kaplama silahın gövde,
 * dipçik ve şarjör gibi boyalı yüzeylerine uygulanır; namlu, ahşap, lastik ve
 * nişangâh camı olduğu gibi kalır. Numara sırası `CAMOS` (shared/progress) ile aynıdır.
 */
import * as THREE from "three";
import { finishTex, GunMats, heightField, rep } from "./kit.ts";

type RGB = [number, number, number];
const hex = (c: number): RGB => [(c >> 16) & 255, (c >> 8) & 255, c & 255];

/** Gürültü alanını eşiklere göre renk lekelerine böler (orman/çöl/kent deseni). */
function blobTex(n: number, seed: number, cell: number, cols: number[], cuts: number[], pixel = 1): THREE.Texture {
  const a = heightField(n, [[cell, 1], [cell / 3, 0.35]], seed);
  const b = heightField(n, [[cell * 0.8, 1], [cell / 4, 0.3]], seed + 17);
  const norm = (h: Float32Array) => {
    let mn = Infinity, mx = -Infinity;
    for (const v of h) { mn = Math.min(mn, v); mx = Math.max(mx, v); }
    return (v: number) => (v - mn) / (mx - mn || 1);
  };
  const na = norm(a), nb = norm(b);
  const c = document.createElement("canvas");
  c.width = c.height = n;
  const g = c.getContext("2d")!;
  const img = g.createImageData(n, n);
  const pal = cols.map(hex);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    // Dijital desen: hücrenin sol üst noktasının değeri (kare pikseller)
    const sx = x - (x % pixel), sy = y - (y % pixel);
    const k = sy * n + sx;
    // İki alan karışık: üst üste binen, düzensiz kenarlı lekeler
    const v = na(a[k]) * 0.6 + nb(b[k]) * 0.4;
    let ci = 0;
    while (ci < cuts.length && v > cuts[ci]) ci++;
    const col = pal[Math.min(ci, pal.length - 1)];
    const i = (y * n + x) * 4;
    img.data[i] = col[0]; img.data[i + 1] = col[1]; img.data[i + 2] = col[2]; img.data[i + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  return finishTex(c, true);
}

/** Kaplan deseni: zemin üstünde dalgalı, kesik koyu çizgiler. */
function tigerTex(n: number): THREE.Texture {
  const h = heightField(n, [[n / 4, 1], [n / 16, 0.3]], 23);
  const cut = heightField(n, [[n / 6, 1]], 29);
  const c = document.createElement("canvas");
  c.width = c.height = n;
  const g = c.getContext("2d")!;
  const img = g.createImageData(n, n);
  const base = hex(0x6f7448), mid = hex(0x4a4a2c), dark = hex(0x1c1d17);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const k = y * n + x;
    // Çizgiler silahın boyuna dik (Y yönünde) uzanır, gürültüyle bükülür
    const w = Math.sin((x / n) * Math.PI * 2 * 7 + h[k] * 7);
    const col = w > 0.55 && cut[k] > 0.35 ? dark : w > 0.2 ? mid : base;
    const i = k * 4;
    img.data[i] = col[0]; img.data[i + 1] = col[1]; img.data[i + 2] = col[2]; img.data[i + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  return finishTex(c, true);
}

const mats = new Map<number, THREE.MeshStandardMaterial>();

/** Kaplamanın malzemesi (0 = yok → null). İlk istekte üretilir. */
export function camoMaterial(i: number): THREE.MeshStandardMaterial | null {
  if (i <= 0 || i > 7) return null;
  const hit = mats.get(i);
  if (hit) return hit;
  const N = 128;
  const std = (o: THREE.MeshStandardMaterialParameters) => new THREE.MeshStandardMaterial({ roughness: 0.62, metalness: 0.08, ...o });
  // Desen tekrarı metre cinsinden (UV'ler metre)
  const S = 0.28;
  let m: THREE.MeshStandardMaterial;
  switch (i) {
    case 1: m = std({ map: rep(blobTex(N, 3, 40, [0x4d5a32, 0x6b6a3e, 0x3b3122, 0x17181a], [0.38, 0.55, 0.7]), S) }); break;
    case 2: m = std({ map: rep(blobTex(N, 5, 44, [0xb59d74, 0x9c8158, 0xcbb994, 0x6e5a3e], [0.4, 0.58, 0.72]), S) }); break;
    case 3: m = std({ map: rep(blobTex(N, 7, 36, [0x6d7075, 0x4a4d52, 0x93959a, 0x26282c], [0.38, 0.55, 0.72]), S) }); break;
    case 4: m = std({ map: rep(tigerTex(N), S) }); break;
    case 5: m = std({ map: rep(blobTex(N, 11, 32, [0x4a6178, 0x2f3f52, 0x7f93a6, 0x1b2430], [0.38, 0.55, 0.7], 6), S) }); break;
    case 6: m = std({ map: rep(blobTex(N, 13, 40, [0x7a1a17, 0x4c0f0e, 0xa52a22, 0x161112], [0.38, 0.55, 0.72]), S) }); break;
    default: m = std({ color: 0xc9952e, roughness: 0.34, metalness: 1 }); break;
  }
  mats.set(i, m);
  return m;
}

/** Kaplamanın uygulandığı (boyalı) yüzeyler. */
export function isPainted(mat: THREE.Material, m: GunMats): boolean {
  return mat === m.black || mat === m.poly || mat === m.fde || mat === m.blued;
}

/** Modeldeki boyalı parçaların malzemesini kaplamayla değiştirir. */
export function applyCamo(root: THREE.Object3D, m: GunMats, camo: number): void {
  const cm = camoMaterial(camo);
  if (!cm) return;
  root.traverse((o) => {
    const mesh = o as THREE.Mesh;
    if (mesh.isMesh && isPainted(mesh.material as THREE.Material, m)) mesh.material = cm;
  });
}
