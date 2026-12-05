/**
 * PAYLAŞILAN SİMÜLASYON ADIMI
 *
 * `stepPlayer` bir oyuncuyu tek bir girdiyle tam bir sabit adım (1/30 sn)
 * ilerletir: hareket, zıplama, eğilme, çarpışma ve silah (atış hızı,
 * şarjör, geri tepme, dağılım).
 *
 * Sunucu bu fonksiyonu yetkili sonuç için, istemci ise anında tepki
 * (tahmin) ve sunucu düzeltmesinden sonra yeniden oynatma için çalıştırır.
 * Kural: Bu fonksiyon SADECE argümanlarına bakar (saat yok, Math.random yok).
 */
import {
  ADS_SPEED_MULT, AIR_ACCEL, AXIS_MAX, CROUCH_EYE_HEIGHT, CROUCH_RATE, CROUCH_SPEED_MULT,
  EYE_HEIGHT, FRICTION, GRAVITY, GROUND_ACCEL, JUMP_SPEED, MAX_FALL_SPEED, PITCH_LIMIT,
  PLAYER_HALF_WIDTH, PLAYER_HEIGHT, RUN_SPEED, STEP_HEIGHT, STOP_SPEED,
} from "./constants.ts";
import { bodyHeight, type CollisionWorld } from "./physics.ts";
import {
  fireInterval, KNIFE_THROW_COOLDOWN, recoilOffset, SLOT_KNIFE, SLOT_PISTOL, slotWeapon, SWITCH_TIME, THROW_TIME,
  weaponById, type WeaponDef,
} from "./weapons.ts";

/** Simülasyonun okuduğu/yazdığı oyuncu alanları (Player şemasının alt kümesi). */
export interface SimPlayer {
  x: number; y: number; z: number;
  vx: number; vy: number; vz: number;
  grounded: boolean;
  crouch: number;
  yaw: number; pitch: number;
  weapon: number;
  slot: number; primary: number;
  ammoP: number; resP: number; ammoS: number; resS: number;
  gren: number; knifeCd: number;
  /** Kalan sis ve flaş bombası. */
  smoke: number; flash: number;
  reloadT: number; fireCd: number; spray: number; shots: number;
  trig: boolean; ads: boolean;
  alive: boolean;
  seed: number;
  /** Silah değiştirilemez (mod kuralı). */
  lock: boolean;
  /** Raunt başı beklemesi: yürüyemez, zıplayamaz, ateş edemez (bakabilir). */
  frz: boolean;
}

/** Simülasyonun okuduğu girdi alanları (PlayerInput şemasıyla aynı). */
export interface SimInput {
  mf: number; mr: number;
  yaw: number; pitch: number;
  fire: boolean; jump: boolean; crouch: boolean; ads: boolean; reload: boolean;
  /** Silah seçimi: 0 = yok, 1 = sıradaki, 2..4 = yuva 0..2. */
  sel: number;
  /** Fırlatma: 0 = yok, 1 = el bombası, 2 = bıçak, 3 = sis bombası, 4 = flaş bombası. */
  thr: number;
}

// Adımın ürettiği olaylar (bit maskesi): ses/efekt ve sunucu atış işlemi için.
export const EV_FIRE = 1;
export const EV_JUMP = 2;
export const EV_LAND = 4;
export const EV_RELOAD = 8;
export const EV_RELOAD_DONE = 16;
export const EV_DRY = 32;
export const EV_THROW = 64;
export const EV_SWITCH = 128;

/** Fırlatma türleri (StepOut.throwKind ve mermi/eşya türü). */
export const THROW_GRENADE = 1;
export const THROW_KNIFE = 2;
export const THROW_SMOKE = 3;
export const THROW_FLASH = 4;
/** Bomba türleri (bıçak dışındakiler: kavisli atılır, seker). */
export const BOMB_KINDS = [THROW_GRENADE, THROW_SMOKE, THROW_FLASH] as const;
export function isBomb(kind: number): boolean { return kind === THROW_GRENADE || kind === THROW_SMOKE || kind === THROW_FLASH; }
/** Fırlatma hızları (m/sn). */
const GRENADE_SPEED = 17;
const KNIFE_SPEED = 30;

