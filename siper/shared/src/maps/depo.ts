/**
 * Harita: "İstanbul Depo" (genişletilmiş)
 *
 * 108 x 80 m'lik çevrili bir avlu. Ortada 24 x 16 m'lik, 10,5 m yüksekliğinde
 * kapalı depo binası: raflar, sandıklar, forklift, merdivenle çıkılan asma kat ve
 * asma kattan ikinci merdivenle çıkılan 2. kat (kuzey duvarı boyunca, dışarı bakan
 * pencereli). İç avluda konteynerler, beton bariyerler ve sandık yığınları.
 * Dış kuşakta: kuzeyde yükleme rampası, tırlar ve en kuzeyde yük treni hattı;
 * kuzeybatıda merdivenle çıkılan su kulesi; doğuda konteyner yığınları ve iki
 * katlı ofis binası; batıda bekçi kulübesi, yakıt tankları ve jeneratör binası;
 * güneyde otopark, sundurmalı yükleme alanı ve park etmiş tır.
 *
 * Koordinatlar: X doğu, Z güney (kuzey = -Z), Y yukarı. Zemin y = 0.
 */
import { MapBuilder, FACE } from "./builder.ts";
import { Mat, type MapDef, type SpawnPoint } from "./types.ts";

const b = new MapBuilder();

// ---------------------------------------------------------------------------
// Zemin ve çevre duvarı
// ---------------------------------------------------------------------------
const W = 54; // yarı genişlik (X)
const D = 40; // yarı derinlik (Z)
/** Eski avlunun kuzey kenarı: yükleme rampası buraya yaslanır, kuzeyi tren hattı. */
const DOCK = 32;
b.ground(-12, -8, 12, 8, Mat.ConcreteFloor); // depo içi
// Tren hattı alanı (beton) + avlu asfaltı (üst üste binmesin diye parçalı)
b.ground(-W - 1, -D - 1, W + 1, -DOCK, Mat.ConcreteFloor);
b.ground(-W - 1, -DOCK, W + 1, -8, Mat.Asphalt);
b.ground(-W - 1, 8, W + 1, D + 1, Mat.Asphalt);
b.ground(-W - 1, -8, -12, 8, Mat.Asphalt);
b.ground(12, -8, W + 1, 8, Mat.Asphalt);
b.perimeter(W, D, 6, Mat.ConcreteWall);

// ---------------------------------------------------------------------------
// Depo binası: x -12..12, z -8..8, duvar 0.4 m, yükseklik 10.5 m (iki kat + asma kat)
// ---------------------------------------------------------------------------
const H = 10.5;
const T = 0.4;
/** 2. katın zemini (üst yüzü). Asma kat 2.7'de, ikisi arası merdiven. */
const F2 = 5.6;
/** 2. kat pencereleri: zeminden 1 m yukarıda, 1.2 m yüksekliğinde. */
const win = (side: "n" | "s" | "w" | "e", from: number, to: number) => ({ side, from, to, y0: F2 + 1.0, y1: F2 + 2.2 });
// Kuzey duvarı: ortada 4 m'lik büyük kapı (yükseklik 4.2), üstte 2. kat pencereleri
b.wall("n", -12, 12, -8, -8 + T, 0, H, Mat.Corrugated, [
  { side: "n", from: -2, to: 2, y0: 0, y1: 4.2 },
  win("n", -10.4, -7.6), win("n", -4.6, -2.2), win("n", 2.2, 4.6), win("n", 7.6, 10.4),
]);
// Güney duvarı: doğuya kaymış büyük kapı (x 4..8)
b.wall("s", -12, 12, 8 - T, 8, 0, H, Mat.Corrugated, [{ side: "s", from: 4, to: 8, y0: 0, y1: 4.2 }]);
// Batı duvarı: küçük kapı (üstünde asma kat), 2. katta pencere
b.wall("w", -8 + T, 8 - T, -12, -12 + T, 0, H, Mat.Corrugated, [
  { side: "w", from: -1.4, to: 1.4, y0: 0, y1: 2.4 }, win("w", -7.0, -5.0),
]);
// Doğu duvarı: küçük kapı, 2. katta pencere
b.wall("e", -8 + T, 8 - T, 12 - T, 12, 0, H, Mat.Corrugated, [
  { side: "e", from: 2, to: 4.6, y0: 0, y1: 2.6 }, win("e", -7.0, -5.0),
]);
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
// Forklift: gövde, kabin direkleri, çatal kolonu ve yerdeki çatallar
b.block(-6.6, 1.5, 1.2, 2.0, 1.2, Mat.CarYellow);
b.block(-6.6, 1.9, 1.1, 0.9, 0.9, Mat.Dark, 1.2);
b.raw(-7.15, 1.2, 0.6, -7.05, 2.3, 0.7, Mat.Dark);
b.raw(-6.15, 1.2, 0.6, -6.05, 2.3, 0.7, Mat.Dark);
b.raw(-7.2, 2.3, 0.6, -6.0, 2.36, 2.4, Mat.Dark);
b.raw(-7.1, 0, 0.3, -6.1, 2.6, 0.45, Mat.Dark);
b.raw(-7.0, 0, -0.9, -6.8, 0.08, 0.3, Mat.Metal);
b.raw(-6.4, 0, -0.9, -6.2, 0.08, 0.3, Mat.Metal);
// Paletler ve üzerindeki çuvallar
b.block(2.8, -2.6, 1.2, 1.0, 0.15, Mat.Wood);
b.block(2.8, -2.6, 1.0, 0.8, 0.6, Mat.PlasterWhite, 0.15);
b.block(-2.6, 5.9, 1.2, 1.0, 0.15, Mat.Wood);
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

