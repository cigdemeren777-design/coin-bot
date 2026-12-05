/**
 * HARİTA YAPI KİTİ
 *
 * Haritalar eksene hizalı kutulardan oluşur. Bu sınıf sık kullanılan
 * parçaları (duvar, kapılı/pencereli bina, merdiven, konteyner, araba...)
 * tek satırla eklemeyi sağlar. Tüm haritalar aynı kiti kullanır.
 *
 * Koordinatlar: X doğu, Z güney (kuzey = -Z), Y yukarı. Zemin y = 0.
 */
import { Mat, PropKind, type Box, type Ladder, type PropDef, type Slope } from "./types.ts";

/** Bina duvarındaki açıklık (kapı/pencere): duvar boyunca [from, to], yükseklikte [y0, y1]. */
export interface Opening {
  /** Duvar: n = kuzey (-Z), s = güney (+Z), w = batı (-X), e = doğu (+X). */
  side: "n" | "s" | "w" | "e";
  /** Duvar boyunca dünya koordinatı (n/s için X, w/e için Z). */
  from: number;
  to: number;
  /** Alt ve üst yükseklik (bina tabanına göre). Kapı: y0 = 0. */
  y0: number;
  y1: number;
}

export class MapBuilder {
  readonly boxes: Box[] = [];
  readonly props: PropDef[] = [];
  readonly ladders: Ladder[] = [];
  readonly slopes: Slope[] = [];

  // -------------------------------------------------------------------------
  // Etkileşimli eşyalar, merdiven, rampa
  // -------------------------------------------------------------------------

  /** Kırılabilir cam (köşe koordinatları; ince kutu). */
  glass(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number): void {
    this.props.push({ kind: PropKind.Glass, box: box(x0, y0, z0, x1, y1, z1, Mat.Window) });
  }

  /** Patlayıcı kırmızı varil (zeminde, y tabanı). */
  explosiveBarrel(cx: number, cz: number, y = 0): void {
    this.props.push({ kind: PropKind.Barrel, box: box(cx - 0.31, y, cz - 0.31, cx + 0.31, y + 0.92, cz + 0.31, Mat.CarRed) });
  }

  /**
   * Kapı: duvardaki açıklığa (bkz. Opening) oturur.
   * side: duvar yönü; [from, to]: duvar boyunca açıklık; c: duvarın orta çizgisi
   * (n/s için z, w/e için x); h: kapı yüksekliği; inward: açılınca hangi yöne
   * (+1 = koordinatın arttığı yöne). Menteşe `from` kenarındadır.
   */
  door(side: "n" | "s" | "w" | "e", from: number, to: number, c: number, h: number, inward: 1 | -1, y = 0): void {
    const t = 0.07, w = Math.abs(to - from);
    const s = Math.sign(to - from);
    // Menteşe açıklığın içinde (duvar parçasına girmesin diye kapı kalınlığı kadar içeride)
    const hingeU = from + s * t;
    // Açık kapı: açıklığın kenarında, duvar kalınlığının ötesinde (WALL_CLEAR) içeriye doğru uzanır
    const WALL_CLEAR = 0.22;
    const u0 = Math.min(from, from + s * 2 * t), u1 = Math.max(from, from + s * 2 * t);
    const n0 = Math.min(c + inward * WALL_CLEAR, c + inward * w), n1 = Math.max(c + inward * WALL_CLEAR, c + inward * w);
    const dir = s * inward;
    if (side === "n" || side === "s") {
      const closed = box(Math.min(from, to), y, c - t, Math.max(from, to), y + h, c + t, Mat.Wood);
      const open = box(u0, y, n0, u1, y + h, n1, Mat.Wood);
      // Kapı +X yönünde uzanıyorsa (from < to): +Z'ye açılmak için saat yönünde (-) döner
      this.props.push({ kind: PropKind.Door, box: closed, open, hinge: [hingeU, c], openAngle: -dir * Math.PI / 2 });
    } else {
      const closed = box(c - t, y, Math.min(from, to), c + t, y + h, Math.max(from, to), Mat.Wood);
      const open = box(n0, y, u0, n1, y + h, u1, Mat.Wood);
      this.props.push({ kind: PropKind.Door, box: closed, open, hinge: [c, hingeU], openAngle: dir * Math.PI / 2 });
    }
  }

