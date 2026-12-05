/**
 * Harita: "İstanbul Depo" (büyütülmüş)
 *
 * 88 x 64 m'lik çevrili bir avlu. Ortada 24 x 16 m'lik kapalı depo binası:
 * raflar, sandıklar ve merdivenle çıkılan asma kat. İç avluda konteynerler,
 * beton bariyerler ve sandık yığınları. Dış kuşakta: kuzeyde yükleme rampası
 * ve tırlar, doğuda konteyner yığınları, batıda bekçi kulübesi ve yakıt
 * tankları, güneyde otopark.
 *
 * Koordinatlar: X doğu, Z güney (kuzey = -Z), Y yukarı. Zemin y = 0.
 */
import { MapBuilder, FACE } from "./builder.ts";
import { Mat, type MapDef, type SpawnPoint } from "./types.ts";

const b = new MapBuilder();

// ---------------------------------------------------------------------------
// Zemin ve çevre duvarı
// ---------------------------------------------------------------------------
const W = 44; // yarı genişlik (X)
const D = 32; // yarı derinlik (Z)
b.ground(-12, -8, 12, 8, Mat.ConcreteFloor); // depo içi
// Avlu asfaltı (depo zeminiyle üst üste binmesin diye 4 parça)
b.ground(-W - 1, -D - 1, W + 1, -8, Mat.Asphalt);
b.ground(-W - 1, 8, W + 1, D + 1, Mat.Asphalt);
b.ground(-W - 1, -8, -12, 8, Mat.Asphalt);
b.ground(12, -8, W + 1, 8, Mat.Asphalt);
b.perimeter(W, D, 6, Mat.ConcreteWall);

// ---------------------------------------------------------------------------
// Depo binası: x -12..12, z -8..8, duvar 0.4 m, yükseklik 7 m
// ---------------------------------------------------------------------------
const H = 7;
const T = 0.4;
// Kuzey duvarı, ortada 4 m'lik büyük kapı (yükseklik 4.2)
b.raw(-12, 0, -8, -2, H, -8 + T, Mat.Corrugated);
b.raw(2, 0, -8, 12, H, -8 + T, Mat.Corrugated);
b.raw(-2, 4.2, -8, 2, H, -8 + T, Mat.Corrugated);
// Güney duvarı, doğuya kaymış büyük kapı (x 4..8)
b.raw(-12, 0, 8 - T, 4, H, 8, Mat.Corrugated);
b.raw(8, 0, 8 - T, 12, H, 8, Mat.Corrugated);
b.raw(4, 4.2, 8 - T, 8, H, 8, Mat.Corrugated);
// Batı duvarı, küçük kapı (z -1.4..1.4, yükseklik 2.4: üstünde asma kat var)
b.raw(-12, 0, -8 + T, -12 + T, H, -1.4, Mat.Corrugated);
b.raw(-12, 0, 1.4, -12 + T, H, 8 - T, Mat.Corrugated);
b.raw(-12, 2.4, -1.4, -12 + T, H, 1.4, Mat.Corrugated);
// Doğu duvarı, küçük kapı (z 2..4.6, yükseklik 2.6)
b.raw(12 - T, 0, -8 + T, 12, H, 2, Mat.Corrugated);
b.raw(12 - T, 0, 4.6, 12, H, 8 - T, Mat.Corrugated);
b.raw(12 - T, 2.6, 2, 12, H, 4.6, Mat.Corrugated);
// Çatı: iki tavan penceresi şeridi bırakılır (güneş içeri girsin)
b.raw(-12, H, -8, 12, H + 0.3, -3.2, Mat.Roof);
b.raw(-12, H, -1.2, 12, H + 0.3, 1.2, Mat.Roof);
b.raw(-12, H, 3.2, 12, H + 0.3, 8, Mat.Roof);

