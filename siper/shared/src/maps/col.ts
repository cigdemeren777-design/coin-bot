/**
 * Harita: "Çöl Kalesi"
 *
 * 104 x 80 m'lik kayalıklarla çevrili bir çöl vadisi. Ortada yıkık bir kale:
 * kalın surların üstünde yürünür (içeriden merdivenle çıkılır), köşe
 * kulelerine surdan zıplanır. Batıda kerpiç evli küçük köy, doğuda kayalık
 * tepeler ve yıkık tapınak sütunları, kuzey ve güneyde kum tümsekleri ve
 * yıkık duvar parçaları.
 *
 * Koordinatlar: X doğu, Z güney (kuzey = -Z), Y yukarı. Zemin y = 0.
 */
import { MapBuilder, FACE } from "./builder.ts";
import { Mat, type MapDef, type SpawnPoint } from "./types.ts";

const b = new MapBuilder();
const W = 52;
const D = 40;

// ---------------------------------------------------------------------------
// Zemin ve kayalık çevre
// ---------------------------------------------------------------------------
b.ground(-W - 3, -D - 3, W + 3, D + 3, Mat.Sand);
b.perimeter(W, D, 11, Mat.Rock, 3);
// Çevre kayalıklarının girintili çıkıntılı görünmesi için kenar kayaları
for (const [x, z, w, d, h] of [
  [-50.5, -24, 3, 8, 7], [-50.5, 24, 3, 9, 8], [50.5, -22, 3, 7, 9], [50.5, 23, 3, 10, 6],
  [-14, -38.5, 10, 3, 8], [16, -38.5, 8, 3, 7], [-18, 38.5, 9, 3, 9], [12, 38.5, 10, 3, 6],
] as const) b.block(x, z, w, d, h, Mat.Rock);

// ---------------------------------------------------------------------------
// Kale: surlar x -14..14, z -14..14, yükseklik 4.5, kalınlık 1.4
// ---------------------------------------------------------------------------
{
  const s = 14, h = 4.5, t = 1.4;
  b.building(-s, -s, s, s, h, Mat.Sandstone, [
    { side: "n", from: -2, to: 2, y0: 0, y1: 3.3 }, // kuzey kapısı
    { side: "s", from: 3, to: 7, y0: 0, y1: 3.3 }, // güney kapısı
    { side: "w", from: -6, to: -3, y0: 0, y1: 3.0 }, // batı gedik
    { side: "e", from: 4, to: 7, y0: 0, y1: 3.0 }, // doğu gedik
    { side: "e", from: -10, to: -7.5, y0: 1.0, y1: 4.5 }, // yıkık bölüm (üstünden atlanır)
    { side: "n", from: -10, to: -8.5, y0: 1.3, y1: 2.0 }, // mazgallar
    { side: "n", from: 8.5, to: 10, y0: 1.3, y1: 2.0 },
    { side: "s", from: -9, to: -7.5, y0: 1.3, y1: 2.0 },
    { side: "w", from: 7, to: 8.5, y0: 1.3, y1: 2.0 },
  ], { t, roof: false });
  // Sur üstü dış kenarda siper dişleri (yürüme yolu içeride kalır)
  for (let u = -11; u <= 11; u += 3) {
    if (Math.abs(u) > 2.5) b.block(u, -s + 0.2, 1.0, 0.4, 0.7, Mat.Sandstone, h);
    if (u < 2 || u > 8) b.block(u, s - 0.2, 1.0, 0.4, 0.7, Mat.Sandstone, h);
    if (u < -7 || u > -2) b.block(-s + 0.2, u, 0.4, 1.0, 0.7, Mat.Sandstone, h);
    if (u < -11 || (u > -7 && u < 3) || u > 8) b.block(s - 0.2, u, 0.4, 1.0, 0.7, Mat.Sandstone, h);
  }
  // Köşe kuleleri (surdan 1 m yukarıda: zıplanarak çıkılır)
  for (const cx of [-s, s]) for (const cz of [-s, s]) b.block(cx, cz, 4, 4, h + 1.0, Mat.Sandstone);
  // Surlara çıkış merdivenleri (içeride, kuzey ve güney duvar boyunca)
  b.stairs(2.6, -s + t, 8.6, -s + t + 1.5, "+x", h, Mat.Sandstone);
  b.stairs(-8.6, s - t - 1.5, -2.6, s - t, "-x", h, Mat.Sandstone);
  // Kale içi: kuyu, kırık sütunlar, sandıklar, çadır, moloz
  b.block(0, 0, 2.2, 2.2, 0.9, Mat.Sandstone);
  b.block(-6, -6, 0.9, 0.9, 2.8, Mat.Sandstone);
  b.block(6, 5, 0.9, 0.9, 1.6, Mat.Sandstone);
  b.block(-7, 6, 0.9, 0.9, 3.4, Mat.Sandstone);
  b.block(7.5, -4, 3, 1.2, 0.8, Mat.Sandstone);
  b.crate(-3.5, 8, 1.2, 2);
  b.crate(-2.3, 8.4, 1.2, 1);
  b.crate(4, -9, 1.2, 1);
  // Patlayıcı variller (bkz. aşağıdaki eşyalar)
  b.explosiveBarrel(-9.5, -2);
  b.explosiveBarrel(-9.5, -1.2);
  // Çadır (tahta direkler + bez çatı)
  for (const [x, z] of [[-10.5, 8.5], [-6.5, 8.5], [-10.5, 11.5], [-6.5, 11.5]] as const) b.block(x, z, 0.12, 0.12, 2.2, Mat.Wood);
  b.raw(-10.8, 2.2, 8.2, -6.2, 2.28, 11.8, Mat.PlasterTerra, true);
}

