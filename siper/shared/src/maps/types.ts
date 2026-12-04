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

export interface MapDef {
  id: string;
  name: { tr: string; en: string };
  /** Oynanabilir alan sınırları [minX, minZ, maxX, maxZ] (mini harita için). */
  bounds: [number, number, number, number];
  boxes: Box[];
  spawns: SpawnPoint[];
  /** Güneş yönü (ışığın geldiği yöne doğru birim vektör). */
  sunDir: [number, number, number];
}