// --- Depo içi ---
// Raflar (3.2 m, üstünden geçilemez)
b.block(-5.25, -4.5, 4.5, 1, 3.2, Mat.Metal);
b.block(6.5, -4.5, 5, 1, 3.2, Mat.Metal);
b.block(-5.25, 4.5, 4.5, 1, 3.2, Mat.Metal);
b.block(6.5, 4.0, 4, 1, 3.2, Mat.Metal);
// Orta sandık kümesi
b.crate(0, 0, 1.2, 2);
b.crate(1.5, 0.9, 1.2, 1);
b.crate(-1.4, -1.0, 1.2, 1);
b.crate(-0.2, 2.6, 1.0, 1);
// Doğu tarafında makine bloğu
b.block(9.5, -0.5, 2.2, 2.2, 1.6, Mat.Metal);
b.crate(9.6, 6.4, 1.2, 1);
b.crate(10.6, -5.8, 1.2, 2);
// Asma kat (batı iç duvarı boyunca): üstü y = 2.7
b.raw(-11.6, 2.4, -4, -8.6, 2.7, 4, Mat.Metal);
// Asma kat korkuluğu (1 m, merdiven ağzı açık)
b.raw(-8.7, 2.7, -2.8, -8.6, 3.7, 4, Mat.Metal);
b.raw(-11.6, 2.7, 3.9, -8.6, 3.7, 4, Mat.Metal);
// Merdiven: 9 basamak x 0.3 m, doğudan batıya yükselir (z -4..-2.8)
for (let i = 0; i < 9; i++) {
  const x1 = -4.6 - 0.45 * i;
  b.raw(x1 - 0.45, 0, -4, x1, 0.3 * (i + 1), -2.8, Mat.Metal);
}

// ---------------------------------------------------------------------------
// İç avlu (eski haritanın avlusu): kuzey
// ---------------------------------------------------------------------------
b.container(-23, -18.8, Mat.ContainerRed);
b.container(-22.5, -18.8, Mat.ContainerBlue, false, 2.6); // üstte ikinci konteyner
b.container(0, -15.8, Mat.ContainerGreen);
// Yeşil konteynere çıkış: 1.0 m ve 1.8 m'lik sandıklar
b.block(3.6, -15.8, 1.2, 1.4, 1.8, Mat.Wood);
b.block(4.8, -15.8, 1.2, 1.4, 1.0, Mat.Wood);
b.container(21, -20.3, Mat.ContainerBlue);
b.container(25.7, -13, Mat.ContainerRed, true);
b.barrier(-12, -13);
b.barrier(12, -12.5, true);
b.barrier(-4.5, -11);
b.barrier(17, -6, true);
b.crate(-15, -19, 1.2, 2);
b.crate(-16.2, -19.4, 1.2, 1);
b.crate(9, -20.5, 1.2, 1);
b.crate(14.5, -16, 1.2, 1);

// --- güney ---
b.container(-21, 14.2, Mat.ContainerGreen);
b.container(-26.5, 9.5, Mat.ContainerBlue, true);
b.container(-3, 17.2, Mat.ContainerRed);
b.block(0.6, 17.2, 1.2, 1.4, 1.8, Mat.Wood);
b.block(1.8, 17.2, 1.2, 1.4, 1.0, Mat.Wood);
b.container(19, 18.2, Mat.ContainerBlue);
b.container(19.5, 18.2, Mat.ContainerGreen, false, 2.6);
b.barrier(12, 13);
b.barrier(-12, 12.5, true);
b.barrier(5.5, 11.5);
b.barrier(-17, 6, true);
b.crate(15, 19.5, 1.2, 2);
b.crate(-9, 20.5, 1.2, 1);
b.crate(-14.5, 16.5, 1.2, 1);
b.crate(26, 14, 1.2, 1);

// --- batı ve doğu ---
b.crate(-20, -3, 1.2, 2);
b.crate(-18.8, -2.6, 1.2, 1);
b.crate(-19, 2.5, 1.2, 1);
b.barrier(-25, 3.5, true);
b.barrier(-24.5, -4.5);
b.container(25, -0.6, Mat.ContainerRed, true);
b.crate(21, 2.8, 1.2, 1);
b.crate(20.6, -4, 1.2, 2);
b.barrier(16.5, 4.5);