  /**
   * El merdiveni: duvarın önünde, (x0..x1 veya z0..z1) genişliğinde, zeminden
   * `top` yüksekliğine. side: merdivenin yaslandığı duvar hangi tarafta.
   * Örn. side "n": duvar kuzeyde, oyuncu güneyden kuzeye bakarak tırmanır;
   * `c` duvar yüzünün koordinatıdır (n için duvarın güney yüzü z'si).
   */
  ladder(side: "n" | "s" | "w" | "e", u0: number, u1: number, c: number, top: number, y = 0): void {
    const d = 0.55; // tırmanma hacminin duvardan derinliği
    const yTop = top + 0.6;
    const a = Math.min(u0, u1), b = Math.max(u0, u1);
    let min: [number, number, number], max: [number, number, number];
    switch (side) {
      case "n": min = [a, y, c]; max = [b, yTop, c + d]; break;
      case "s": min = [a, y, c - d]; max = [b, yTop, c]; break;
      case "w": min = [c, y, a]; max = [c + d, yTop, b]; break;
      case "e": min = [c - d, y, a]; max = [c, yTop, b]; break;
    }
    this.ladders.push({ min, max, side });
  }

  /**
   * Rampa: görünmez basamaklar (çarpışma) + üstünde düz eğik yüzey (görüntü).
   * [x0..x1] x [z0..z1] dikdörtgeninde, `dir` yönünde `rise` kadar yükselir.
   */
  ramp(x0: number, z0: number, x1: number, z1: number, dir: "+x" | "-x" | "+z" | "-z", rise: number, mat: Mat, y = 0): void {
    const first = this.boxes.length;
    this.stairs(x0, z0, x1, z1, dir, rise, mat, y);
    for (let i = first; i < this.boxes.length; i++) this.boxes[i].hidden = true;
    const sx = Math.min(x0, x1), ex = Math.max(x0, x1), sz = Math.min(z0, z1), ez = Math.max(z0, z1);
    const cx = (sx + ex) / 2, cz = (sz + ez) / 2;
    const width = dir[1] === "x" ? ez - sz : ex - sx;
    const ends: Record<string, [[number, number, number], [number, number, number]]> = {
      "+x": [[sx, y, cz], [ex, y + rise, cz]],
      "-x": [[ex, y, cz], [sx, y + rise, cz]],
      "+z": [[cx, y, sz], [cx, y + rise, ez]],
      "-z": [[cx, y, ez], [cx, y + rise, sz]],
    };
    const [from, to] = ends[dir];
    this.slopes.push({ from, to, width, mat });
  }

  /** Köşe koordinatlarıyla kutu. */
  raw(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, mat: Mat, noCollide = false): void {
    if (Math.abs(x1 - x0) < 1e-4 || Math.abs(y1 - y0) < 1e-4 || Math.abs(z1 - z0) < 1e-4) return;
    this.boxes.push({
      min: [Math.min(x0, x1), Math.min(y0, y1), Math.min(z0, z1)],
      max: [Math.max(x0, x1), Math.max(y0, y1), Math.max(z0, z1)],
      mat,
      ...(noCollide ? { noCollide: true } : {}),
    });
  }

  /** Merkezi (cx, cz), genişliği w (X), derinliği d (Z), yüksekliği h, tabanı y olan kutu. */
  block(cx: number, cz: number, w: number, d: number, h: number, mat: Mat, y = 0): void {
    this.raw(cx - w / 2, y, cz - d / 2, cx + w / 2, y + h, cz + d / 2, mat);
  }

  /** Zemin döşemesi (üst yüzü y = top). */
  ground(x0: number, z0: number, x1: number, z1: number, mat: Mat, top = 0): void {
    this.raw(x0, top - 1, z0, x1, top, z1, mat);
  }

