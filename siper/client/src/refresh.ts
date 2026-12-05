/**
 * EKRAN YENİLEME HIZI ÖLÇÜMÜ
 *
 * Tarayıcı oyunu en fazla ekranın yenileme hızında çizebilir (60 Hz ekranda 60 FPS).
 * Birkaç kare boyunca kareler arası süreyi ölçüp ortancasını alır; ayarlar ekranında
 * "bu ekran en fazla ~X FPS" bilgisini göstermek ve FPS sınırını ayarlamak için.
 */
let measured = 0;

/** Ölçülen yenileme hızı (Hz); henüz ölçülmediyse 0. */
export function screenHz(): number {
  return measured;
}

/** ~0.6 sn boyunca ölçer (sekme arka plandaysa sonuç gelmeyebilir). */
export function measureScreenHz(): Promise<number> {
  return new Promise((resolve) => {
    const gaps: number[] = [];
    let last = 0;
    const step = (now: number) => {
      if (last) gaps.push(now - last);
      last = now;
      if (gaps.length < 40) { requestAnimationFrame(step); return; }
      gaps.sort((a, b) => a - b);
      const hz = 1000 / gaps[gaps.length >> 1];
      // Yaygın değerlere yuvarla (59.8 → 60, 119.6 → 120)
      const common = [30, 48, 60, 72, 75, 90, 100, 120, 144, 165];
      measured = common.reduce((b, c) => (Math.abs(c - hz) < Math.abs(b - hz) ? c : b), 60);
      if (Math.abs(measured - hz) > 6) measured = Math.round(hz);
      resolve(measured);
    };
    requestAnimationFrame(step);
  });
}