// ---------------------------------------------------------------------------
// Dış kuşak — kuzey: yükleme rampası (1.2 m) ve rampaya yanaşmış iki tır
// ---------------------------------------------------------------------------
b.raw(-20, 0, -D, 20, 1.2, -28.5, Mat.ConcreteFloor);
b.ramp(-23, -D, -20, -28.5, "+x", 1.2, Mat.ConcreteFloor);
b.ramp(20, -D, 23, -28.5, "-x", 1.2, Mat.ConcreteFloor);
/** Tır dorsesi: altı açık (altından ateş edilebilir), konteyner 1.2 m yüksekte. */
function trailer(cx: number, cz: number, mat: Mat): void {
  b.block(cx - 0.85, cz, 0.3, 6, 1.2, Mat.Dark);
  b.block(cx + 0.85, cz, 0.3, 6, 1.2, Mat.Dark);
  b.container(cx, cz, mat, true, 1.2);
}
trailer(-6, -25.5, Mat.ContainerRed);
trailer(5, -25.5, Mat.ContainerBlue);
b.crate(-30, -29, 1.2, 2);
b.crate(-31.3, -29.4, 1.2, 1);
b.barrier(-34, -24);
b.barrier(30, -25, true);
b.crate(34, -29.5, 1.2, 1);

// ---------------------------------------------------------------------------
// Dış kuşak — doğu: konteyner yığınları
// ---------------------------------------------------------------------------
b.container(38, -20, Mat.ContainerGreen, true);
b.container(38, -20, Mat.ContainerRed, true, 2.6);
b.container(35.5, -8, Mat.ContainerRed, true);
// Kırmızıya çıkış basamakları
b.block(33.7, -9.5, 1.2, 1.4, 1.0, Mat.Wood);
b.block(33.7, -8.1, 1.2, 1.4, 1.8, Mat.Wood);
b.container(41, -6, Mat.ContainerBlue, true);
b.container(41, -6, Mat.ContainerGreen, true, 2.6);
b.container(37, 6, Mat.ContainerBlue, true);
b.container(40.5, 19, Mat.ContainerRed, true);
b.container(34, 22, Mat.ContainerGreen);
b.crate(41.5, 3, 1.2, 1);
b.crate(33.5, 1, 1.2, 2);
b.barrier(36, 13);

// ---------------------------------------------------------------------------
// Dış kuşak — batı: bekçi kulübesi, yakıt tankları, palet yığınları
// ---------------------------------------------------------------------------
b.building(-42, -6, -35, 2, 3, Mat.PlasterWhite, [
  { side: "e", from: -3.2, to: -1.8, y0: 0, y1: 2.2 }, // kapı
  { side: "n", from: -40.5, to: -38, y0: 1.0, y1: 2.0 }, // pencere
  { side: "s", from: -40.5, to: -38, y0: 1.0, y1: 2.0 },
  { side: "e", from: 0, to: 1.2, y0: 1.0, y1: 2.0 },
]);
b.block(-38, -20, 3, 6, 3, Mat.Metal);
b.block(-38, 14, 3, 6, 3, Mat.Metal);
b.crate(-34, -14, 1.2, 1);
b.crate(-33.8, -12.8, 1.2, 2);
b.crate(-42, 22, 1.2, 2);
b.crate(-40.8, 22.4, 1.2, 1);
b.barrier(-33.5, 6, true);
b.barrier(-41, -26);

// ---------------------------------------------------------------------------
// Dış kuşak — güney: otopark
// ---------------------------------------------------------------------------
b.car(-30, 28.2, true, Mat.CarWhite);
b.car(-24, 28.2, true, Mat.CarRed);
b.car(-13, 28.2, true, Mat.CarYellow);
b.bus(-2, 29, false, Mat.CarYellow);
b.car(7, 28.2, true, Mat.CarWhite);
b.car(14, 28.2, true, Mat.CarRed);
b.car(29, 28.2, true, Mat.CarWhite);
b.barrier(-6, 24.5);
b.barrier(22, 24.5);

