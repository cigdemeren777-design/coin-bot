/**
 * Harita: "Şehir Meydanı"
 *
 * 96 x 72 m'lik bir şehir kesiti. Doğu-batı yönünde geniş bir cadde, kuzey-güney
 * yönünde ara sokak; kesiştikleri yerde fıskiyeli meydan. Dört köşe bloğunda
 * binalar, ara geçitler ve arka avlular:
 *   - Kuzeybatı: yüksek binalar, ara geçit, kulübeli arka avlu
 *   - Kuzeydoğu: içine girilebilen 2 katlı "Han" (merdivenli, pencereli) + avlu
 *   - Güneybatı: tezgâhlı pazar yeri
 *   - Güneydoğu: girilebilen kafe ve otopark
 * Kaldırımlar 15 cm yüksek (adım atılır). Çevre yüksek tuğla duvarla kapalı.
 *
 * Koordinatlar: X doğu, Z güney (kuzey = -Z), Y yukarı. Zemin y = 0.
 */
import { MapBuilder, FACE } from "./builder.ts";
import { Mat, type MapDef, type SpawnPoint } from "./types.ts";

const b = new MapBuilder();
const W = 48;
const D = 36;
const SW = 0.15; // kaldırım yüksekliği

// ---------------------------------------------------------------------------
// Zemin: asfalt cadde/sokak + dört köşe bloğu kaldırım seviyesinde
// ---------------------------------------------------------------------------
b.ground(-W - 1, -D - 1, W + 1, D + 1, Mat.Asphalt);
b.ground(-W, -D, -7, -7, Mat.ConcreteFloor, SW);
b.ground(7, -D, W, -7, Mat.ConcreteFloor, SW);
b.ground(-W, 7, -7, D, Mat.ConcreteFloor, SW);
b.ground(7, 7, W, D, Mat.ConcreteFloor, SW);
b.perimeter(W, D, 12, Mat.Brick);

// ---------------------------------------------------------------------------
// Meydan: fıskiye (havuz kenarı bel hizası siper) ve heykel kaidesi
// ---------------------------------------------------------------------------
b.raw(-3, 0, -3, 3, 0.7, -2.5, Mat.Barrier);
b.raw(-3, 0, 2.5, 3, 0.7, 3, Mat.Barrier);
b.raw(-3, 0, -2.5, -2.5, 0.7, 2.5, Mat.Barrier);
b.raw(2.5, 0, -2.5, 3, 0.7, 2.5, Mat.Barrier);
b.raw(-2.5, 0, -2.5, 2.5, 0.3, 2.5, Mat.Window); // su
b.block(0, 0, 1.2, 1.2, 3.2, Mat.ConcreteWall);
b.block(0, 0, 0.7, 0.7, 1.4, Mat.Metal, 3.2); // heykel

// ---------------------------------------------------------------------------
// Kuzeybatı bloğu
// ---------------------------------------------------------------------------
b.tower(-46, -20, -30, -9, 9, Mat.Brick, SW);
b.tower(-26, -22, -9, -9, 12, Mat.PlasterOchre, SW);
// Arka avlu: kulübe (girilir), çöp konteynerleri, sandıklar, alçak duvar
b.building(-46, -34, -40, -27, 3.2, Mat.PlasterTerra, [
  { side: "e", from: -31.5, to: -30, y0: 0, y1: 2.2 },
  { side: "s", from: -44.5, to: -42.5, y0: 1.0, y1: 2.0 },
], { y: SW });
b.block(-30, -26, 1.8, 1.2, 1.4, Mat.ContainerGreen, SW);
b.block(-27.6, -26, 1.8, 1.2, 1.4, Mat.ContainerBlue, SW);
b.crate(-22, -31, 1.2, 2, SW);
b.crate(-20.8, -31.4, 1.2, 1, SW);
b.crate(-12, -27, 1.2, 1, SW);
b.raw(-20, SW, -25.5, -12, SW + 1.1, -25, Mat.Brick); // alçak duvar
b.barrier(-36, -24);