/** En fazla saçma sayısı (pompalı). */
export const MAX_PELLETS = 12;

/** Adımın çıktısı. Bir kez oluşturulup tekrar kullanılır (bellek ayırmaz). */
export interface StepOut {
  events: number;
  /** Atış yapıldıysa göz konumu (merminin çıktığı yer). */
  ox: number; oy: number; oz: number;
  /** Saçma sayısı ve yönleri (birim vektörler, [x,y,z] * pellets). */
  pellets: number;
  dirs: Float64Array;
  /** Atışta kullanılan silah. */
  weapon: number;
  /** Fırlatma olduysa türü (THROW_*), başlangıç konumu ve hızı. */
  throwKind: number;
  tx: number; ty: number; tz: number;
  tvx: number; tvy: number; tvz: number;
  /** Fırlatmanın sayaç değeri (oyuncunun `shots` sayacı): mermi kimliği için. */
  throwId: number;
}

export function newStepOut(): StepOut {
  return {
    events: 0, ox: 0, oy: 0, oz: 0, pellets: 0, dirs: new Float64Array(MAX_PELLETS * 3), weapon: 0,
    throwKind: 0, tx: 0, ty: 0, tz: 0, tvx: 0, tvy: 0, tvz: 0, throwId: 0,
  };
}

/** Elde tutulan silahın şarjöründeki mermi (bıçakta 0). */
export function curAmmo(p: SimPlayer): number {
  return p.slot === SLOT_KNIFE ? 0 : p.slot === SLOT_PISTOL ? p.ammoS : p.ammoP;
}

/** Elde tutulan silahın yedek mermisi (bıçakta 0). */
export function curReserve(p: SimPlayer): number {
  return p.slot === SLOT_KNIFE ? 0 : p.slot === SLOT_PISTOL ? p.resS : p.resP;
}

/** Elde tutulan silahın mermi sayılarını yazar (bıçakta bir şey yapmaz). */
function setCur(p: SimPlayer, ammo: number, reserve: number): void {
  if (p.slot === SLOT_PISTOL) { p.ammoS = ammo; p.resS = reserve; }
  else if (p.slot !== SLOT_KNIFE) { p.ammoP = ammo; p.resP = reserve; }
}

/** Eğilme oranına göre göz yüksekliği. */
export function eyeHeight(crouch: number): number {
  return EYE_HEIGHT + (CROUCH_EYE_HEIGHT - EYE_HEIGHT) * crouch;
}

/** Bakış açılarından ileri yön vektörü. yaw = 0 → -Z, pitch > 0 → yukarı. */
export function forwardFromAngles(yaw: number, pitch: number, out: { x: number; y: number; z: number }): void {
  const cp = Math.cos(pitch);
  out.x = -Math.sin(yaw) * cp;
  out.y = Math.sin(pitch);
  out.z = -Math.cos(yaw) * cp;
}

/** Deterministik 32 bit karma → [0, 1). Dağılım (spread) için. */
export function hash01(a: number, b: number, c: number): number {
  let h = Math.imul(a ^ 0x9e3779b9, 0x85ebca6b) ^ Math.imul((b + 0x632be5ab) | 0, 0xc2b2ae35) ^ Math.imul((c + 0x27d4eb2f) | 0, 0x165667b1);
  h ^= h >>> 15;
  h = Math.imul(h, 0x2c1b3c6d);
  h ^= h >>> 12;
  h = Math.imul(h, 0x297a2d39);
  h ^= h >>> 15;
  return (h >>> 0) / 4294967296;
}

/** Oyuncunun o anki dağılım açısı (rad): nişan, hareket, havada olma. */
export function currentSpread(p: SimPlayer, w: WeaponDef): number {
  let s = p.ads ? w.spreadAds : w.spreadHip;
  const speed = Math.sqrt(p.vx * p.vx + p.vz * p.vz);
  const moveK = Math.min(1, speed / RUN_SPEED);
  s += w.spreadMove * moveK * (p.ads ? 0.5 : 1);
  if (!p.grounded) s += w.spreadAir;
  if (p.crouch > 0.5) s *= 0.8;
  return s;
}

const recoilTmp = { pitch: 0, yaw: 0 };
const fwdTmp = { x: 0, y: 0, z: 0 };

