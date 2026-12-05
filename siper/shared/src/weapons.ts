/**
 * SİLAH AYARLARI: dengeleme için tek yer.
 *
 * Bir silahı güçlendirmek/zayıflatmak için sadece bu dosyadaki sayıları
 * değiştirmek yeterli; sunucu ve istemci aynı değerleri kullanır.
 *
 * Açılar radyan cinsindendir (1° ≈ 0.01745 rad).
 *
 * Denge notu: hasarlar oyuncu isteğiyle ~%33 düşürüldü (can daha yavaş bitsin).
 * Taarruz tüfeği: gövdeye 6 mermi (eskiden 4), kafaya 2 mermi.
 */

export interface WeaponDef {
  /** Sabit kimlik (ağda bu sayı gider). */
  id: number;
  key: string;
  name: { tr: string; en: string };
  /** Gövdeye tek mermi hasarı. */
  damage: number;
  /** Kafa vuruşu çarpanı. */
  headMult: number;
  /** Bacak vuruşu çarpanı. */
  legMult: number;
  /** Dakikadaki atış sayısı. */
  rpm: number;
  /** Basılı tutunca sürekli ateş eder mi? */
  auto: boolean;
  /** Bir atıştaki saçma sayısı (pompalı için > 1). */
  pellets: number;
  /** Şarjör kapasitesi. */
  mag: number;
  /** Başlangıç yedek mermisi. */
  reserve: number;
  /** Şarjör değiştirme süresi (sn). */
  reloadTime: number;
  /** En uzak menzil (m). Ötesine mermi gitmez. */
  range: number;
  /** Hasar bu mesafeden sonra düşmeye başlar (m). */
  falloffStart: number;
  /** Menzil sonundaki hasar oranı. */
  falloffMin: number;
  /** Dağılım: kalçadan, nişanlı, hareket ederken eklenen, havadayken eklenen (rad). */
  spreadHip: number;
  spreadAds: number;
  spreadMove: number;
  spreadAir: number;
  /** Geri tepme deseni: her atışta bakışa eklenen [yukarı, yana] (rad). */
  recoil: ReadonlyArray<readonly [number, number]>;
  /** Seri sayacının saniyede azalma hızı (atış/sn): ateş bırakılınca desen başa döner. */
  recoilRecover: number;
  /** Kamera sarsıntısı şiddeti (görsel). */
  kick: number;
  /** Taşırken hız çarpanı. */
  moveMult: number;
  /** Nişan alınca görüş açısı (derece). */
  adsFov: number;
  /** Yakın dövüş silahı mı? */
  melee?: boolean;
}

/**
 * Geri tepme deseni üretici: önce düz yukarı, sonra sağa-sola yılan gibi.
 * Aynı desen her seferinde tekrar eder; oyuncu öğrenip telafi edebilir.
 */
function pattern(shots: number, up: number, side: number, settleAfter: number): Array<[number, number]> {
  const out: Array<[number, number]> = [];
  for (let i = 0; i < shots; i++) {
    const rise = i < settleAfter ? up : up * 0.25;
    const sway = i < 3 ? 0 : side * Math.sin(i * 0.55) * (i < settleAfter ? 0.6 : 1.2);
    out.push([rise, sway]);
  }
  return out;
}

const DEG = Math.PI / 180;

export const WEAPONS: readonly WeaponDef[] = [
  {
    id: 0, key: "rifle", name: { tr: "Taarruz Tüfeği", en: "Assault Rifle" },
    damage: 19, headMult: 3.6, legMult: 0.75, rpm: 600, auto: true, pellets: 1,
    mag: 30, reserve: 90, reloadTime: 2.2,
    range: 150, falloffStart: 35, falloffMin: 0.65,
    spreadHip: 2.2 * DEG, spreadAds: 0.15 * DEG, spreadMove: 2.4 * DEG, spreadAir: 6 * DEG,
    recoil: pattern(30, 0.55 * DEG, 0.45 * DEG, 9), recoilRecover: 9,
    kick: 1, moveMult: 0.92, adsFov: 50,
  },
  {
    id: 1, key: "pistol", name: { tr: "Tabanca", en: "Pistol" },
    damage: 18, headMult: 3.2, legMult: 0.75, rpm: 380, auto: false, pellets: 1,
    mag: 12, reserve: 48, reloadTime: 1.6,
    range: 80, falloffStart: 18, falloffMin: 0.55,
    spreadHip: 1.4 * DEG, spreadAds: 0.25 * DEG, spreadMove: 1.6 * DEG, spreadAir: 5 * DEG,
    recoil: pattern(12, 0.9 * DEG, 0.2 * DEG, 12), recoilRecover: 7,
    kick: 0.8, moveMult: 1, adsFov: 58,
  },
  {
    id: 2, key: "smg", name: { tr: "Hafif Makineli", en: "SMG" },
    damage: 14, headMult: 2.6, legMult: 0.8, rpm: 900, auto: true, pellets: 1,
    mag: 32, reserve: 128, reloadTime: 2.0,
    range: 90, falloffStart: 15, falloffMin: 0.5,
    spreadHip: 2.6 * DEG, spreadAds: 0.6 * DEG, spreadMove: 1.2 * DEG, spreadAir: 5 * DEG,
    recoil: pattern(32, 0.35 * DEG, 0.4 * DEG, 10), recoilRecover: 12,
    kick: 0.6, moveMult: 1, adsFov: 55,
  },
  {
    id: 3, key: "shotgun", name: { tr: "Pompalı", en: "Shotgun" },
    damage: 12, headMult: 1.6, legMult: 0.8, rpm: 70, auto: false, pellets: 9,
    mag: 7, reserve: 28, reloadTime: 2.8,
    range: 40, falloffStart: 7, falloffMin: 0.2,
    spreadHip: 5.5 * DEG, spreadAds: 4 * DEG, spreadMove: 1 * DEG, spreadAir: 3 * DEG,
    recoil: pattern(7, 3.5 * DEG, 0.6 * DEG, 7), recoilRecover: 2.5,
    kick: 2.2, moveMult: 0.95, adsFov: 60,
  },
  {
    id: 4, key: "sniper", name: { tr: "Keskin Nişancı Tüfeği", en: "Sniper Rifle" },
    damage: 85, headMult: 2.5, legMult: 0.8, rpm: 45, auto: false, pellets: 1,
    mag: 5, reserve: 20, reloadTime: 3.2,
    range: 400, falloffStart: 400, falloffMin: 1,
    spreadHip: 6 * DEG, spreadAds: 0, spreadMove: 4 * DEG, spreadAir: 10 * DEG,
    recoil: pattern(5, 4 * DEG, 0.4 * DEG, 5), recoilRecover: 1.5,
    kick: 2.5, moveMult: 0.85, adsFov: 20,
  },
  {
    id: 5, key: "knife", name: { tr: "Bıçak", en: "Knife" }, melee: true,
    damage: 45, headMult: 1, legMult: 1, rpm: 120, auto: true, pellets: 1,
    mag: 0, reserve: 0, reloadTime: 0,
    range: 1.8, falloffStart: 1.8, falloffMin: 1,
    spreadHip: 0, spreadAds: 0, spreadMove: 0, spreadAir: 0,
    recoil: [[0, 0]], recoilRecover: 10,
    kick: 0.3, moveMult: 1.1, adsFov: 75,
  },
];