// ---------------------------------------------------------------------------
// Kuzeydoğu bloğu: 2 katlı Han (x 10..28, z -24..-9), içine girilir
// ---------------------------------------------------------------------------
{
  const x0 = 10, x1 = 28, z0 = -24, z1 = -9, h = 7, y = SW, fl = 3.5;
  b.building(x0, z0, x1, z1, h, Mat.PlasterWhite, [
    // zemin kat: caddeye bakan iki kapı + vitrin, arkada ve batıda kapı
    { side: "s", from: 13, to: 15.5, y0: 0, y1: 2.6 },
    { side: "s", from: 22, to: 24.5, y0: 0, y1: 2.6 },
    { side: "s", from: 17, to: 20, y0: 1.0, y1: 2.3 },
    { side: "n", from: 13, to: 15.5, y0: 0, y1: 2.6 },
    { side: "w", from: -18, to: -16, y0: 0, y1: 2.6 },
    { side: "e", from: -15, to: -13, y0: 1.0, y1: 2.3 },
    // üst kat pencereleri (nişancı yuvaları)
    { side: "s", from: 12, to: 14, y0: fl + 1.0, y1: fl + 2.3 },
    { side: "s", from: 16.5, to: 19.5, y0: fl + 1.0, y1: fl + 2.3 },
    { side: "s", from: 22, to: 26, y0: fl + 1.0, y1: fl + 2.3 },
    { side: "e", from: -21, to: -18.5, y0: fl + 1.0, y1: fl + 2.3 },
    { side: "e", from: -14, to: -11.5, y0: fl + 1.0, y1: fl + 2.3 },
    { side: "w", from: -22, to: -19.5, y0: fl + 1.0, y1: fl + 2.3 },
    { side: "n", from: 18, to: 21, y0: fl + 1.0, y1: fl + 2.3 },
  ], { y, roofMat: Mat.ConcreteWall });
  const t = 0.35;
  // Ara kat döşemesi (merdiven boşluğu bırakılır: x 20..26, z -23.65..-22)
  b.raw(x0 + t, y + fl, -22, x1 - t, y + fl + 0.3, z1 - t, Mat.ConcreteFloor);
  b.raw(x0 + t, y + fl, z0 + t, 20, y + fl + 0.3, -22, Mat.ConcreteFloor);
  b.raw(26, y + fl, z0 + t, x1 - t, y + fl + 0.3, -22, Mat.ConcreteFloor);
  // Merdiven: kuzey iç duvarı boyunca doğuya doğru yükselir
  b.stairs(20, z0 + t, 26, -22, "+x", fl + 0.3, Mat.Metal, y);
  // Merdiven boşluğu korkuluğu
  b.raw(20, y + fl + 0.3, -22.05, 26, y + fl + 1.3, -21.95, Mat.Metal);
  // Zemin kat: tezgâh ve sandıklar; üst kat: sandık siperleri
  b.block(16, -12, 4, 0.8, 1.1, Mat.Wood, y);
  b.crate(25.5, -11, 1.2, 1, y);
  b.crate(12, -21.5, 1.2, 2, y);
  b.crate(15, -15, 1.0, 1, y + fl + 0.3);
  b.crate(24, -12.5, 1.2, 1, y + fl + 0.3);
  b.block(13, -19, 2.4, 0.6, 1.0, Mat.Wood, y + fl + 0.3);
}
b.tower(32, -22, 46, -9, 8, Mat.Brick, SW);
// Avlu
b.car(14, -30, false, Mat.CarWhite);
b.car(24, -31, false, Mat.CarRed);
b.crate(34, -28, 1.2, 2, SW);
b.crate(35.3, -27.6, 1.2, 1, SW);
b.block(42, -30, 3, 2, 2.4, Mat.PlasterOchre, SW); // trafo kulübesi
b.barrier(30, -32, true);

