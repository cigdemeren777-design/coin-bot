/** İlerleme sistemi: seviye eğrisi, XP, günlük görevler, kaplamalar, bozuk kayıt. */
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  applyEvent, CAMOS, camoUnlocked, dailyMissions, levelOf, MAX_LEVEL, MISSIONS, newProgress, rollDay, sanitize, XP, xpToNext,
} from "../src/progress.ts";
import { CAMO_COUNT, packLook, unpackLook, validLook } from "../src/look.ts";
import { GRENADE_ID } from "../src/weapons.ts";

test("seviye eğrisi: 0 XP seviye 1, eşikte bir üst seviye, tavan 50", () => {
  assert.deepEqual(levelOf(0), { level: 1, into: 0, need: xpToNext(1) });
  assert.equal(levelOf(xpToNext(1) - 1).level, 1);
  assert.equal(levelOf(xpToNext(1)).level, 2);
  assert.equal(levelOf(1e9).level, MAX_LEVEL);
  assert.equal(levelOf(1e9).need, 0);
});

test("kafadan bıçaksız öldürme: öldürme + kafadan XP, istatistik artar", () => {
  const p = newProgress("2026-12-05");
  p.missions = []; // görev ödülü karışmasın
  const r = applyEvent(p, { t: "kill", w: 0, head: true, back: false, streak: 1 });
  assert.equal(r.xp, XP.kill + XP.headshot);
  assert.equal(p.stats.kills, 1);
  assert.equal(p.stats.headshots, 1);
  assert.equal(p.stats.byWeapon[0], 1);
});

test("bomba ve bıçak öldürmeleri ayrı sayılır; ölüm XP vermez", () => {
  const p = newProgress("2026-12-05");
  p.missions = [];
  assert.equal(applyEvent(p, { t: "kill", w: GRENADE_ID, head: false, back: false, streak: 1 }).xp, XP.kill + XP.grenade);
  assert.equal(applyEvent(p, { t: "kill", w: 0, head: false, back: true, streak: 2 }).xp, XP.kill + XP.knife);
  assert.equal(applyEvent(p, { t: "death" }).xp, 0);
  assert.equal(p.stats.grenadeKills, 1);
  assert.equal(p.stats.knifeKills, 1);
  assert.equal(p.stats.deaths, 1);
});

test("günlük görevler: aynı gün aynı 3 görev, farklı görevler, gün değişince yenilenir", () => {
  const a = dailyMissions("2026-12-05").map((m) => m.id);
  assert.deepEqual(a, dailyMissions("2026-12-05").map((m) => m.id));
  assert.equal(new Set(a).size, 3);
  // Bir ay boyunca her görev en az bir kez çıkmalı (seçim tek tipe takılmasın)
  const seen = new Set<string>();
  for (let d = 1; d <= 31; d++) for (const m of dailyMissions(`2026-01-${String(d).padStart(2, "0")}`)) seen.add(m.id);
  assert.ok(seen.size >= MISSIONS.length - 2, `yalnız ${seen.size} çeşit görev çıktı`);
  const p = newProgress("2026-12-05");
  p.missions[0].n = 1;
  rollDay(p, "2026-12-06");
  assert.equal(p.day, "2026-12-06");
  assert.ok(p.missions.every((m) => m.n === 0 && !m.done));
});

test("görev tamamlanınca bir kez ödül verilir ve sayılır", () => {
  const p = newProgress("2026-12-05");
  p.missions = [{ id: "win", n: 0, done: false }];
  const r = applyEvent(p, { t: "match", won: true, medals: 0 });
  assert.deepEqual(r.missions, ["win"]);
  assert.equal(p.missionsDone, 1);
  const win = MISSIONS.find((m) => m.id === "win")!;
  assert.equal(r.xp, XP.match + XP.win + win.xp);
  const r2 = applyEvent(p, { t: "match", won: true, medals: 2 });
  assert.deepEqual(r2.missions, []);
  assert.equal(r2.xp, XP.match + XP.win + XP.medal * 2);
});

test("seviye atlayınca o seviyenin kaplaması açılır", () => {
  const p = newProgress("2026-12-05");
  p.missions = [];
  // Seviye 3'ün hemen altına getir
  p.xp = xpToNext(1) + xpToNext(2) - 50;
  const r = applyEvent(p, { t: "kill", w: 0, head: false, back: false, streak: 1 });
  assert.equal(r.levelUp, 3);
  assert.deepEqual(r.camos, [CAMOS.findIndex((c) => c.key === "woodland")]);
  assert.ok(!camoUnlocked(CAMOS.findIndex((c) => c.key === "crimson"), 40, 9), "kızıl 10 görev ister");
  assert.ok(camoUnlocked(0, 1, 0), "standart hep açık");
});

test("bozuk/eski kayıt düzeltilir", () => {
  const p = sanitize({ xp: -5, stats: { kills: "çok", deaths: 3, byWeapon: [1, null] }, day: "2026-12-04", missions: [{ id: "x", n: 99 }] }, "2026-12-05");
  assert.equal(p.xp, 0);
  assert.equal(p.stats.kills, 0);
  assert.equal(p.stats.deaths, 3);
  assert.deepEqual(p.stats.byWeapon, [1, 0, 0, 0, 0, 0]);
  assert.equal(p.day, "2026-12-05");
  assert.ok(p.missions.every((m) => m.n === 0));
  assert.equal(sanitize(null, "2026-12-05").xp, 0);
});

test("görünüm: kaplama üst bitlerde, forma/ten bozulmaz; eski istemci kaplamasız", () => {
  assert.equal(CAMOS.length, CAMO_COUNT);
  const v = packLook({ shirt: 7, skin: 2, camo: 7 });
  assert.ok(v <= 255);
  assert.deepEqual(unpackLook(v), { shirt: 7, skin: 2, camo: 7 });
  assert.deepEqual(unpackLook(packLook({ shirt: 3, skin: 1 })), { shirt: 3, skin: 1, camo: 0 });
  assert.ok(validLook({ shirt: 1, skin: 0 }));
  assert.ok(!validLook({ shirt: 1, skin: 0, camo: 8 }));
});