/** Varsayılan ana silah (taarruz tüfeği). */
export const DEFAULT_WEAPON = 0;

// --- Taşıma düzeni (loadout) ---
// Her oyuncu 3 yuva taşır: 0 = ana silah (seçilebilir), 1 = tabanca, 2 = bıçak.
// Ayrıca el bombası (ayrı düğme) ve fırlatılabilir bıçak (bıçaktayken nişan düğmesi).
export const SLOT_PRIMARY = 0;
export const SLOT_PISTOL = 1;
export const SLOT_KNIFE = 2;
export const PISTOL_ID = 1;
export const KNIFE_ID = 5;
/** Ana silah olarak seçilebilenler. */
export const PRIMARY_IDS = [0, 2, 3, 4] as const;
/** Silah değiştirme (çekme) süresi (sn): bu sürede ateş edilemez. */
export const SWITCH_TIME = 0.45;

/** El bombası ve fırlatılan bıçak: öldürme akışında görünen kimlikler. */
export const GRENADE_ID = 6;
export const THROWN_KNIFE_ID = 7;
/** Her canda verilen el bombası sayısı. */
export const GRENADES_PER_LIFE = 2;
/** El bombası atınca bir sonraki atışa/atmaya kadar bekleme (sn). */
export const THROW_TIME = 0.6;
/** Fırlatılan bıçağın yenilenme süresi (sn). */
export const KNIFE_THROW_COOLDOWN = 6;
/** Bıçakla arkadan vuruş hasarı (tek vuruş). */
export const BACKSTAB_DAMAGE = 200;
/** Fırlatılan bıçağın hasarı. */
export const THROWN_KNIFE_DAMAGE = 100;

/** Ana silah seçimi geçerli mi? Değilse varsayılan. */
export function validPrimary(id: unknown): number {
  const n = Number(id);
  return (PRIMARY_IDS as readonly number[]).includes(n) ? n : DEFAULT_WEAPON;
}

/** Yuvadaki silahın kimliği. */
export function slotWeapon(slot: number, primary: number): number {
  return slot === SLOT_PISTOL ? PISTOL_ID : slot === SLOT_KNIFE ? KNIFE_ID : primary;
}

/** Öldürme akışı / arayüz için ad (el bombası ve fırlatılan bıçak dahil). */
export function weaponName(id: number, lang: "tr" | "en"): string {
  if (id === GRENADE_ID) return lang === "tr" ? "El Bombası" : "Grenade";
  if (id === THROWN_KNIFE_ID) return lang === "tr" ? "Fırlatılan Bıçak" : "Thrown Knife";
  return weaponById(id).name[lang];
}

export function weaponById(id: number): WeaponDef {
  return WEAPONS[id] ?? WEAPONS[DEFAULT_WEAPON];
}

/** İki atış arası süre (sn). */
export function fireInterval(w: WeaponDef): number {
  return 60 / w.rpm;
}

/**
 * Seri sayacına göre toplam geri tepme ofseti [yukarı, yana] (rad).
 * Sayaç kesirli olabilir (zamanla azalıyor); aradaki değer doğrusal karıştırılır.
 */
export function recoilOffset(w: WeaponDef, spray: number, out: { pitch: number; yaw: number }): void {
  const pat = w.recoil;
  let p = 0, y = 0;
  const whole = Math.floor(spray);
  const n = Math.min(whole, pat.length);
  for (let i = 0; i < n; i++) { p += pat[i][0]; y += pat[i][1]; }
  const frac = spray - whole;
  if (frac > 0 && whole < pat.length) { p += pat[whole][0] * frac; y += pat[whole][1] * frac; }
  out.pitch = p;
  out.yaw = y;
}

/** Mesafeye göre hasar çarpanı. */
export function falloff(w: WeaponDef, dist: number): number {
  if (dist <= w.falloffStart) return 1;
  if (dist >= w.range) return w.falloffMin;
  const k = (dist - w.falloffStart) / (w.range - w.falloffStart);
  return 1 + (w.falloffMin - 1) * k;
}