/** Atış yönlerini hesaplar (geri tepme + dağılım) ve `out`a yazar. */
function computeShot(p: SimPlayer, w: WeaponDef, out: StepOut): void {
  recoilOffset(w, p.spray, recoilTmp);
  const spread = currentSpread(p, w);
  const baseYaw = p.yaw - recoilTmp.yaw;
  const basePitch = p.pitch + recoilTmp.pitch;
  const n = Math.min(w.pellets, MAX_PELLETS);
  for (let i = 0; i < n; i++) {
    const u1 = hash01(p.seed, p.shots, i * 2);
    const u2 = hash01(p.seed, p.shots, i * 2 + 1);
    const ang = u1 * Math.PI * 2;
    const r = spread * Math.sqrt(u2);
    forwardFromAngles(baseYaw + Math.cos(ang) * r, basePitch + Math.sin(ang) * r, fwdTmp);
    out.dirs[i * 3] = fwdTmp.x;
    out.dirs[i * 3 + 1] = fwdTmp.y;
    out.dirs[i * 3 + 2] = fwdTmp.z;
  }
  out.pellets = n;
  out.ox = p.x;
  out.oy = p.y + eyeHeight(p.crouch);
  out.oz = p.z;
  out.weapon = w.id;
}

/** Quake tarzı ivmelenme: hedef yöndeki hız bileşenini hedef hıza doğru artırır. */
function accelerate(p: SimPlayer, wx: number, wz: number, wishSpeed: number, accel: number, dt: number): void {
  const current = p.vx * wx + p.vz * wz;
  const add = wishSpeed - current;
  if (add <= 0) return;
  const step = Math.min(accel * dt * wishSpeed, add);
  p.vx += step * wx;
  p.vz += step * wz;
}

function applyFriction(p: SimPlayer, dt: number): void {
  const speed = Math.sqrt(p.vx * p.vx + p.vz * p.vz);
  if (speed < 1e-4) { p.vx = 0; p.vz = 0; return; }
  const control = speed < STOP_SPEED ? STOP_SPEED : speed;
  const newSpeed = Math.max(0, speed - control * FRICTION * dt);
  const k = newSpeed / speed;
  p.vx *= k;
  p.vz *= k;
}

/** El merdiveninde tırmanma hızı (m/sn). */
const CLIMB_SPEED = 3.2;

/** Havada basamak/kenar çıkmaya izin verilen en yüksek dikey hız (m/sn). */
const AIR_STEP_MAX_VY = 2.5;

// Basamak denemesi için geçici gövde
const tmpBody = { x: 0, y: 0, z: 0 };

/**
 * Gövdeyi hızına göre hareket ettirir: yatay kayma, basamak çıkma,
 * dikey hareket ve merdiven inişinde yere yapışma.
 */