// --- 2. kat ---
// Asma katın batı kenarında ikinci merdiven: güneyden kuzeye yükselir (2.7 → 5.6)
b.stairs(-11.6, -3.6, -10.2, 0.4, "-z", F2 - 2.7, Mat.Metal, 2.7);
// 2. kat zemini: kuzey duvarı boyunca uzun kat + merdiven başında sahanlık
b.raw(-11.6, F2 - 0.3, -7.6, 11.6, F2, -4.4, Mat.Metal);
b.raw(-11.6, F2 - 0.3, -4.4, -8.6, F2, -3.6, Mat.Metal);
// Taşıyıcı direkler (kat altında, raflara değmeden)
for (const x of [-2.6, 3.4, 9.2]) b.raw(x - 0.15, 0, -4.7, x + 0.15, F2 - 0.3, -4.4, Mat.Dark);
// Korkuluk: üst ve orta boru + dikmeler (mermi aradan geçer, oyuncu düşmez)
const rail = (x0: number, z0: number, x1: number, z1: number) => {
  b.raw(x0, F2 + 0.95, z0, x1, F2 + 1.02, z1, Mat.Dark);
  b.raw(x0, F2 + 0.45, z0, x1, F2 + 0.5, z1, Mat.Dark);
  const len = Math.max(Math.abs(x1 - x0), Math.abs(z1 - z0));
  const n = Math.max(1, Math.round(len / 1.6));
  for (let i = 0; i <= n; i++) {
    const t = i / n, x = x0 + (x1 - x0) * t, z = z0 + (z1 - z0) * t;
    b.raw(x - 0.04, F2, z - 0.04, x + 0.04, F2 + 0.95, z + 0.04, Mat.Dark);
  }
};
rail(-8.6, -4.45, 11.6, -4.35);
rail(-8.65, -4.4, -8.55, -3.6);
rail(-10.2, -3.65, -8.6, -3.55);
// 2. katta siper: sandıklar, palet yığını, eski makine kasası
b.crate(-6.4, -6.6, 1.0, 1, F2);
b.crate(-1.0, -5.3, 1.0, 1, F2);
b.crate(-0.2, -6.7, 1.0, 2, F2);
b.block(5.6, -6.6, 1.6, 1.2, 1.1, Mat.Wood, F2);
b.block(10.4, -5.6, 1.4, 2.0, 1.4, Mat.Metal, F2);
// Tavan lambaları (yalnız görüntü)
for (const x of [-6, 0, 6]) for (const z of [-2, 4]) b.raw(x - 0.6, 9.6, z - 0.15, x + 0.6, 9.75, z + 0.15, Mat.Metal, true);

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
b.raw(-20, 0, -DOCK, 20, 1.2, -28.5, Mat.ConcreteFloor);
b.ramp(-23, -DOCK, -20, -28.5, "+x", 1.2, Mat.ConcreteFloor);
b.ramp(20, -DOCK, 23, -28.5, "-x", 1.2, Mat.ConcreteFloor);
// Tren hattı tarafından rampaya çıkan beton basamaklar
b.stairs(-2, -DOCK - 1.6, 2, -DOCK, "+z", 1.2, Mat.ConcreteFloor);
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
// YENİ — en kuzey: yük treni hattı (vagonların altından ateş edilebilir)
// ---------------------------------------------------------------------------
const RZ = -36.2; // hattın ortası
const RX1 = 45.3; // hattın doğu ucu (tampon)
b.raw(-W, 0, RZ - 1.4, RX1, 0.06, RZ + 1.4, Mat.Rock, true); // balast
b.raw(-W, 0, RZ - 0.78, RX1, 0.14, RZ - 0.7, Mat.Metal, true); // raylar
b.raw(-W, 0, RZ + 0.7, RX1, 0.14, RZ + 0.78, Mat.Metal, true);
b.block(RX1 + 0.3, RZ, 0.6, 2.4, 1.1, Mat.CarRed); // hat sonu tamponu
/** Kapalı yük vagonu: iki uçta tekerlek takımı, gövde 1 m yukarıda. */
function boxcar(x0: number, x1: number, mat: Mat): void {
  b.raw(x0 + 0.8, 0, RZ - 1.1, x0 + 3.0, 1.0, RZ + 1.1, Mat.Dark);
  b.raw(x1 - 3.0, 0, RZ - 1.1, x1 - 0.8, 1.0, RZ + 1.1, Mat.Dark);
  b.raw(x0, 1.0, RZ - 1.45, x1, 4.0, RZ + 1.45, mat);
  b.raw(x0 + 0.2, 4.0, RZ - 1.3, x1 - 0.2, 4.2, RZ + 1.3, Mat.Roof);
}
boxcar(-30, -16, Mat.ContainerRed);
boxcar(-12, 2, Mat.ContainerBlue);
// Düz vagon üstünde iki konteyner
b.raw(6.8, 0, RZ - 1.1, 9.0, 1.0, RZ + 1.1, Mat.Dark);
b.raw(17.0, 0, RZ - 1.1, 19.2, 1.0, RZ + 1.1, Mat.Dark);
b.raw(6, 1.0, RZ - 1.4, 20, 1.3, RZ + 1.4, Mat.Dark);
b.container(9.6, RZ, Mat.ContainerGreen, false, 1.3);
b.container(16.4, RZ, Mat.ContainerRed, false, 1.3);
boxcar(26, 40, Mat.ContainerGreen);
// Hat boyunca sinyal direği ve makas kulübesi
b.raw(45.8, 0, -33.4, 46.1, 4.5, -33.1, Mat.Dark);
b.block(45.95, -33.25, 0.6, 0.3, 0.9, Mat.Dark, 4.5);
b.building(47, -39.6, 52, -34.6, 2.8, Mat.Brick, [
  { side: "w", from: -37.8, to: -36.6, y0: 0, y1: 2.1 },
  { side: "s", from: 48.4, to: 50.6, y0: 1.0, y1: 2.0 },
]);

