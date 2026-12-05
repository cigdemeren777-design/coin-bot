/**
 * Harita veri tipleri.
 *
 * Haritalar eksene hizalı kutulardan (AABB) oluşur. Aynı kutular hem
 * çizim (istemci) hem çarpışma/ışın testi (istemci + sunucu) için kullanılır;
 * böylece görünen duvar ile çarpılan duvar her zaman aynıdır.
 */

/** Görsel malzeme kimlikleri (doku seçimi istemcide yapılır). */
export const Mat = {
  Asphalt: 0,
  ConcreteFloor: 1,
  Corrugated: 2,
  ConcreteWall: 3,
  Wood: 4,
  ContainerRed: 5,
  ContainerBlue: 6,
  ContainerGreen: 7,
  Barrier: 8,
  Metal: 9,
  Roof: 10,
  // --- Şehir / Çöl (4. sürüm) ---
  Brick: 11,
  PlasterWhite: 12,
  PlasterOchre: 13,
  PlasterTerra: 14,
  Sand: 15,
  Sandstone: 16,
  Rock: 17,
  CarWhite: 18,
  CarYellow: 19,
  CarRed: 20,
  Dark: 21,
  Window: 22,
} as const;
export type Mat = (typeof Mat)[keyof typeof Mat];

/** Malzemenin fiziksel yüzey türü: isabet efekti ve sesi buna göre seçilir. */
export const Surface = {
  Concrete: 0,
  Metal: 1,
  Wood: 2,
  Flesh: 3,
} as const;
export type Surface = (typeof Surface)[keyof typeof Surface];

export function surfaceOf(mat: Mat): Surface {
  switch (mat) {
    case Mat.Corrugated:
    case Mat.ContainerRed:
    case Mat.ContainerBlue:
    case Mat.ContainerGreen:
    case Mat.Metal:
    case Mat.Roof:
    case Mat.CarWhite:
    case Mat.CarYellow:
    case Mat.CarRed:
    case Mat.Dark:
    case Mat.Window:
      return Surface.Metal;
    case Mat.Wood:
      return Surface.Wood;
    default:
      return Surface.Concrete;
  }
}

export interface Box {
  /** Alt köşe [x, y, z]. */
  min: [number, number, number];
  /** Üst köşe [x, y, z]. */
  max: [number, number, number];
  mat: Mat;
  /** true ise sadece görsel (çarpışma yok), ör. çatı kirişleri. */
  noCollide?: boolean;
  /** true ise çizilmez (yalnız çarpışma), ör. rampanın altındaki basamaklar. */
  hidden?: boolean;
}

/** Etkileşimli eşya türleri. */
export const PropKind = {
  /** Cam: vurulunca kırılır (kurşunu da o an durdurur). */
  Glass: 1,
  /** Patlayıcı varil: hasar alınca patlar, etrafa el bombası gibi zarar verir. */
  Barrel: 2,
  /** Kapı: yaklaşınca kendiliğinden açılır, kimse yokken kapanır. */
  Door: 3,
} as const;
export type PropKind = (typeof PropKind)[keyof typeof PropKind];

/**
 * Etkileşimli eşya. Durumu sunucudan gelir (MatchState.props):
 * cam/varil için 0 = sağlam, 1 = kırık/patlamış; kapı için 0 = kapalı, 1 = açık.
 */
export interface PropDef {
  kind: PropKind;
  /** Kapalı/sağlam haldeki çarpışma kutusu. */
  box: Box;
  /** Kapı: açık haldeki kutu (menteşe etrafında 90° dönmüş). */
  open?: Box;
  /** Kapı: menteşe noktası [x, z] ve açılma açısı (radyan, görüntü için). */
  hinge?: [number, number];
  openAngle?: number;
}

/**
 * Tırmanılabilen merdiven (el merdiveni): bu hacmin içindeyken ileri basan
 * oyuncu tırmanır, geri basan iner. Hacim duvarın önünde, tepesi çıkılacak
 * yüzeyin biraz üstündedir.
 */
export interface Ladder {
  min: [number, number, number];
  max: [number, number, number];
  /** Merdivenin yaslandığı duvar yönü (görüntü için). */
  side: "n" | "s" | "w" | "e";
}

/** Rampa yüzeyi (yalnız görüntü; çarpışma altındaki görünmez basamaklardır). */
export interface Slope {
  /** Rampanın alt kenar ortası ve üst kenar ortası [x, y, z]. */
  from: [number, number, number];
  to: [number, number, number];
  /** Genişlik (m). */
  width: number;
  mat: Mat;
}

export interface SpawnPoint {
  x: number;
  y: number;
  z: number;
  /** Bakış yönü (radyan). 0 = kuzey (-Z). */
  yaw: number;
  /** Takım maçında hangi takımın doğuşu (0 = herkes). */
  team: 0 | 1 | 2;
}

/**
 * Haritanın havası: gökyüzü, sis, güneş ve uzak arka plan.
 * Renkler 0xRRGGBB. (Gece/gündüz gibi varyasyonlar bunun üzerinden yapılır.)
 */
export interface MapTheme {
  zenith: number;
  horizon: number;
  ground: number;
  fog: number;
  fogNear: number;
  fogFar: number;
  sun: number;
  sunIntensity: number;
  hemiSky: number;
  hemiGround: number;
  hemiIntensity: number;
  /** Gökyüzünden gelen ortam ışığının şiddeti. */
  env: number;
  /** Uzak arka plan: "city" (binalar) veya "mesa" (kayalık tepeler). */
  backdrop: "city" | "mesa";
  backdropMat: Mat;
  backdropColor: [number, number, number];
}

export interface MapDef {
  id: string;
  name: { tr: string; en: string };
  /** Oynanabilir alan sınırları [minX, minZ, maxX, maxZ] (mini harita için). */
  bounds: [number, number, number, number];
  boxes: Box[];
  spawns: SpawnPoint[];
  /** Zırh yeleği noktaları (ayak tabanı konumu). */
  pickups: Array<{ x: number; y: number; z: number }>;
  /** Güneş yönü (ışığın geldiği yöne doğru birim vektör). */
  sunDir: [number, number, number];
  theme: MapTheme;
  /** Etkileşimli eşyalar (cam, varil, kapı). */
  props: PropDef[];
  /** El merdivenleri. */
  ladders: Ladder[];
  /** Rampa yüzeyleri (görüntü). */
  slopes: Slope[];
  /** Bomba modu noktaları (0 = A, 1 = B): merkez (ayak hizası) ve yarıçap (m). "1" doğuşlarına yakındır. */
  bombSites?: Array<{ x: number; y: number; z: number; r: number }>;
}