function moveBody(world: CollisionWorld, p: SimPlayer, h: number, dt: number): number {
  const hw = PLAYER_HALF_WIDTH;
  const wasGrounded = p.grounded;
  let events = 0;
  const dx = p.vx * dt, dz = p.vz * dt;
  const sx = p.x, sy = p.y, sz = p.z;

  // 1) Yatay kayma (önce X sonra Z: duvar boyunca kayar)
  const mx = world.sweepX(p, hw, h, dx);
  const mz = world.sweepZ(p, hw, h, dz);
  let blockedX = Math.abs(mx - dx) > 1e-6;
  let blockedZ = Math.abs(mz - dz) > 1e-6;

  // 2) Bir şeye takıldıysak basamak çıkmayı dene. Havadayken de denenir: zıplayıp
  //    sandık kenarına takılan oyuncu üstüne çıkar (telefonda zıplamayı affedici yapar).
  //    Havadayken sadece tepe noktasına yakınken (yükselme hızı düşükken) denenir ve
  //    başarılı olursa yükselme kesilir; böylece tek zıplamayla iki basamak zincirlenemez.
  if ((blockedX || blockedZ) && (wasGrounded ? p.vy <= 0 : p.vy < AIR_STEP_MAX_VY)) {
    tmpBody.x = sx; tmpBody.y = sy; tmpBody.z = sz;
    const up = world.sweepY(tmpBody, hw, h, STEP_HEIGHT);
    if (up > 0.02) {
      const mx2 = world.sweepX(tmpBody, hw, h, dx);
      const mz2 = world.sweepZ(tmpBody, hw, h, dz);
      world.sweepY(tmpBody, hw, h, -up - 0.01);
      const d1 = (p.x - sx) * (p.x - sx) + (p.z - sz) * (p.z - sz);
      const d2 = (tmpBody.x - sx) * (tmpBody.x - sx) + (tmpBody.z - sz) * (tmpBody.z - sz);
      if (d2 > d1 + 1e-6) {
        p.x = tmpBody.x; p.y = tmpBody.y; p.z = tmpBody.z;
        if (!wasGrounded && p.vy > 0) p.vy = 0;
        blockedX = Math.abs(mx2 - dx) > 1e-6;
        blockedZ = Math.abs(mz2 - dz) > 1e-6;
      }
    }
  }
  // Yerdeyken duvara doğru hız sıfırlanır. Havadayken korunur: kenarı aşınca hız kaybolmaz.
  if (wasGrounded) {
    if (blockedX) p.vx = 0;
    if (blockedZ) p.vz = 0;
  }

  // 3) Dikey hareket
  const dy = p.vy * dt;
  const my = world.sweepY(p, hw, h, dy);
  if (dy < 0 && my > dy + 1e-7) {
    p.grounded = true;
    p.vy = 0;
  } else if (dy > 0 && my < dy - 1e-7) {
    p.vy = 0; // tavana çarptı
    p.grounded = false;
  } else {
    p.grounded = false;
  }

  // 4) Merdiven/rampa inişi: az önce yerdeydik ve zıplamıyorsak yere yapış
  if (wasGrounded && !p.grounded && p.vy <= 0) {
    tmpBody.x = p.x; tmpBody.y = p.y; tmpBody.z = p.z;
    const down = world.sweepY(tmpBody, hw, h, -STEP_HEIGHT);
    if (down > -STEP_HEIGHT + 1e-6) {
      p.y = tmpBody.y;
      p.grounded = true;
      p.vy = 0;
    }
  }
  if (!wasGrounded && p.grounded) events |= EV_LAND;
  return events;
}

/** Silah adımı: zamanlayıcılar, şarjör, atış. */
function weaponStep(p: SimPlayer, w: WeaponDef, cmd: SimInput, dt: number, out: StepOut): void {

  // Şarjör değiştirme sürüyor mu?
  if (p.reloadT > 0) {
    p.reloadT -= dt;
    if (p.reloadT <= 1e-5) {
      p.reloadT = 0;
      const ammo = curAmmo(p), reserve = curReserve(p);
      const take = Math.min(w.mag - ammo, reserve);
      setCur(p, ammo + take, reserve - take);
      out.events |= EV_RELOAD_DONE;
    }
  } else if (cmd.reload && !w.melee && curAmmo(p) < w.mag && curReserve(p) > 0) {
    p.reloadT = w.reloadTime;
    out.events |= EV_RELOAD;
  }

  const wantFire = cmd.fire && (w.auto || !p.trig);
  let shot = false;
  if (wantFire && p.reloadT <= 0 && p.fireCd <= 1e-5) {
    if (w.melee || curAmmo(p) > 0) {
      computeShot(p, w, out);
      if (!w.melee) setCur(p, curAmmo(p) - 1, curReserve(p));
      p.shots = (p.shots + 1) & 0xffff;
      p.spray = Math.min(p.spray + 1, w.recoil.length);
      p.fireCd += fireInterval(w);
      out.events |= EV_FIRE;
      shot = true;
    } else if (curReserve(p) > 0) {
      // boş şarjörle tetik: otomatik şarjör değiştir
      p.reloadT = w.reloadTime;
      out.events |= EV_RELOAD;
    } else if (!p.trig) {
      out.events |= EV_DRY;
    }
  }
  if (!shot) {
    // Tetik bırakıldıysa birikmiş atış hakkı tutulmaz
    if (!cmd.fire && p.fireCd <= 0) p.fireCd = 0;
    // Atışlar arası süre dolduysa geri tepme toparlanır (desen başa döner)
    if (p.fireCd <= 0) p.spray = Math.max(0, p.spray - w.recoilRecover * dt);
  }
  // Zamanlayıcı adım sonunda azalır; kesirli atış aralıkları bir sonraki atışa devreder.
  p.fireCd = Math.max(p.fireCd - dt, -dt);
  p.trig = cmd.fire;
}

