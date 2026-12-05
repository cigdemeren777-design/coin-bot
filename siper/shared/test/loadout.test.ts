/**
 * Silah düzeni testleri: yuva değiştirme, ayrı mermi sayaçları, fırlatma,
 * el bombası sekmesi/patlama süresi, bıçağın duvara saplanması.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { DEPO } from "../src/maps/depo.ts";
import { CollisionWorld } from "../src/physics.ts";
import {
  curAmmo, curReserve, EV_FIRE, EV_SWITCH, EV_THROW, newStepOut, stepPlayer, THROW_GRENADE, THROW_KNIFE,
  type SimInput, type SimPlayer,
} from "../src/sim.ts";
import { DT } from "../src/constants.ts";
import { KNIFE_ID, PISTOL_ID, SWITCH_TIME, WEAPONS, KNIFE_THROW_COOLDOWN, validPrimary, weaponName } from "../src/weapons.ts";
import { GRENADE_FUSE, grenadeDamage, newProjectile, stepProjectile, GRENADE_RADIUS } from "../src/projectile.ts";

const world = new CollisionWorld(DEPO);

function makePlayer(primary = 0): SimPlayer {
  const w = WEAPONS[primary];
  return {
    x: -28, y: 0, z: 0, vx: 0, vy: 0, vz: 0, grounded: true, crouch: 0, yaw: -Math.PI / 2, pitch: 0,
    weapon: primary, slot: 0, primary, ammoP: w.mag, resP: w.reserve, ammoS: 12, resS: 48, gren: 2, knifeCd: 0,
    reloadT: 0, fireCd: 0, spray: 0, shots: 0, trig: false, ads: false, alive: true, seed: 77, lock: false, smoke: 0, flash: 0, frz: false,
  };
}

function input(over: Partial<SimInput> = {}): SimInput {
  return { mf: 0, mr: 0, yaw: -Math.PI / 2, pitch: 0, fire: false, jump: false, crouch: false, ads: false, reload: false, sel: 0, thr: 0, ...over };
}

function run(p: SimPlayer, cmd: SimInput, steps: number): number {
  const out = newStepOut();
  let ev = 0;
  for (let i = 0; i < steps; i++) { stepPlayer(p, cmd, DT, world, out); ev |= out.events; }
  return ev;
}

test("sıradaki silah: ana → tabanca → bıçak → ana; çekerken ateş edilmez", () => {
  const p = makePlayer();
  let ev = run(p, input({ sel: 1 }), 1);
  assert.ok(ev & EV_SWITCH);
  assert.equal(p.slot, 1);
  assert.equal(p.weapon, PISTOL_ID);
  // Çekme süresi içinde ateş yok
  ev = run(p, input({ fire: true }), Math.floor(SWITCH_TIME / DT) - 2);
  assert.equal(ev & EV_FIRE, 0, "çekerken ateş etti");
  run(p, input(), 10);
  run(p, input({ sel: 1 }), 1);
  assert.equal(p.weapon, KNIFE_ID);
  run(p, input({ sel: 1 }), 1);
  assert.equal(p.slot, 0);
  assert.equal(p.weapon, 0);
});

test("silahların mermileri ayrı tutulur", () => {
  const p = makePlayer();
  run(p, input({ fire: true }), 15); // tüfekle birkaç atış
  const rifleLeft = p.ammoP;
  assert.ok(rifleLeft < 30);
  run(p, input({ sel: 3 }), 1); // tabancaya geç (yuva 1)
  run(p, input(), 15);
  assert.equal(curAmmo(p), 12);
  assert.equal(curReserve(p), 48);
  run(p, input({ fire: true }), 2);
  assert.equal(p.ammoS, 11);
  assert.equal(p.ammoP, rifleLeft, "tabanca tüfeğin mermisini harcadı");
  run(p, input({ sel: 4 }), 1); // bıçak
  assert.equal(curAmmo(p), 0);
});

test("el bombası: sayılı, fırlatma olayı ve hızı", () => {
  const p = makePlayer();
  const out = newStepOut();
  stepPlayer(p, input({ thr: THROW_GRENADE }), DT, world, out);
  assert.ok(out.events & EV_THROW);
  assert.equal(out.throwKind, THROW_GRENADE);
  assert.equal(p.gren, 1);
  assert.ok(out.tvx > 10, "doğuya (+X) atılmalı");
  assert.ok(out.tvy > 0, "biraz yukarı atılmalı");
  // Hemen ikinci atış yok (bekleme)
  stepPlayer(p, input({ thr: THROW_GRENADE }), DT, world, out);
  assert.equal(out.events & EV_THROW, 0);
  run(p, input(), 30);
  run(p, input({ thr: THROW_GRENADE }), 1);
  assert.equal(p.gren, 0);
  const ev = run(p, input({ thr: THROW_GRENADE }), 40);
  assert.equal(ev & EV_THROW, 0, "bomba bitti ama atıldı");
});

test("bıçak yalnız bıçak elindeyken fırlatılır ve bekleme süresi var", () => {
  const p = makePlayer();
  assert.equal(run(p, input({ thr: THROW_KNIFE }), 1) & EV_THROW, 0, "tüfekle bıçak fırlattı");
  run(p, input({ sel: 4 }), 1);
  run(p, input(), 20);
  assert.ok(run(p, input({ thr: THROW_KNIFE }), 1) & EV_THROW);
  assert.ok(p.knifeCd > KNIFE_THROW_COOLDOWN - 0.1);
  run(p, input(), 30);
  assert.equal(run(p, input({ thr: THROW_KNIFE }), 1) & EV_THROW, 0, "beklemeden ikinci bıçak");
  run(p, input(), Math.ceil(KNIFE_THROW_COOLDOWN / DT));
  assert.ok(run(p, input({ thr: THROW_KNIFE }), 1) & EV_THROW);
});

test("el bombası yere düşer, seker, durur ve harita içinde kalır", () => {
  const g = newProjectile("a:1", "a", THROW_GRENADE, -28, 1.6, 0, 8, 4, 0);
  let minY = Infinity;
  for (let t = 0; t < GRENADE_FUSE; t += DT) {
    stepProjectile(g, DT, world);
    minY = Math.min(minY, g.y);
  }
  assert.ok(minY > 0, `yerin içine girdi: ${minY}`);
  assert.ok(Math.abs(g.vx) < 0.5 && g.vy === 0, `durmadı: vx=${g.vx} vy=${g.vy}`);
  assert.ok(g.x > -28 && g.x < -10, `beklenmedik konum ${g.x}`);
});

test("bıçak duvara saplanır", () => {
  // Batı avlusundan kuzeye, z=-32 dış duvarına doğru
  const k = newProjectile("a:2", "a", THROW_KNIFE, -36, 1.6, -26, 0, 0, -30);
  let stuck = false;
  for (let i = 0; i < 30 && !stuck; i++) { stepProjectile(k, DT, world); stuck = k.stuck; }
  assert.ok(stuck, "saplanmadı");
  assert.ok(k.z > -32.5 && k.z < -28, `duvarın dışına geçti: z=${k.z}`);
});

test("patlama hasarı mesafeyle azalır, yarıçap dışında yok", () => {
  assert.ok(grenadeDamage(0) >= 100);
  assert.ok(grenadeDamage(3) < grenadeDamage(1));
  assert.equal(grenadeDamage(GRENADE_RADIUS), 0);
});

test("ana silah seçimi doğrulanır; adlar", () => {
  assert.equal(validPrimary(4), 4);
  assert.equal(validPrimary(5), 0, "bıçak ana silah olamaz");
  assert.equal(validPrimary("x"), 0);
  assert.equal(weaponName(6, "tr"), "El Bombası");
});
