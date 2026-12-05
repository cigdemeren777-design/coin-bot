/**
 * KARAKTER GÖRÜNÜMÜ: forma rengi + ten rengi.
 *
 * Sunucu ikisini tek bir sayıda saklar (Player.color): alt 3 bit forma rengi
 * (0..7), sonraki 2 bit ten rengi (0..2). Oyuncu seçmediyse sunucu sırayla verir.
 */
export const SHIRT_COUNT = 8;
export const SKIN_COUNT = 3;

export interface Look {
  shirt: number;
  skin: number;
}

/** Görünümü tek sayıya çevirir (geçersiz değerler 0'a döner). */
export function packLook(l: Partial<Look>): number {
  const shirt = Number.isInteger(l.shirt) && l.shirt! >= 0 && l.shirt! < SHIRT_COUNT ? l.shirt! : 0;
  const skin = Number.isInteger(l.skin) && l.skin! >= 0 && l.skin! < SKIN_COUNT ? l.skin! : 0;
  return shirt | (skin << 3);
}

export function unpackLook(v: number): Look {
  return { shirt: v & 7, skin: Math.min(SKIN_COUNT - 1, (v >> 3) & 3) };
}

/** Katılırken gönderilen görünüm geçerli mi? (değilse sunucu kendisi seçer) */
export function validLook(v: unknown): v is Look {
  const l = v as Look;
  return !!l && Number.isInteger(l.shirt) && l.shirt >= 0 && l.shirt < SHIRT_COUNT
    && Number.isInteger(l.skin) && l.skin >= 0 && l.skin < SKIN_COUNT;
}