// ---------------------------------------------------------------------------
// Güneybatı bloğu: pazar yeri
// ---------------------------------------------------------------------------
for (const [x, z, m] of [
  [-40, 12, Mat.CarRed], [-34, 12, Mat.CarYellow], [-28, 12, Mat.CarWhite], [-22, 12, Mat.CarRed], [-16, 12, Mat.CarYellow],
  [-40, 19, Mat.CarYellow], [-34, 19, Mat.CarRed], [-22, 19, Mat.CarYellow], [-16, 19, Mat.CarWhite],
] as const) b.stall(x, z, false, m);
b.crate(-28, 19.5, 1.2, 1, SW);
b.crate(-11, 15.5, 1.2, 2, SW);
b.tower(-46, 24, -30, 34, 10, Mat.PlasterTerra, SW);
b.tower(-26, 26, -9, 34, 9, Mat.Brick, SW);

// ---------------------------------------------------------------------------
// Güneydoğu bloğu: kafe (girilir) ve otopark
// ---------------------------------------------------------------------------
b.building(10, 24, 22, 34, 3.6, Mat.PlasterOchre, [
  { side: "n", from: 14, to: 16, y0: 0, y1: 2.4 },
  { side: "n", from: 11, to: 13.5, y0: 0.9, y1: 2.4 },
  { side: "n", from: 17, to: 21, y0: 0.9, y1: 2.4 },
  { side: "e", from: 27, to: 29, y0: 0, y1: 2.4 },
  { side: "w", from: 29, to: 31.5, y0: 0.9, y1: 2.4 },
], { y: SW, roofMat: Mat.ConcreteWall });
for (const [x, z] of [[13, 28], [18, 28], [13, 31.5], [18.5, 31.5]] as const) b.block(x, z, 0.9, 0.9, 0.75, Mat.Wood, SW);
b.tower(30, 22, 46, 34, 11, Mat.PlasterWhite, SW);
b.car(12, 12, true, Mat.CarRed);
b.car(17, 12, true, Mat.CarWhite);
b.car(27, 12, true, Mat.CarYellow);
b.car(37, 12.5, true, Mat.CarWhite);
b.car(22, 18.5, false, Mat.CarRed);
b.car(41, 18, false, Mat.CarYellow);
b.barrier(32, 17.5);

// ---------------------------------------------------------------------------
// Cadde ve sokak: araçlar, otobüs, bariyerler
// ---------------------------------------------------------------------------
b.bus(-20, -3.3, false, Mat.CarYellow);
b.car(14, 3.5, false, Mat.CarWhite);
b.car(27, -3.5, false, Mat.CarRed);
b.car(-35, 3.5, false, Mat.CarYellow);
b.car(38, 3.6, false, Mat.CarRed);
b.car(3.5, -22, true, Mat.CarWhite);
b.car(-3.5, 17, true, Mat.CarRed);
b.car(3.5, 28, true, Mat.CarYellow);
b.barrier(-11, 0);
b.barrier(-40, 0);
b.barrier(19, 0);
b.barrier(42, -1);
b.barrier(0, -14, true);
b.barrier(0, 22.5, true);
b.barrier(-3.5, -30, true);