  /** Haritayı çevreleyen duvar (iç kenarlar ±W, ±D). */
  perimeter(W: number, D: number, h: number, mat: Mat, t = 1): void {
    this.raw(-W - t, 0, -D - t, W + t, h, -D, mat);
    this.raw(-W - t, 0, D, W + t, h, D + t, mat);
    this.raw(-W - t, 0, -D, -W, h, D, mat);
    this.raw(W, 0, -D, W + t, h, D, mat);
  }

  /** Standart 20'lik konteyner (6.06 x 2.6 x 2.44). alongZ: uzun kenarı Z yönünde. */
  container(cx: number, cz: number, mat: Mat, alongZ = false, y = 0): void {
    if (alongZ) this.block(cx, cz, 2.44, 6.06, 2.6, mat, y);
    else this.block(cx, cz, 6.06, 2.44, 2.6, mat, y);
  }

  /** Beton bariyer (bel hizası siper). */
  barrier(cx: number, cz: number, alongZ = false): void {
    if (alongZ) this.block(cx, cz, 0.6, 3, 1.05, Mat.Barrier);
    else this.block(cx, cz, 3, 0.6, 1.05, Mat.Barrier);
  }

  /** Tahta sandık (kenar s, üst üste n tane). */
  crate(cx: number, cz: number, s = 1.2, n = 1, y = 0): void {
    this.block(cx, cz, s, s, s * n, Mat.Wood, y);
  }

  /** Varil (yaklaşık: 0.6 x 0.6 x 0.9 kutu). */
  barrel(cx: number, cz: number, mat: Mat = Mat.ContainerBlue): void {
    this.block(cx, cz, 0.62, 0.62, 0.92, mat);
  }

  /**
   * Binek araba (4.3 x 1.8 m): gövde + camlı kabin + tekerlekler.
   * Gövde bel hizası siper, kabin baş hizası (eğilince saklanılır).
   */
  car(cx: number, cz: number, alongZ: boolean, paint: Mat): void {
    const L = 4.3, Wd = 1.8;
    const w = alongZ ? Wd : L, d = alongZ ? L : Wd;
    // Tekerlekler (koyu): gövde altında, görsel olarak çıkıntılı
    for (const a of [-1, 1]) for (const b of [-1, 1]) {
      const ox = alongZ ? a * 0.82 : b * 1.35, oz = alongZ ? b * 1.35 : a * 0.82;
      this.block(cx + ox, cz + oz, alongZ ? 0.25 : 0.62, alongZ ? 0.62 : 0.25, 0.62, Mat.Dark);
    }
    this.block(cx, cz, w, d, 0.62, paint, 0.32); // gövde alt (0.32..0.94)
    // Kabin (camlar) ve tavan
    const cw = alongZ ? Wd * 0.86 : L * 0.5, cd = alongZ ? L * 0.5 : Wd * 0.86;
    this.block(cx, cz, cw, cd, 0.5, Mat.Window, 0.94);
    this.block(cx, cz, cw + 0.04, cd + 0.04, 0.08, paint, 1.44);
  }

  /** Otobüs (11 x 2.5 x 3.1 m). */
  bus(cx: number, cz: number, alongZ: boolean, paint: Mat): void {
    const L = 11, Wd = 2.5;
    const w = alongZ ? Wd : L, d = alongZ ? L : Wd;
    this.block(cx, cz, w - 0.3, d - 0.3, 0.5, Mat.Dark, 0);
    this.block(cx, cz, w, d, 1.0, paint, 0.5);
    this.block(cx, cz, w, d, 0.9, Mat.Window, 1.5);
    this.block(cx, cz, w, d, 0.7, paint, 2.4);
  }