/**
 * Silah değiştirme: istenen yuvaya geçer, şarjör değiştirme iptal olur,
 * çekme süresi boyunca ateş edilemez.
 */
function switchStep(p: SimPlayer, cmd: SimInput, out: StepOut): void {
  if (cmd.sel <= 0 || p.lock) return;
  const target = cmd.sel === 1 ? (p.slot + 1) % 3 : cmd.sel - 2;
  if (target < 0 || target > 2 || target === p.slot) return;
  p.slot = target;
  p.weapon = slotWeapon(target, p.primary);
  p.reloadT = 0;
  p.spray = 0;
  p.ads = false;
  p.fireCd = Math.max(p.fireCd, SWITCH_TIME);
  out.events |= EV_SWITCH;
}

/** Fırlatma: el bombası (sayılı) veya bıçak (bıçak elindeyken, bekleme süreli). */
function throwStep(p: SimPlayer, cmd: SimInput, dt: number, out: StepOut): void {
  if (p.knifeCd > 0) p.knifeCd = Math.max(0, p.knifeCd - dt);
  if (cmd.thr === 0 || p.fireCd > 1e-5) return;
  let kind = 0, speed = 0;
  if (cmd.thr === THROW_GRENADE && p.gren > 0) {
    kind = THROW_GRENADE; speed = GRENADE_SPEED;
    p.gren -= 1;
  } else if (cmd.thr === THROW_SMOKE && p.smoke > 0) {
    kind = THROW_SMOKE; speed = GRENADE_SPEED;
    p.smoke -= 1;
  } else if (cmd.thr === THROW_FLASH && p.flash > 0) {
    kind = THROW_FLASH; speed = GRENADE_SPEED;
    p.flash -= 1;
  } else if (cmd.thr === THROW_KNIFE && p.slot === SLOT_KNIFE && p.knifeCd <= 0) {
    kind = THROW_KNIFE; speed = KNIFE_SPEED;
    p.knifeCd = KNIFE_THROW_COOLDOWN;
  }
  if (!kind) return;
  p.reloadT = 0;
  p.fireCd = THROW_TIME;
  // El bombası biraz yukarı atılır (kavisli), bıçak düz gider
  const bomb = kind !== THROW_KNIFE;
  forwardFromAngles(p.yaw, p.pitch + (bomb ? 0.12 : 0.01), fwdTmp);
  out.throwKind = kind;
  out.tx = p.x; out.ty = p.y + eyeHeight(p.crouch); out.tz = p.z;
  out.tvx = fwdTmp.x * speed + p.vx * 0.5;
  out.tvy = fwdTmp.y * speed + (bomb ? 2 : 0);
  out.tvz = fwdTmp.z * speed + p.vz * 0.5;
  p.shots = (p.shots + 1) & 0xffff;
  out.throwId = p.shots;
  out.events |= EV_THROW;
}

const f32 = Math.fround;

/**
 * Oyuncuyu bir girdiyle bir adım ilerletir. `out` atış ve olay bilgisini alır.
 */