// ---------------------------------------------------------------------------
// Etkileşimli eşyalar: kapılar, camlar, patlayıcı variller, el merdivenleri
// ---------------------------------------------------------------------------
// Kapılar: Han'ın arka ve batı kapısı, kulübe, kafenin yan kapısı (ön kapılar hep açık)
b.door("n", 13, 15.5, -24 + 0.175, 2.6, 1, SW);
b.door("w", -18, -16, 10 + 0.175, 2.6, 1, SW);
b.door("e", -31.5, -30, -40 - 0.175, 2.2, -1, SW);
b.door("e", 27, 29, 22 - 0.175, 2.4, -1, SW);
// Camlar: Han vitrini ve doğu penceresi, kafe pencereleri, kulübe penceresi
b.glass(17, SW + 1.0, -9 - 0.205, 20, SW + 2.3, -9 - 0.145);
b.glass(28 - 0.205, SW + 1.0, -15, 28 - 0.145, SW + 2.3, -13);
b.glass(11, SW + 0.9, 24 + 0.145, 13.5, SW + 2.4, 24 + 0.205);
b.glass(17, SW + 0.9, 24 + 0.145, 21, SW + 2.4, 24 + 0.205);
b.glass(10 + 0.145, SW + 0.9, 29, 10 + 0.205, SW + 2.4, 31.5);
b.glass(-44.5, SW + 1.0, -27 - 0.205, -42.5, SW + 2.0, -27 - 0.145);
// Patlayıcı variller (kaldırımdakiler kaldırım yüksekliğinde)
b.explosiveBarrel(-24, -28, SW);
b.explosiveBarrel(31.5, -26, SW);
b.explosiveBarrel(-12, 10, SW);
b.explosiveBarrel(8.5, -12.8, SW);
b.explosiveBarrel(34, 20, SW);
b.explosiveBarrel(-5.5, -10.5);
// El merdivenleri: trafo kulübesinin ve kafenin çatısına
b.ladder("e", -30.4, -29.6, 40.5, SW + 2.4, SW);
b.ladder("w", 31, 31.8, 22, SW + 3.9, SW);

// ---------------------------------------------------------------------------
// Doğuş noktaları
// ---------------------------------------------------------------------------
const spawns: SpawnPoint[] = [
  { x: -34, y: SW, z: -32, yaw: FACE.S, team: 1 },
  { x: -16, y: SW, z: -30, yaw: FACE.S, team: 1 },
  { x: 0, y: 0, z: -33, yaw: FACE.S, team: 1 },
  { x: 18, y: SW, z: -26.5, yaw: FACE.S, team: 1 },
  { x: 40, y: SW, z: -26, yaw: FACE.S, team: 1 },
  { x: 45, y: 0, z: 0, yaw: FACE.W, team: 1 },
  { x: -45, y: 0, z: 0, yaw: FACE.E, team: 2 },
  { x: -28, y: SW, z: 31, yaw: FACE.N, team: 2 },
  { x: -13, y: SW, z: 22.5, yaw: FACE.N, team: 2 },
  { x: 0, y: 0, z: 33, yaw: FACE.N, team: 2 },
  { x: 26, y: SW, z: 30, yaw: FACE.N, team: 2 },
  { x: 44, y: SW, z: 9, yaw: FACE.W, team: 2 },
];

export const SEHIR: MapDef = {
  id: "sehir",
  name: { tr: "Şehir Meydanı", en: "City Square" },
  bounds: [-W, -D, W, D],
  boxes: b.boxes,
  props: b.props,
  ladders: b.ladders,
  slopes: b.slopes,
  spawns,
  bombSites: [{ x: -20, y: 0, z: -6, r: 4 }, { x: 20, y: 0, z: -5, r: 4 }],
  pickups: [{ x: 0, y: 0, z: 6 }, { x: -28, y: 0, z: 0 }, { x: 28, y: 0, z: 0 }],
  sunDir: [-0.4, 0.78, 0.48],
  theme: {
    zenith: 0x5a86b8, horizon: 0xd8dee2, ground: 0x8a8a86,
    fog: 0xc8d0d6, fogNear: 55, fogFar: 210,
    sun: 0xfff4e0, sunIntensity: 2.5,
    hemiSky: 0xd0dcf0, hemiGround: 0x5e5850, hemiIntensity: 0.85,
    env: 0.95,
    backdrop: "city", backdropMat: Mat.PlasterWhite, backdropColor: [1.1, 1.1, 1.12],
  },
};