// ---------------------------------------------------------------------------
// Batı: kerpiç köy
// ---------------------------------------------------------------------------
b.building(-42, -26, -34, -18, 3.4, Mat.PlasterOchre, [
  { side: "s", from: -39, to: -37.5, y0: 0, y1: 2.2 },
  { side: "e", from: -23, to: -21.5, y0: 1.0, y1: 2.0 },
  { side: "n", from: -40, to: -38.5, y0: 1.0, y1: 2.0 },
], { roofMat: Mat.Wood });
b.building(-44, 3, -36, 11, 3.4, Mat.PlasterTerra, [
  { side: "e", from: 6, to: 7.5, y0: 0, y1: 2.2 },
  { side: "n", from: -41, to: -39.5, y0: 1.0, y1: 2.0 },
  { side: "s", from: -42, to: -40.5, y0: 1.0, y1: 2.0 },
], { roofMat: Mat.Wood });
b.building(-32, 18, -25, 25, 3.4, Mat.PlasterOchre, [
  { side: "n", from: -29.5, to: -28, y0: 0, y1: 2.2 },
  { side: "w", from: 21, to: 22.5, y0: 1.0, y1: 2.0 },
], { roofMat: Mat.Wood });
// Çit, sandık, varil, eski kamyonet
b.raw(-32, 0, -10, -24, 1.1, -9.9, Mat.Wood);
b.raw(-24.1, 0, -10, -24, 1.1, -4, Mat.Wood);
b.crate(-30, 0, 1.2, 1);
b.crate(-29, -1, 1.2, 2);
b.barrel(-34, -14);
b.explosiveBarrel(-33.2, -14.6);
b.car(-24, 12, true, Mat.CarRed);
b.block(-41, -8, 1.4, 1.4, 1.0, Mat.Sandstone); // kuyu bileziği
b.rocks(-20, -28, 4, 2.2, 1);
b.rocks(-19, 30, 3.5, 1.8, 2);

// ---------------------------------------------------------------------------
// Doğu: kayalık tepeler ve yıkık tapınak
// ---------------------------------------------------------------------------
b.rocks(30, -22, 7, 4.5, 3);
b.block(34.5, -17.5, 1.6, 1.6, 1.0, Mat.Rock); // tepeye çıkış basamakları
b.block(35.5, -19, 1.6, 1.6, 2.0, Mat.Rock);
b.rocks(38, 9, 6, 3.5, 4);
b.rocks(28, 25, 4.5, 2.0, 5);
b.rocks(44, -5, 4, 5.5, 6);
// Tapınak: iki sıra sütun ve yıkık arka duvar
for (const x of [24, 28, 32, 36]) {
  b.block(x, -5, 1.0, 1.0, x === 32 ? 2.0 : 4.2, Mat.Sandstone);
  b.block(x, 1, 1.0, 1.0, x === 28 ? 1.4 : 4.2, Mat.Sandstone);
}
b.raw(24, 4.2, -5.5, 30, 4.7, -4.5, Mat.Sandstone); // ayakta kalan kiriş
b.raw(22, 0, -6.5, 22.8, 2.6, 2.5, Mat.Sandstone);
b.block(30, -2, 2.5, 1.5, 0.6, Mat.Sandstone); // devrik sütun parçası