export function stepPlayer(p: SimPlayer, cmd: SimInput, dt: number, world: CollisionWorld, out: StepOut): void {
  out.events = 0;
  out.pellets = 0;
  out.throwKind = 0;
  p.yaw = cmd.yaw;
  p.pitch = cmd.pitch > PITCH_LIMIT ? PITCH_LIMIT : cmd.pitch < -PITCH_LIMIT ? -PITCH_LIMIT : cmd.pitch;
  if (!p.alive) {
    // Ölüyken kıpırdamaz; sadece tetik durumu takip edilir.
    p.vx = 0; p.vz = 0; p.ads = false;
    p.trig = cmd.fire;
    quantize(p);
    return;
  }

  switchStep(p, cmd, out);
  const w = weaponById(p.weapon);
  p.ads = cmd.ads && p.reloadT <= 0 && !w.melee;

  // --- Eğilme (kalkarken tavan kontrolü) ---
  const wantCrouch = cmd.crouch ? 1 : 0;
  if (p.crouch < wantCrouch) {
    p.crouch = Math.min(1, p.crouch + CROUCH_RATE * dt);
  } else if (p.crouch > wantCrouch) {
    const next = Math.max(0, p.crouch - CROUCH_RATE * dt);
    const hw = PLAYER_HALF_WIDTH;
    if (!world.overlaps(p.x - hw, p.y, p.z - hw, p.x + hw, p.y + bodyHeight(next), p.z + hw)) p.crouch = next;
  }
  const h = bodyHeight(p.crouch);

  // --- İstenen hareket yönü ---
  let f = p.frz ? 0 : cmd.mf / AXIS_MAX, r = p.frz ? 0 : cmd.mr / AXIS_MAX;
  let len = Math.sqrt(f * f + r * r);
  if (len > 1) { f /= len; r /= len; len = 1; }
  const sy = Math.sin(p.yaw), cy = Math.cos(p.yaw);
  let wx = -sy * f + cy * r;
  let wz = -cy * f - sy * r;
  const wl = Math.sqrt(wx * wx + wz * wz);
  if (wl > 1e-6) { wx /= wl; wz /= wl; }
  let wishSpeed = RUN_SPEED * len * w.moveMult;
  if (p.crouch > 0.5) wishSpeed *= CROUCH_SPEED_MULT;
  if (p.ads) wishSpeed *= ADS_SPEED_MULT;

  // --- El merdiveni: ileri basınca tırmanır, geri basınca iner, bırakınca tutunur ---
  const ladder = world.onLadder(p.x, p.y, p.z, PLAYER_HALF_WIDTH, h);

  if (p.grounded || ladder) {
    applyFriction(p, dt);
    if (wl > 1e-6) accelerate(p, wx, wz, wishSpeed, GROUND_ACCEL, dt);
  } else if (wl > 1e-6) {
    accelerate(p, wx, wz, wishSpeed, AIR_ACCEL, dt);
  }

  // --- Zıplama (merdivendeyken de zıplanarak bırakılır) ---
  if (cmd.jump && !p.frz && (p.grounded || ladder) && p.crouch < 0.5) {
    p.vy = ladder && !p.grounded ? JUMP_SPEED * 0.6 : JUMP_SPEED;
    p.grounded = false;
    out.events |= EV_JUMP;
  } else if (ladder && !p.grounded || ladder && f > 0.1) {
    // Aşağı bakarak ileri basmak da iner (telefonda tek parmakla kolaylık)
    const dirY = f > 0.1 ? (p.pitch < -0.6 ? -1 : 1) : f < -0.1 ? -1 : 0;
    p.vy = dirY * CLIMB_SPEED * Math.max(Math.abs(f), 0.5);
  }

  // --- Yerçekimi ve hareket ---
  if (!ladder || cmd.jump) p.vy = Math.max(p.vy - GRAVITY * dt, -MAX_FALL_SPEED);
  out.events |= moveBody(world, p, h, dt);

  // --- Silah (beklemede yalnız tetik takip edilir) ---
  if (p.frz) { p.trig = cmd.fire; quantize(p); return; }
  weaponStep(p, w, cmd, dt, out);
  throwStep(p, cmd, dt, out);

  quantize(p);
}

/**
 * Ağ üzerinden float32 olarak giden alanları adım sonunda float32'ye yuvarlar.
 * Böylece sunucunun gönderdiği değer, istemcinin tahmin ettiğiyle bit bit aynı olur.
 */
function quantize(p: SimPlayer): void {
  p.x = f32(p.x); p.y = f32(p.y); p.z = f32(p.z);
  p.vx = f32(p.vx); p.vy = f32(p.vy); p.vz = f32(p.vz);
  p.crouch = f32(p.crouch);
  p.yaw = f32(p.yaw); p.pitch = f32(p.pitch);
  p.knifeCd = f32(p.knifeCd);
  p.reloadT = f32(p.reloadT); p.fireCd = f32(p.fireCd); p.spray = f32(p.spray);
}

/** Oyuncunun hareket gövdesinin boyu (çizim/kamera için). */
export { bodyHeight };
export { PLAYER_HEIGHT };
