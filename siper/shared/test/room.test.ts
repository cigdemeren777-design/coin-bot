/** Oda ayarı doğrulama ve madalya hesabı testleri. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { cleanRoomSettings } from "../src/servers.ts";
import { computeMedals, type MatchStats } from "../src/medals.ts";
import { mapVariant, getMap } from "../src/maps/index.ts";

test("oda ayarları doğrulanır", () => {
  const maps = ["depo", "sehir", "col"];
  assert.deepEqual(cleanRoomSettings({ map: "sehir", time: 15, kills: 50, max: 4, night: true, password: "  abc  ", weather: 2, mode: "gungame" }, maps),
    { map: "sehir", time: 15, kills: 50, max: 4, night: true, password: "abc", weather: 2, mode: "gungame" });
  assert.deepEqual(cleanRoomSettings({ map: "x", time: 3, kills: 1, max: 99, night: 1 as unknown as boolean, password: 5 as unknown as string, weather: 9, mode: "x" }, maps),
    { map: "depo", time: 10, kills: 30, max: 12, night: false, password: "", weather: 0, mode: "ffa" });
  assert.equal(cleanRoomSettings({ password: "a".repeat(40) }, maps).password.length, 16);
});

const st = (sid: string, o: Partial<MatchStats>): MatchStats => ({ sid, name: sid, kills: 0, deaths: 0, headshots: 0, bestStreak: 0, grenadeKills: 0, knifeKills: 0, damage: 0, ...o });

test("madalyalar en iyiye verilir, eşik altı verilmez", () => {
  const m = computeMedals([
    st("a", { kills: 10, deaths: 5, headshots: 1, bestStreak: 4, damage: 900 }),
    st("b", { kills: 6, deaths: 1, headshots: 3, knifeKills: 2, damage: 950 }),
    st("c", { kills: 0, deaths: 0 }),
  ]);
  const get = (id: string) => m.find((x) => x.id === id);
  assert.equal(get("mvp")?.sid, "a");
  assert.equal(get("sharp")?.sid, "b");
  assert.equal(get("streak")?.sid, "a");
  assert.equal(get("blade")?.sid, "b");
  assert.equal(get("damage")?.sid, "b");
  assert.equal(get("survivor")?.sid, "b", "öldürmesi olmayan c hayatta kalan sayılmaz");
  assert.equal(get("bomber"), undefined);
});

test("gece haritası: aynı kutular, karanlık tema", () => {
  const n = mapVariant("depo", true);
  assert.equal(n.boxes, getMap("depo").boxes);
  assert.ok(n.theme.sunIntensity < getMap("depo").theme.sunIntensity);
  assert.equal(mapVariant("depo", false), getMap("depo"));
});