  /**
   * Bina cephesine pencere camları (sadece görüntü, çarpışma yok).
   * Kutu [x0..x1] x [z0..z1], yükseklik h; her katta (floorH) aralıklı camlar.
   * sides: hangi cephelere (varsayılan dördü).
   */
  facade(x0: number, z0: number, x1: number, z1: number, h: number, opts: { floorH?: number; spacing?: number; sides?: string; y?: number } = {}): void {
    const fh = opts.floorH ?? 3.2, sp = opts.spacing ?? 3, sides = opts.sides ?? "nswe", y = opts.y ?? 0;
    const ww = 1.3, wh = 1.6, o = 0.05;
    for (let fy = y + 1.0; fy + wh < y + h - 0.4; fy += fh) {
      const row = (len: number, place: (u: number) => void) => {
        const n = Math.floor((len - 1) / sp);
        const start = (len - (n - 1) * sp) / 2;
        for (let i = 0; i < n; i++) place(start + i * sp);
      };
      if (sides.includes("n")) row(x1 - x0, (u) => this.raw(x0 + u - ww / 2, fy, z0 - o, x0 + u + ww / 2, fy + wh, z0, Mat.Window, true));
      if (sides.includes("s")) row(x1 - x0, (u) => this.raw(x0 + u - ww / 2, fy, z1, x0 + u + ww / 2, fy + wh, z1 + o, Mat.Window, true));
      if (sides.includes("w")) row(z1 - z0, (u) => this.raw(x0 - o, fy, z0 + u - ww / 2, x0, fy + wh, z0 + u + ww / 2, Mat.Window, true));
      if (sides.includes("e")) row(z1 - z0, (u) => this.raw(x1, fy, z0 + u - ww / 2, x1 + o, fy + wh, z0 + u + ww / 2, Mat.Window, true));
    }
  }

  /** Dolu (girilemeyen) bina + cephe camları. */
  tower(x0: number, z0: number, x1: number, z1: number, h: number, mat: Mat, y = 0, sides = "nswe"): void {
    this.raw(x0, y, z0, x1, y + h, z1, mat);
    this.raw(x0 - 0.15, y + h, z0 - 0.15, x1 + 0.15, y + h + 0.5, z1 + 0.15, mat); // korniş
    this.facade(x0, z0, x1, z1, h, { y, sides });
  }

  /** Pazar tezgâhı: tahta tezgâh + 4 direk + tente. alongZ: tezgâh Z yönünde. */
  stall(cx: number, cz: number, alongZ = false, awning: Mat = Mat.CarRed): void {
    const w = alongZ ? 1.0 : 2.4, d = alongZ ? 2.4 : 1.0;
    this.block(cx, cz, w, d, 1.0, Mat.Wood);
    const hw = (alongZ ? 1.6 : 2.8) / 2, hd = (alongZ ? 2.8 : 1.6) / 2;
    for (const a of [-1, 1]) for (const c of [-1, 1]) this.block(cx + a * hw, cz + c * hd, 0.1, 0.1, 2.3, Mat.Metal);
    this.raw(cx - hw - 0.1, 2.3, cz - hd - 0.1, cx + hw + 0.1, 2.38, cz + hd + 0.1, awning, true);
  }

  /** Kayalık kümesi: farklı yükseklikte iç içe kaya blokları (doğal görünüm). */
  rocks(cx: number, cz: number, size: number, h: number, seed: number): void {
    let s = seed * 9301 + 49297;
    const rnd = () => ((s = (s * 9301 + 49297) % 233280) / 233280);
    this.block(cx, cz, size, size * (0.7 + rnd() * 0.5), h, Mat.Rock);
    for (let i = 0; i < 3; i++) {
      const a = rnd() * Math.PI * 2, r = size * 0.45;
      const sz = size * (0.35 + rnd() * 0.3);
      this.block(cx + Math.cos(a) * r, cz + Math.sin(a) * r, sz, sz * (0.8 + rnd() * 0.4), h * (0.35 + rnd() * 0.45), Mat.Rock);
    }
  }

  /**
   * Merdiven: [x0..x1] x [z0..z1] dikdörtgenini dolduran basamaklar.
   * dir: yükselme yönü. Basamak yüksekliği rise / steps (0.45'ten küçük olmalı).
   */
  stairs(x0: number, z0: number, x1: number, z1: number, dir: "+x" | "-x" | "+z" | "-z", rise: number, mat: Mat, y = 0): void {
    const along = dir[1] === "x" ? Math.abs(x1 - x0) : Math.abs(z1 - z0);
    const steps = Math.max(2, Math.ceil(rise / 0.3));
    const sx = Math.min(x0, x1), ex = Math.max(x0, x1), sz = Math.min(z0, z1), ez = Math.max(z0, z1);
    const run = along / steps;
    for (let i = 0; i < steps; i++) {
      const top = y + (rise * (i + 1)) / steps;
      const a = i * run, b = (i + 1) * run;
      switch (dir) {
        case "+x": this.raw(sx + a, y, sz, sx + b, top, ez, mat); break;
        case "-x": this.raw(ex - b, y, sz, ex - a, top, ez, mat); break;
        case "+z": this.raw(sx, y, sz + a, ex, top, sz + b, mat); break;
        case "-z": this.raw(sx, y, ez - b, ex, top, ez - a, mat); break;
      }
    }
  }

