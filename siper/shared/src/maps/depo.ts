/**
 * Harita: "İstanbul Depo"
 *
 * 64 x 48 m'lik çevrili bir avlu. Ortada 24 x 16 m'lik kapalı depo binası:
 * raflar, sandıklar ve merdivenle çıkılan asma kat var. Avluda konteynerler,
 * beton bariyerler ve sandık yığınları siper olarak dağıtılmış.
 *
 * Koordinatlar: X doğu, Z güney (kuzey = -Z), Y yukarı. Zemin y = 0.
 */
import { Mat, type Box, type MapDef, type SpawnPoint } from "./types.ts";

const boxes: Box[] = [];

/** Köşe koordinatlarıyla kutu ekler. */
function raw(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, mat: Mat, noCollide = false): void {
  boxes.push({
    min: [Math.min(x0, x1), Math.min(y0, y1), Math.min(z0, z1)],
    max: [Math.max(x0, x1), Math.max(y0, y1), Math.max(z0, z1)],
    mat,
    ...(noCollide ? { noCollide: true } : {}),
  });
}

/** Merkezi (cx, cz), genişliği w (X), derinliği d (Z), yüksekliği h olan kutu. */
function block(cx: number, cz: number, w: number, d: number, h: number, mat: Mat, y = 0): void {
  raw(cx - w / 2, y, cz - d / 2, cx + w / 2, y + h, cz + d / 2, mat);
}

/** Standart 20'lik konteyner (6.06 x 2.6 x 2.44). alongZ: uzun kenarı Z yönünde. */
function container(cx: number, cz: number, mat: Mat, alongZ = false, y = 0): void {
  if (alongZ) block(cx, cz, 2.44, 6.06, 2.6, mat, y);
  else block(cx, cz, 6.06, 2.44, 2.6, mat, y);
}

/** Beton bariyer (bel hizası siper). */
function barrier(cx: number, cz: number, alongZ = false): void {
  if (alongZ) block(cx, cz, 0.6, 3, 1.05, Mat.Barrier);
  else block(cx, cz, 3, 0.6, 1.05, Mat.Barrier);
}

/** Tahta sandık (kenar uzunluğu s, yığın sayısı n). */
function crate(cx: number, cz: number, s = 1.2, n = 1): void {
  block(cx, cz, s, s, s * n, Mat.Wood);
}

// ---------------------------------------------------------------------------
// Zemin
// ---------------------------------------------------------------------------
const W = 32; // yarı genişlik (X)
const D = 24; // yarı derinlik (Z)
// Depo içi beton zemin
raw(-12, -1, -8, 12, 0, 8, Mat.ConcreteFloor);
// Avlu asfaltı (depo zeminiyle üst üste binmesin diye 4 parça)
raw(-W - 1, -1, -D - 1, W + 1, 0, -8, Mat.Asphalt);
raw(-W - 1, -1, 8, W + 1, 0, D + 1, Mat.Asphalt);
raw(-W - 1, -1, -8, -12, 0, 8, Mat.Asphalt);
raw(12, -1, -8, W + 1, 0, 8, Mat.Asphalt);

// ---------------------------------------------------------------------------
// Çevre duvarları (6 m)
// ---------------------------------------------------------------------------
raw(-W - 1, 0, -D - 1, W + 1, 6, -D, Mat.ConcreteWall); // kuzey
raw(-W - 1, 0, D, W + 1, 6, D + 1, Mat.ConcreteWall); // güney
raw(-W - 1, 0, -D, -W, 6, D, Mat.ConcreteWall); // batı
raw(W, 0, -D, W + 1, 6, D, Mat.ConcreteWall); // doğu

// ---------------------------------------------------------------------------
// Depo binası: x -12..12, z -8..8, duvar 0.4 m, yükseklik 7 m
// ---------------------------------------------------------------------------
const H = 7;
const T = 0.4;
// Kuzey duvarı, ortada 4 m'lik büyük kapı (yükseklik 4.2)
raw(-12, 0, -8, -2, H, -8 + T, Mat.Corrugated);
raw(2, 0, -8, 12, H, -8 + T, Mat.Corrugated);
raw(-2, 4.2, -8, 2, H, -8 + T, Mat.Corrugated);
// Güney duvarı, doğuya kaymış büyük kapı (x 4..8)
raw(-12, 0, 8 - T, 4, H, 8, Mat.Corrugated);
raw(8, 0, 8 - T, 12, H, 8, Mat.Corrugated);
raw(4, 4.2, 8 - T, 8, H, 8, Mat.Corrugated);
// Batı duvarı, küçük kapı (z -1.4..1.4, yükseklik 2.4: üstünde asma kat var)
raw(-12, 0, -8 + T, -12 + T, H, -1.4, Mat.Corrugated);
raw(-12, 0, 1.4, -12 + T, H, 8 - T, Mat.Corrugated);
raw(-12, 2.4, -1.4, -12 + T, H, 1.4, Mat.Corrugated);
// Doğu duvarı, küçük kapı (z 2..4.6, yükseklik 2.6)
raw(12 - T, 0, -8 + T, 12, H, 2, Mat.Corrugated);
raw(12 - T, 0, 4.6, 12, H, 8 - T, Mat.Corrugated);
raw(12 - T, 2.6, 2, 12, H, 4.6, Mat.Corrugated);
// Çatı: iki tavan penceresi şeridi bırakılır (güneş içeri girsin)
raw(-12, H, -8, 12, H + 0.3, -3.2, Mat.Roof);
raw(-12, H, -1.2, 12, H + 0.3, 1.2, Mat.Roof);
raw(-12, H, 3.2, 12, H + 0.3, 8, Mat.Roof);