// ---------------------------------------------------------------------------
// YENİ — kuzeybatı: su kulesi (el merdiveniyle çıkılan keskin nişancı yeri)
// ---------------------------------------------------------------------------
const TX = -48, TZ = -34, TH = 7.3;
for (const [dx, dz] of [[-2.2, -2.2], [2.2, -2.2], [-2.2, 2.2], [2.2, 2.2]]) {
  b.raw(TX + dx - 0.2, 0, TZ + dz - 0.2, TX + dx + 0.2, TH - 0.3, TZ + dz + 0.2, Mat.Dark);
}
b.raw(TX - 2.5, TH - 0.3, TZ - 2.5, TX + 2.5, TH, TZ + 2.5, Mat.Metal); // platform
b.block(TX, TZ - 0.4, 3.0, 3.0, 3.2, Mat.ContainerBlue, TH); // depo (arkada, önü siper)
b.raw(TX - 2.5, TH, TZ - 2.5, TX + 2.5, TH + 0.9, TZ - 2.4, Mat.Dark); // arka korkuluk
// El merdiveninin arkalığı: tırmanırken yaslanılan dikey sac (alttan geçişi o şeritte kapatır)
b.raw(TX - 0.5, 0, TZ + 2.35, TX + 0.5, TH - 0.3, TZ + 2.5, Mat.Metal);

