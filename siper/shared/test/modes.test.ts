import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { balanceTeam, GUN_LADDER, gunLevelWeapon, modeRules, teamWinner, validMode } from "../src/modes.ts";
import { KNIFE_ID } from "../src/weapons.ts";
import { PUBLIC_SERVERS } from "../src/servers.ts";

describe("oyun modları", () => {
  it("geçersiz mod Herkes Tek olur; kurallar doğru", () => {
    assert.equal(validMode("abc"), "ffa");
    assert.equal(modeRules("tdm").teams, true);
    assert.equal(modeRules("gungame").lockWeapon, true);
    assert.equal(modeRules("gungame").fixedKills, GUN_LADDER.length);
    assert.equal(modeRules("knife").grenades, false);
  });
  it("Silah Oyunu bıçakla biter, sıranın dışı son silah", () => {
    assert.equal(GUN_LADDER.at(-1), KNIFE_ID);
    assert.equal(gunLevelWeapon(0), GUN_LADDER[0]);
    assert.equal(gunLevelWeapon(99), KNIFE_ID);
  });
  it("takım dengeleme ve kazanan", () => {
    assert.equal(balanceTeam(0, 0), 1);
    assert.equal(balanceTeam(3, 2), 2);
    assert.equal(balanceTeam(2, 3), 1);
    assert.equal(teamWinner(10, 7), "team:1");
    assert.equal(teamWinner(7, 10), "team:2");
    assert.equal(teamWinner(5, 5), "team:0");
  });
  it("açık sunucularda her mod var", () => {
    const modes = new Set(PUBLIC_SERVERS.map((s) => s.mode));
    for (const m of ["ffa", "tdm", "gungame", "knife"]) assert.ok(modes.has(m as never), m);
  });
});