// --- Depo içi ---
// Raflar (3.2 m, üstünden geçilemez)
block(-5.25, -4.5, 4.5, 1, 3.2, Mat.Metal);
block(6.5, -4.5, 5, 1, 3.2, Mat.Metal);
block(-5.25, 4.5, 4.5, 1, 3.2, Mat.Metal);
block(6.5, 4.0, 4, 1, 3.2, Mat.Metal);
// Orta sandık kümesi
crate(0, 0, 1.2, 2);
crate(1.5, 0.9, 1.2, 1);
crate(-1.4, -1.0, 1.2, 1);
crate(-0.2, 2.6, 1.0, 1);
// Doğu tarafında makine bloğu
block(9.5, -0.5, 2.2, 2.2, 1.6, Mat.Metal);
crate(9.6, 6.4, 1.2, 1);
crate(10.6, -5.8, 1.2, 2);

// Asma kat (batı iç duvarı boyunca): üstü y = 2.7
raw(-11.6, 2.4, -4, -8.6, 2.7, 4, Mat.Metal);
// Asma kat korkuluğu (1 m, merdiven ağzı açık)
raw(-8.7, 2.7, -2.8, -8.6, 3.7, 4, Mat.Metal);
raw(-11.6, 2.7, 3.9, -8.6, 3.7, 4, Mat.Metal);
// Merdiven: 9 basamak x 0.3 m, doğudan batıya yükselir (z -4..-2.8)
for (let i = 0; i < 9; i++) {
  const x1 = -4.6 - 0.45 * i;
  const x0 = x1 - 0.45;
  raw(x0, 0, -4, x1, 0.3 * (i + 1), -2.8, Mat.Metal);
}

// ---------------------------------------------------------------------------
// Kuzey avlu
// ---------------------------------------------------------------------------
container(-23, -18.8, Mat.ContainerRed);
container(-22.5, -18.8, Mat.ContainerBlue, false, 2.6); // üstte ikinci konteyner
container(0, -15.8, Mat.ContainerGreen);
// Yeşil konteynere çıkış: 1.0 m ve 1.8 m'lik sandıklar
block(3.6, -15.8, 1.2, 1.4, 1.8, Mat.Wood);
block(4.8, -15.8, 1.2, 1.4, 1.0, Mat.Wood);
container(21, -20.3, Mat.ContainerBlue);
container(25.7, -13, Mat.ContainerRed, true);
barrier(-12, -13);
barrier(12, -12.5, true);
barrier(-4.5, -11);
barrier(17, -6, true);
crate(-15, -19, 1.2, 2);
crate(-16.2, -19.4, 1.2, 1);
crate(9, -20.5, 1.2, 1);
crate(14.5, -16, 1.2, 1);

// ---------------------------------------------------------------------------
// Güney avlu
// ---------------------------------------------------------------------------
container(-21, 14.2, Mat.ContainerGreen);
container(-26.5, 9.5, Mat.ContainerBlue, true);
container(-3, 17.2, Mat.ContainerRed);
// Kırmızı konteynere çıkış
block(0.6, 17.2, 1.2, 1.4, 1.8, Mat.Wood);
block(1.8, 17.2, 1.2, 1.4, 1.0, Mat.Wood);
container(19, 18.2, Mat.ContainerBlue);
container(19.5, 18.2, Mat.ContainerGreen, false, 2.6);
barrier(12, 13);
barrier(-12, 12.5, true);
barrier(5.5, 11.5);
barrier(-17, 6, true);
crate(15, 19.5, 1.2, 2);
crate(-9, 20.5, 1.2, 1);
crate(-14.5, 16.5, 1.2, 1);
crate(26, 14, 1.2, 1);

// ---------------------------------------------------------------------------
// Batı ve doğu avlu
// ---------------------------------------------------------------------------
crate(-20, -3, 1.2, 2);
crate(-18.8, -2.6, 1.2, 1);
crate(-19, 2.5, 1.2, 1);
barrier(-25, 3.5, true);
barrier(-24.5, -4.5);
container(25, -0.6, Mat.ContainerRed, true);
crate(21, 2.8, 1.2, 1);
crate(20.6, -4, 1.2, 2);
barrier(16.5, 4.5);

// ---------------------------------------------------------------------------
// Doğuş noktaları (y = 0 zemin). Yaw: 0 kuzey, π güney, -π/2 doğu, π/2 batı.
// ---------------------------------------------------------------------------
const N = Math.PI; // güneye bak
const S = 0; // kuzeye bak
const E = -Math.PI / 2; // doğuya bak
const Wd = Math.PI / 2; // batıya bak
const spawns: SpawnPoint[] = [
  { x: -28, y: 0, z: -21, yaw: N, team: 1 },
  { x: -9, y: 0, z: -21.5, yaw: N, team: 1 },
  { x: 11, y: 0, z: -21.5, yaw: N, team: 1 },
  { x: 29, y: 0, z: -21, yaw: N, team: 1 },
  { x: -28, y: 0, z: 0, yaw: E, team: 1 },
  { x: -10.5, y: 0, z: -6.5, yaw: E, team: 1 },
  { x: -28, y: 0, z: 21, yaw: S, team: 2 },
  { x: -9, y: 0, z: 21.5, yaw: S, team: 2 },
  { x: 11, y: 0, z: 21.5, yaw: S, team: 2 },
  { x: 29, y: 0, z: 21, yaw: S, team: 2 },
  { x: 29, y: 0, z: 7, yaw: Wd, team: 2 },
  { x: 10.9, y: 0, z: 5.2, yaw: Wd, team: 2 },
];

export const DEPO: MapDef = {
  id: "depo",
  name: { tr: "İstanbul Depo", en: "Istanbul Warehouse" },
  bounds: [-W, -D, W, D],
  boxes,
  spawns,
  sunDir: [0.45, 0.8, 0.35],
};