// ---------------------------------------------------------------------------
// Kuzey ve güney: kum tümsekleri ve yıkık duvarlar
// ---------------------------------------------------------------------------
b.block(-4, -26, 8, 5, 0.4, Mat.Sand);
b.block(-4, -26, 4, 2.5, 0.8, Mat.Sand);
b.block(14, 26, 9, 5, 0.4, Mat.Sand);
b.block(14, 26, 4.5, 2.5, 0.8, Mat.Sand);
b.raw(4, 0, -24, 10, 2.2, -23.4, Mat.Sandstone);
b.raw(-12, 0, -22, -11.4, 1.6, -17, Mat.Sandstone);
b.raw(-6, 0, 23, 0, 2.6, 23.6, Mat.Sandstone);
b.raw(18, 0, 18, 18.6, 1.4, 22, Mat.Sandstone);
b.rocks(-2, 32, 3, 1.6, 7);
b.rocks(22, -31, 3.5, 2.4, 8);
b.crate(24, 19, 1.2, 2);
b.barrel(-14, 20, Mat.ContainerBlue);

// ---------------------------------------------------------------------------
// Etkileşimli eşyalar: köy evlerinin kapıları ve camları, variller, el merdivenleri
// ---------------------------------------------------------------------------
b.door("s", -39, -37.5, -18 - 0.175, 2.2, -1);
b.door("e", 6, 7.5, -36 - 0.175, 2.2, -1);
b.door("n", -29.5, -28, 18 + 0.175, 2.2, 1);
b.glass(-34 - 0.205, 1.0, -23, -34 - 0.145, 2.0, -21.5);
b.glass(-40, 1.0, -26 + 0.145, -38.5, 2.0, -26 + 0.205);
b.glass(-41, 1.0, 3 + 0.145, -39.5, 2.0, 3 + 0.205);
b.glass(-42, 1.0, 11 - 0.205, -40.5, 2.0, 11 - 0.145);
b.explosiveBarrel(20, -10);
b.explosiveBarrel(-18, 6);
b.explosiveBarrel(9.5, 10.5);
// El merdivenleri: köy evinin çatısına ve tapınağın ayakta kalan kirişine
b.ladder("e", -23, -22.2, -42, 3.7);
b.ladder("e", -5.4, -4.6, 23.5, 4.7);

// ---------------------------------------------------------------------------
// Doğuş noktaları
// ---------------------------------------------------------------------------
const spawns: SpawnPoint[] = [
  { x: -46, y: 0, z: -34, yaw: FACE.E, team: 1 },
  { x: -46, y: 0, z: -12, yaw: FACE.E, team: 1 },
  { x: -46, y: 0, z: 14, yaw: FACE.E, team: 1 },
  { x: -46, y: 0, z: 34, yaw: FACE.E, team: 1 },
  { x: -30, y: 0, z: -35, yaw: FACE.S, team: 1 },
  { x: -32, y: 0, z: 35, yaw: FACE.N, team: 1 },
  { x: 46, y: 0, z: -34, yaw: FACE.W, team: 2 },
  { x: 46, y: 0, z: -12, yaw: FACE.W, team: 2 },
  { x: 46, y: 0, z: 14, yaw: FACE.W, team: 2 },
  { x: 46, y: 0, z: 34, yaw: FACE.W, team: 2 },
  { x: 32, y: 0, z: -35, yaw: FACE.S, team: 2 },
  { x: 34, y: 0, z: 35, yaw: FACE.N, team: 2 },
];

export const COL: MapDef = {
  id: "col",
  name: { tr: "Çöl Kalesi", en: "Desert Fort" },
  bounds: [-W, -D, W, D],
  boxes: b.boxes,
  props: b.props,
  ladders: b.ladders,
  slopes: b.slopes,
  spawns,
  bombSites: [{ x: -22, y: 0, z: -24, r: 4 }, { x: -22, y: 0, z: 22, r: 4 }],
  pickups: [{ x: -6, y: 0, z: 0 }, { x: -20, y: 0, z: 8 }, { x: 20, y: 0, z: -8 }],
  sunDir: [0.35, 0.85, -0.3],
  theme: {
    zenith: 0x4a86c8, horizon: 0xf0dcc0, ground: 0xc8a878,
    fog: 0xe6d4b6, fogNear: 60, fogFar: 230,
    sun: 0xffe6c0, sunIntensity: 3.0,
    hemiSky: 0xd8e4f0, hemiGround: 0xa08060, hemiIntensity: 0.85,
    env: 0.85,
    backdrop: "mesa", backdropMat: Mat.Rock, backdropColor: [1.25, 1.1, 0.95],
  },
};