// ---------------------------------------------------------------------------
// Etkileşimli eşyalar: kapılar, camlar, patlayıcı variller, el merdivenleri
// ---------------------------------------------------------------------------
// Depo yan kapıları (yaklaşınca açılır) ve bekçi kulübesi kapısı
b.door("w", -1.4, 1.4, -12 + T / 2, 2.4, 1);
b.door("e", 2, 4.6, 12 - T / 2, 2.6, -1);
b.door("e", -3.2, -1.8, -35 - 0.175, 2.2, -1);
// Bekçi kulübesi pencere camları
b.glass(-40.5, 1.0, -6 + 0.145, -38, 2.0, -6 + 0.205);
b.glass(-40.5, 1.0, 2 - 0.205, -38, 2.0, 2 - 0.145);
b.glass(-35.205, 1.0, 0, -35.145, 2.0, 1.2);
// Patlayıcı variller
b.explosiveBarrel(-15.5, -17.5);
b.explosiveBarrel(13.5, -15);
b.explosiveBarrel(-12.8, 15.5);
b.explosiveBarrel(22, 3.6);
b.explosiveBarrel(4, 5.8);
b.explosiveBarrel(-33, 9);
// El merdivenleri: iki katlı konteyner yığınlarının üstüne
b.ladder("n", -24, -23.2, -18.8 + 1.22, 5.2);
b.ladder("e", -21, -20.2, 38 - 1.22, 5.2);

// ---------------------------------------------------------------------------
// Doğuş noktaları (y = zemin yüksekliği)
// ---------------------------------------------------------------------------
const spawns: SpawnPoint[] = [
  { x: -40, y: 0, z: -28, yaw: FACE.E, team: 1 },
  { x: -26, y: 0, z: -29, yaw: FACE.S, team: 1 },
  { x: 0, y: 1.2, z: -30.5, yaw: FACE.S, team: 1 },
  { x: 28, y: 0, z: -29, yaw: FACE.S, team: 1 },
  { x: 42, y: 0, z: -14, yaw: FACE.W, team: 1 },
  { x: -41, y: 0, z: -12, yaw: FACE.E, team: 1 },
  { x: -40, y: 0, z: 25, yaw: FACE.E, team: 2 },
  { x: -20, y: 0, z: 23, yaw: FACE.N, team: 2 },
  { x: 2, y: 0, z: 23, yaw: FACE.N, team: 2 },
  { x: 20, y: 0, z: 23, yaw: FACE.N, team: 2 },
  { x: 40, y: 0, z: 26, yaw: FACE.W, team: 2 },
  { x: -41, y: 0, z: 9, yaw: FACE.E, team: 2 },
];

export const DEPO: MapDef = {
  id: "depo",
  name: { tr: "İstanbul Depo", en: "Istanbul Warehouse" },
  bounds: [-W, -D, W, D],
  boxes: b.boxes,
  props: b.props,
  ladders: b.ladders,
  slopes: b.slopes,
  spawns,
  bombSites: [{ x: -32, y: 0, z: -18, r: 4 }, { x: 30, y: 0, z: -18, r: 4 }],
  pickups: [{ x: 0, y: 0, z: 6 }, { x: -20, y: 0, z: 8 }, { x: 20, y: 0, z: -8 }],
  sunDir: [0.45, 0.8, 0.35],
  theme: {
    zenith: 0x3f78c4, horizon: 0xdbe5ea, ground: 0x9a9a92,
    fog: 0xcfd9df, fogNear: 60, fogFar: 230,
    sun: 0xfff0d8, sunIntensity: 2.7,
    hemiSky: 0xcfe0ff, hemiGround: 0x6b6152, hemiIntensity: 0.8,
    env: 0.9,
    backdrop: "city", backdropMat: Mat.ConcreteWall, backdropColor: [1.5, 1.47, 1.42],
  },
};
