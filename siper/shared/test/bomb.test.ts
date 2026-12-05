/** Bomba modu kuralları: raunt sonucu, taraflar, bomba noktaları. */
import { test } from "node:test";
import assert from "node:assert/strict";
import {
  attackTeam, BOMB_CARRIED, BOMB_DEFUSED, BOMB_PLANTED, bombDamage, HALF_ROUND, roundResult, siteAt, spawnSide,
  WHY_BOOM, WHY_DEFUSED, WHY_ELIM, WHY_TIME,
} from "../src/bomb.ts";
import { MAP_IDS, getMap } from "../src/maps/index.ts";
import { CollisionWorld, newRayHit } from "../src/physics.ts";
import { TEAM_BLUE, TEAM_RED } from "../src/modes.ts";

const base = { atkPlayers: 2, atkAlive: 2, defPlayers: 2, defAlive: 2, bomb: BOMB_CARRIED, timeUp: false, boomDue: false };

test("raunt sonucu: eleme, süre, patlama, imha", () => {
  assert.equal(roundResult(base), null);
  assert.deepEqual(roundResult({ ...base, defAlive: 0 }), { win: "atk", why: WHY_ELIM });
  assert.deepEqual(roundResult({ ...base, atkAlive: 0 }), { win: "def", why: WHY_ELIM });
  assert.deepEqual(roundResult({ ...base, timeUp: true }), { win: "def", why: WHY_TIME });
  // Bomba kuruluysa: saldırıda kimse kalmasa da raunt sürer (imha gerekir), süre bitişi sayılmaz
  assert.equal(roundResult({ ...base, bomb: BOMB_PLANTED, atkAlive: 0 }), null);
  assert.equal(roundResult({ ...base, bomb: BOMB_PLANTED, timeUp: true }), null);
  assert.deepEqual(roundResult({ ...base, bomb: BOMB_PLANTED, boomDue: true }), { win: "atk", why: WHY_BOOM });
  assert.deepEqual(roundResult({ ...base, bomb: BOMB_DEFUSED, atkAlive: 0 }), { win: "def", why: WHY_DEFUSED });
  // Takımda hiç oyuncu yoksa "hepsi öldü" sayılmaz (tek başına deneme)
  assert.equal(roundResult({ ...base, defPlayers: 0, defAlive: 0 }), null);
});

test("taraflar: ilk yarı kırmızı saldırır, devre arasından sonra mavi; doğuş tarafı role göre", () => {
  assert.equal(attackTeam(1), TEAM_RED);
  assert.equal(attackTeam(HALF_ROUND), TEAM_RED);
  assert.equal(attackTeam(HALF_ROUND + 1), TEAM_BLUE);
  assert.equal(spawnSide(TEAM_RED, TEAM_RED), 2);
  assert.equal(spawnSide(TEAM_BLUE, TEAM_RED), 1);
  assert.equal(spawnSide(TEAM_BLUE, TEAM_BLUE), 2);
});

test("patlama hasarı merkezde öldürür, uzakta biter", () => {
  assert.ok(bombDamage(0) >= 200);
  assert.ok(bombDamage(8) > 0 && bombDamage(8) < bombDamage(2));
  assert.equal(bombDamage(30), 0);
});

test("her haritada A ve B noktası var, merkezleri açık zeminde, savunma doğuşlarına daha yakın", () => {
  const hit = newRayHit();
  for (const id of MAP_IDS) {
    const m = getMap(id);
    const w = new CollisionWorld(m);
    assert.equal(m.bombSites?.length, 2, id);
    for (const [i, s] of m.bombSites!.entries()) {
      assert.equal(siteAt(m, s.x, s.y, s.z), i, `${id} ${i}`);
      // Merkez bir kutunun içinde değil; altında zemin var
      assert.equal(w.overlaps(s.x - 0.3, s.y + 0.1, s.z - 0.3, s.x + 0.3, s.y + 1.7, s.z + 0.3), false, `${id} ${i} engelin içinde`);
      assert.ok(w.raycast(s.x, s.y + 1, s.z, 0, -1, 0, 1.6, hit), `${id} ${i} zemin yok`);
      const near = (team: number) => Math.min(...m.spawns.filter((p) => p.team === team).map((p) => Math.hypot(p.x - s.x, p.z - s.z)));
      assert.ok(near(1) < near(2), `${id} ${i}: savunma tarafına yakın olmalı`);
    }
    assert.equal(siteAt(m, 999, 0, 999), -1);
  }
});