// ---------------------------------------------------------------------------
// YENİ — doğu: iki katlı ofis binası (iç merdivenli, pencereli)
// ---------------------------------------------------------------------------
const OX0 = 45, OX1 = 53, OZ0 = -14, OZ1 = 2, OF = 3.4; // OF: kat yüksekliği
b.building(OX0, OZ0, OX1, OZ1, OF + 0.3, Mat.PlasterWhite, [
  { side: "w", from: -7.0, to: -5.6, y0: 0, y1: 2.2 },   // giriş
  { side: "w", from: -12.2, to: -10.2, y0: 1.0, y1: 2.1 },
  { side: "w", from: -2.8, to: -0.8, y0: 1.0, y1: 2.1 },
  { side: "n", from: 47, to: 49.4, y0: 1.0, y1: 2.1 },
  { side: "s", from: 47.6, to: 49, y0: 0, y1: 2.2 },     // arka kapı
], { roof: false });
// Ara kat döşemesi (merdiven boşluğu açık)
const SX0 = 51.2, SX1 = OX1 - 0.35, SZ0 = -12.5, SZ1 = -4;
b.raw(OX0 + 0.35, OF, OZ0 + 0.35, SX0, OF + 0.3, OZ1 - 0.35, Mat.ConcreteFloor);
b.raw(SX0, OF, OZ0 + 0.35, SX1, OF + 0.3, SZ0, Mat.ConcreteFloor);
b.raw(SX0, OF, SZ1, SX1, OF + 0.3, OZ1 - 0.35, Mat.ConcreteFloor);
// İç merdiven: doğu duvarı boyunca güneyden kuzeye
b.stairs(SX0, SZ0, SX1, SZ1, "-z", OF + 0.3, Mat.Wood);
// Üst kat (pencereli, çatılı) ve merdiven boşluğu korkuluğu
b.building(OX0, OZ0, OX1, OZ1, 3.2, Mat.PlasterWhite, [
  { side: "w", from: -12.2, to: -10.2, y0: 1.0, y1: 2.1 },
  { side: "w", from: -6.8, to: -4.8, y0: 1.0, y1: 2.1 },
  { side: "w", from: -1.6, to: 0.4, y0: 1.0, y1: 2.1 },
  { side: "n", from: 47, to: 49.4, y0: 1.0, y1: 2.1 },
  { side: "s", from: 46.4, to: 48.8, y0: 1.0, y1: 2.1 },
], { y: OF + 0.3 });
b.raw(SX0 - 0.1, OF + 0.3, SZ0, SX0, OF + 1.3, SZ1, Mat.Dark);
b.raw(SX0, OF + 0.3, SZ1, SX1, OF + 1.3, SZ1 + 0.1, Mat.Dark);
// Masalar (alt ve üst kat)
for (const [x, z, y] of [[47.2, -11.5, 0], [47.2, -2.5, 0], [49.6, -8.5, 0], [47.2, -9, OF + 0.3], [48.8, -1.5, OF + 0.3], [47.2, -4.5, OF + 0.3]] as const) {
  b.block(x, z, 1.6, 0.8, 0.75, Mat.Wood, y);
}
b.block(52.2, 0.6, 0.8, 1.4, 1.9, Mat.Metal); // dolap

// ---------------------------------------------------------------------------
// YENİ — batı: büyük yakıt tankları, boru köprüsü, jeneratör binası
// ---------------------------------------------------------------------------
b.block(-49.5, -23, 6, 6, 6, Mat.Metal);
b.block(-49.5, -14, 6, 6, 6, Mat.Metal);
for (const z of [-26, -18.5, -10, -2, 6]) b.raw(-45.9, 0, z - 0.15, -45.6, 3.4, z + 0.15, Mat.Dark);
b.raw(-46.1, 3.4, -26.2, -45.4, 3.8, 6.2, Mat.Metal); // boru hattı
b.building(-53, 9, -46, 17, 3.2, Mat.Brick, [
  { side: "e", from: 11.8, to: 13.4, y0: 0, y1: 2.3 },
  { side: "n", from: -51, to: -49, y0: 1.0, y1: 2.0 },
]);
b.block(-50.5, 14.6, 2.6, 1.4, 1.5, Mat.CarYellow); // jeneratör
b.crate(-51.5, 24, 1.2, 2);
b.crate(-50.2, 24.4, 1.2, 1);
b.barrier(-47, 30, true);

