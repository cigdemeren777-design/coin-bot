/**
 * Ortak simülasyon testleri: hareket, çarpışma, basamak, zıplama, atış, şarjör,
 * ışın testleri ve determinizm.
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { DEPO } from "../src/maps/depo.ts";
import { CollisionWorld, HitPart, newRayHit, rayPlayer } from "../src/physics.ts";
import { EV_FIRE, EV_RELOAD, EV_RELOAD_DONE, newStepOut, stepPlayer, type SimInput, type SimPlayer } from "../src/sim.ts";
import { DT, PLAYER_HALF_WIDTH, PLAYER_HEIGHT } from "../src/constants.ts";
import { WEAPONS } from "../src/weapons.ts";
import { computeDamage } from "../src/combat.ts";

const world = new CollisionWorld(DEPO);

function makePlayer(x: number, z: number, y = 0): SimPlayer {
  const w = WEAPONS[0];
  return {
    x, y, z, vx: 0, vy: 0, vz: 0, grounded: true, crouch: 0, yaw: 0, pitch: 0,
    weapon: 0, slot: 0, primary: 0, ammoP: w.mag, resP: w.reserve, ammoS: 12, resS: 48, gren: 2, knifeCd: 0, reloadT: 0, fireCd: 0, spray: 0, shots: 0,
    trig: false, ads: false, alive: true, seed: 1234, lock: false, smoke: 0, flash: 0, frz: false,
  };
}

function input(over: Partial<SimInput> = {}): SimInput {
  return { mf: 0, mr: 0, yaw: 0, pitch: 0, fire: false, jump: false, crouch: false, ads: false, reload: false, sel: 0, thr: 0, ...over };
}

function run(p: SimPlayer, cmd: SimInput, steps: number): number {
  const out = newStepOut();
  let events = 0;
  for (let i = 0; i < steps; i++) {
    stepPlayer(p, cmd, DT, world, out);
    events |= out.events;
  }
  return events;
}

// Doğuş noktası testleri: maps.test.ts (tüm haritalar için)

test("koşarak duvarın içinden geçilemez", () => {
  // Kuzey çevre duvarı z = -40. Kuzeye (yaw 0) 5 saniye koş.
  const p = makePlayer(-36, -37);
  run(p, input({ mf: 100 }), 150);
  assert.ok(p.z >= -40 + PLAYER_HALF_WIDTH - 1e-3, `duvarı geçti: z=${p.z}`);
  assert.ok(p.z < -39, `duvara ulaşmadı: z=${p.z}`);
});

test("tam hıza yaklaşık 0.1-0.2 saniyede çıkılır", () => {
  const p = makePlayer(-28, 0);
  run(p, input({ mf: 100, yaw: -Math.PI / 2 }), 6);
  const speed = Math.hypot(p.vx, p.vz);
  assert.ok(speed > 4.5, `hız düşük: ${speed}`);
});

test("merdivenden asma kata çıkılır", () => {
  // Merdivenin altı x ≈ -4.3, z = -3.4; batıya (yaw π/2) yürü.
  const p = makePlayer(-3.8, -3.4);
  run(p, input({ mf: 100, yaw: Math.PI / 2 }), 90);
  assert.ok(p.y > 2.6, `asma kata çıkamadı: y=${p.y}, x=${p.x}`);
});

test("asma kattan ikinci kata çıkılır, ikinci katta yürünür", () => {
  // Asma kattaki ikinci merdivenin dibi x ≈ -10.9, z ≈ 1; kuzeye (yaw 0) yürü.
  const p = makePlayer(-10.9, 1.2, 2.7);
  run(p, input({ mf: 100 }), 39);
  assert.ok(p.y > 5.5, `ikinci kata çıkamadı: y=${p.y}, z=${p.z}`);
  // Üst katta doğuya (yaw -π/2) koş: zeminde kalmalı, düşmemeli
  run(p, input({ mf: 100, yaw: -Math.PI / 2 }), 30);
  assert.ok(p.y > 5.5 && p.x > -6, `ikinci katta yürünemedi: x=${p.x}, y=${p.y}, z=${p.z}`);
});

test("1 m'lik sandığa zıplanır, 1.8 m'liğe zıplanamaz", () => {
  // Kuzey avludaki 1.0 m'lik sandık: x 4.2..5.4, z -16.5..-15.1. Doğudan batıya yaklaş.
  const p = makePlayer(7, -15.8);
  run(p, input({ mf: 100, yaw: Math.PI / 2 }), 8);
  run(p, input({ mf: 100, yaw: Math.PI / 2, jump: true }), 1);
  run(p, input({ mf: 100, yaw: Math.PI / 2 }), 12);
  assert.ok(Math.abs(p.y - 1.0) < 0.02, `1 m sandığa çıkamadı: y=${p.y}`);
  // Aynı yerden 1.8'liğe doğru devam: zıplayarak çıkılır (0.8 m fark)
  run(p, input({ mf: 100, yaw: Math.PI / 2, jump: true }), 1);
  run(p, input({ mf: 100, yaw: Math.PI / 2 }), 30);
  assert.ok(Math.abs(p.y - 1.8) < 0.02, `1.8 m sandığa çıkamadı: y=${p.y}`);
  // Yerden doğrudan 1.8'e çıkılamaz
  const q = makePlayer(3.6, -18);
  run(q, input({ mf: 100, yaw: Math.PI, jump: true }), 1);
  run(q, input({ mf: 100, yaw: Math.PI }), 20);
  assert.ok(q.y < 1.0, `yerden 1.8 m'ye zıpladı: y=${q.y}`);
});

test("taarruz tüfeği dakikada 600 atar, şarjör biter ve değişir", () => {
  const p = makePlayer(-28, 0);
  const out = newStepOut();
  let shots = 0;
  for (let i = 0; i < 30; i++) {
    stepPlayer(p, input({ fire: true, yaw: -Math.PI / 2 }), DT, world, out);
    if (out.events & EV_FIRE) shots++;
  }
  assert.equal(shots, 10, "1 saniyede 10 atış bekleniyordu");
  assert.equal(p.ammoP, 20);
  // Şarjör değiştir
  let ev = run(p, input({ reload: true }), 1);
  assert.ok(ev & EV_RELOAD);
  ev = run(p, input(), Math.ceil(WEAPONS[0].reloadTime / DT) + 1);
  assert.ok(ev & EV_RELOAD_DONE);
  assert.equal(p.ammoP, 30);
  assert.equal(p.resP, 80);
});

test("seri atışta geri tepme birikir, bırakınca toparlanır", () => {
  const p = makePlayer(-28, 0);
  run(p, input({ fire: true }), 15);
  assert.ok(p.spray >= 4, `spray birikmedi: ${p.spray}`);
  run(p, input(), 30);
  assert.ok(p.spray < 0.01, `spray toparlanmadı: ${p.spray}`);
});

test("aynı girdiler aynı sonucu verir (determinizm)", () => {
  const seq: SimInput[] = [];
  for (let i = 0; i < 200; i++) {
    seq.push(input({
      mf: Math.round(Math.sin(i * 0.1) * 100), mr: Math.round(Math.cos(i * 0.07) * 100),
      yaw: Math.sin(i * 0.03) * 3, pitch: 0.1, fire: i % 7 < 4, jump: i % 50 === 0, crouch: i % 80 > 60,
    }));
  }
  const a = makePlayer(-28, 0), b = makePlayer(-28, 0);
  const oa = newStepOut(), ob = newStepOut();
  for (const c of seq) { stepPlayer(a, c, DT, world, oa); }
  for (const c of seq) { stepPlayer(b, c, DT, world, ob); }
  assert.deepEqual(a, b);
});

test("ışın duvara doğru mesafede çarpar", () => {
  const hit = newRayHit();
  // (−36, 1, −36)'dan kuzeye: duvar z = −40 → mesafe 4
  assert.ok(world.raycast(-36, 1, -36, 0, 0, -1, 100, hit));
  assert.ok(Math.abs(hit.t - 4) < 1e-6, `t=${hit.t}`);
  assert.equal(hit.nz, 1);
});

test("kafa ve gövde vuruşları ayırt edilir", () => {
  const out = { t: 0, part: HitPart.None as HitPart };
  // Hedef (0,0,-10) ayakta. Göz hizasından (y≈1.63) düz ileri: kafa
  assert.ok(rayPlayer(0, 1.63, 0, 0, 0, -1, 0, 0, -10, 0, 100, out));
  assert.equal(out.part, HitPart.Head);
  // Göğüs hizası: gövde
  assert.ok(rayPlayer(0, 1.2, 0, 0, 0, -1, 0, 0, -10, 0, 100, out));
  assert.equal(out.part, HitPart.Body);
  // Diz hizası: bacak
  assert.ok(rayPlayer(0, 0.5, 0, 0, 0, -1, 0, 0, -10, 0, 100, out));
  assert.equal(out.part, HitPart.Legs);
  // Yanından ıska
  assert.equal(rayPlayer(0.8, 1.2, 0, 0, 0, -1, 0, 0, -10, 0, 100, out), false);
  // Eğilmiş hedefte eski kafa hizası ıska
  assert.equal(rayPlayer(0, 1.63, 0, 0, 0, -1, 0, 0, -10, 1, 100, out), false);
});

test("hasar: tüfekle gövdeye 6, kafaya 2 mermi; uzakta azalır", () => {
  const rifle = WEAPONS[0];
  const body = computeDamage(rifle, HitPart.Body, 10);
  const head = computeDamage(rifle, HitPart.Head, 10);
  assert.equal(Math.ceil(100 / body), 6);
  assert.equal(Math.ceil(100 / head), 2);
  assert.ok(computeDamage(rifle, HitPart.Body, 140) < body);
});