  /**
   * İçi boş bina: dış hatları [x0..x1] x [z0..z1], duvar kalınlığı t, yüksekliği h.
   * openings: kapı ve pencereler. roof: düz çatı (true) veya açık (false).
   */
  building(
    x0: number, z0: number, x1: number, z1: number, h: number, mat: Mat,
    openings: Opening[] = [], opts: { t?: number; y?: number; roof?: boolean; roofMat?: Mat } = {},
  ): void {
    const t = opts.t ?? 0.35, y = opts.y ?? 0;
    // Her duvar: (sabit eksen değeri aralığı, duvar boyunca aralık)
    this.wall("n", x0, x1, z0, z0 + t, y, h, mat, openings);
    this.wall("s", x0, x1, z1 - t, z1, y, h, mat, openings);
    this.wall("w", z0 + t, z1 - t, x0, x0 + t, y, h, mat, openings);
    this.wall("e", z0 + t, z1 - t, x1 - t, x1, y, h, mat, openings);
    if (opts.roof !== false) this.raw(x0, y + h, z0, x1, y + h + 0.3, z1, opts.roofMat ?? Mat.Roof);
  }

  /** Açıklıkları kesilmiş tek duvar. u: duvar boyunca, [c0, c1]: kalınlık ekseni. */
  wall(
    side: Opening["side"], u0: number, u1: number, c0: number, c1: number,
    y: number, h: number, mat: Mat, openings: Opening[],
  ): void {
    const ops = openings.filter((o) => o.side === side)
      .map((o) => ({ a: Math.max(u0, Math.min(o.from, o.to)), b: Math.min(u1, Math.max(o.from, o.to)), y0: o.y0, y1: Math.min(h, o.y1) }))
      .filter((o) => o.b > o.a);
    // Kesim noktaları: duvar, açıklık kenarlarında dikey şeritlere bölünür
    const cuts = [u0, u1, ...ops.flatMap((o) => [o.a, o.b])].sort((p, q) => p - q);
    for (let i = 0; i < cuts.length - 1; i++) {
      const a = cuts[i], b = cuts[i + 1];
      if (b - a < 1e-4) continue;
      const mid = (a + b) / 2;
      // Bu şeritteki boşluklar (yükseklik aralıkları), aşağıdan yukarı
      const holes = ops.filter((o) => o.a <= mid && o.b >= mid).map((o) => [o.y0, o.y1] as const).sort((p, q) => p[0] - q[0]);
      let cur = 0;
      for (const [h0, h1] of [...holes, [h, h] as const]) {
        if (h0 > cur) this.wallPiece(side, a, b, c0, c1, y + cur, y + h0, mat);
        cur = Math.max(cur, h1);
      }
    }
  }

  private wallPiece(side: Opening["side"], a: number, b: number, c0: number, c1: number, y0: number, y1: number, mat: Mat): void {
    if (side === "n" || side === "s") this.raw(a, y0, c0, b, y1, c1, mat);
    else this.raw(c0, y0, a, c1, y1, b, mat);
  }
}

function box(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, mat: Mat): Box {
  return {
    min: [Math.min(x0, x1), Math.min(y0, y1), Math.min(z0, z1)],
    max: [Math.max(x0, x1), Math.max(y0, y1), Math.max(z0, z1)],
    mat,
  };
}

/** Yaw sabitleri: 0 kuzeye (-Z), π güneye, -π/2 doğuya, π/2 batıya bakar. */
export const FACE = { N: 0, S: Math.PI, E: -Math.PI / 2, W: Math.PI / 2 } as const;
