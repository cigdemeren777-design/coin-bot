/**
 * KARAKTER GÖRÜNÜMÜ: forma rengi + ten rengi + silah kaplaması.
 *
 * Sunucu hepsini tek bir sayıda (Player.color, 8 bit) saklar: alt 3 bit forma rengi
 * (0..7), sonraki 2 bit ten rengi (0..2), üst 3 bit silah kaplaması (0..7, 0 = standart).
 * Oyuncu seçmediyse sunucu formayı sırayla verir.
 */
export const SHIRT_COUNT = 8;
export const SKIN_COUNT = 3;
export const CAMO_COUNT = 8;

export interface Look {
  shirt: number;
  skin: number;
  /** Silah kaplaması (eski istemciler göndermez: 0). */
  camo?: number;
}

const inRange = (v: unknown, n: number): v is number => Number.isInteger(v) && (v as number) >= 0 && (v as number) < n;

/** Görünümü tek sayıya çevirir (geçersiz değerler 0'a döner). */
export function packLook(l: Partial<Look>): number {
  const shirt = inRange(l.shirt, SHIRT_COUNT) ? l.shirt : 0;
  const skin = inRange(l.skin, SKIN_COUNT) ? l.skin : 0;
  const camo = inRange(l.camo, CAMO_COUNT) ? l.camo : 0;
  return shirt | (skin << 3) | (camo << 5);
}

export function unpackLook(v: number): Required<Look> {
  return { shirt: v & 7, skin: Math.min(SKIN_COUNT - 1, (v >> 3) & 3), camo: (v >> 5) & 7 };
}

/** Katılırken gönderilen görünüm geçerli mi? (değilse sunucu kendisi seçer) */
export function validLook(v: unknown): v is Look {
  const l = v as Look;
  return !!l && inRange(l.shirt, SHIRT_COUNT) && inRange(l.skin, SKIN_COUNT)
    && (l.camo === undefined || inRange(l.camo, CAMO_COUNT));
}