// ---------------------------------------------------------------------------
// YENİ — güney: sundurmalı yükleme alanı, çöp konteynerleri, park etmiş tır
// ---------------------------------------------------------------------------
for (const x of [-20, -12, -4]) for (const z of [34, 39.4]) b.raw(x - 0.15, 0, z - 0.15, x + 0.15, 4, z + 0.15, Mat.Dark);
b.raw(-20.4, 4, 33.6, -3.6, 4.3, 39.8, Mat.Roof);
b.crate(-17, 36.5, 1.2, 2);
b.crate(-15.8, 36.9, 1.2, 1);
b.block(-10, 37.5, 1.2, 1.0, 0.15, Mat.Wood);
b.block(-10, 37.5, 1.0, 0.8, 0.7, Mat.PlasterWhite, 0.15);
b.crate(-7, 35.6, 1.2, 1);
b.block(-14, 34.8, 3.2, 1.2, 1.05, Mat.Barrier);
b.block(10, 38.4, 1.9, 1.2, 1.4, Mat.ContainerGreen);
b.block(12.4, 38.4, 1.9, 1.2, 1.4, Mat.ContainerBlue);
trailer(37, 36.7, Mat.ContainerBlue);
b.block(37, 32.6, 2.4, 2.2, 2.8, Mat.CarWhite); // tır çekicisi
b.block(37, 31.45, 2.0, 0.1, 0.9, Mat.Dark, 1.7); // ön cam
// Aydınlatma direkleri
for (const [x, z] of [[-30, 33.5], [0, 33.5], [24, 33.5], [-30, -30.8], [30, -30.8]] as const) {
  b.raw(x - 0.12, 0, z - 0.12, x + 0.12, 8, z + 0.12, Mat.Dark);
  b.raw(x - 0.6, 8, z - 0.2, x + 0.6, 8.2, z + 0.2, Mat.Metal);
}

// ---------------------------------------------------------------------------
// Etkileşimli eşyalar: kapılar, camlar, patlayıcı variller, el merdivenleri
// ---------------------------------------------------------------------------
// Depo yan kapıları (yaklaşınca açılır) ve bekçi kulübesi kapısı
b.door("w", -1.4, 1.4, -12 + T / 2, 2.4, 1);
b.door("e", 2, 4.6, 12 - T / 2, 2.6, -1);
b.door("e", -3.2, -1.8, -35 - 0.175, 2.2, -1);
b.door("w", -7.0, -5.6, OX0 + 0.175, 2.2, 1);                 // ofis girişi
b.door("e", 11.8, 13.4, -46 - 0.175, 2.3, -1);                // jeneratör binası
b.door("w", -37.8, -36.6, 47 + 0.175, 2.1, 1);                // makas kulübesi
// Ofis camları (alt kat batı yüzü)
b.glass(OX0 + 0.145, 1.0, -12.2, OX0 + 0.205, 2.1, -10.2);
b.glass(OX0 + 0.145, 1.0, -2.8, OX0 + 0.205, 2.1, -0.8);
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
b.explosiveBarrel(-47.5, -19.5);
b.explosiveBarrel(-14, -33.5);
b.explosiveBarrel(43.5, -2);
// El merdivenleri: iki katlı konteyner yığınlarının üstüne
b.ladder("n", -24, -23.2, -18.8 + 1.22, 5.2);
b.ladder("e", -21, -20.2, 38 - 1.22, 5.2);
// Su kulesine: platformun güney kenarından
b.ladder("n", TX - 0.4, TX + 0.4, TZ + 2.5, TH);

// ---------------------------------------------------------------------------
// Doğuş noktaları (y = zemin yüksekliği)
// ---------------------------------------------------------------------------
const spawns: SpawnPoint[] = [
  { x: -40, y: 0, z: -28, yaw: FACE.E, team: 1 },
  { x: -26, y: 0, z: -29, yaw: FACE.S, team: 1 },
  { x: 0, y: 1.2, z: -30.5, yaw: FACE.S, team: 1 },
  { x: 28, y: 0, z: -29, yaw: FACE.S, team: 1 },
  { x: 48, y: 0, z: -24, yaw: FACE.W, team: 1 },
  { x: -36, y: 0, z: -38.5, yaw: FACE.E, team: 1 },
  { x: -40, y: 0, z: 25, yaw: FACE.E, team: 2 },
  { x: -30, y: 0, z: 37, yaw: FACE.N, team: 2 },
  { x: 2, y: 0, z: 23, yaw: FACE.N, team: 2 },
  { x: 20, y: 0, z: 23, yaw: FACE.N, team: 2 },
  { x: 40, y: 0, z: 26, yaw: FACE.W, team: 2 },
  { x: 49, y: 0, z: 31, yaw: FACE.W, team: 2 },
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
  pickups: [{ x: 0, y: 0, z: 6 }, { x: -20, y: 0, z: 8 }, { x: 20, y: 0, z: -8 }, { x: 2.6, y: F2, z: -5.6 }, { x: 49, y: OF + 0.3, z: -7 }],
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
