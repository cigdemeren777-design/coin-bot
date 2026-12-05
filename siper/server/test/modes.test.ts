/**
 * Oyun modu testleri: takım dağılımı, dost ateşi yok, takım skoru; Silah Oyunu'nda
 * her öldürmede silah değişir ve bıçakla maç biter; Sadece Bıçak'ta herkeste bıçak.
 */
import { after, afterEach, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import { boot, type ColyseusTestServer } from "@colyseus/testing";
import { matchMaker } from "colyseus";
import appConfig from "../src/app.config.ts";
import { MatchState } from "@siper/shared/schema";
import { GUN_LADDER } from "@siper/shared/modes";
import { KNIFE_ID, SLOT_KNIFE } from "@siper/shared/weapons";

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

describe("Oyun modları", () => {
  let colyseus: ColyseusTestServer<typeof appConfig>;

  before(async () => { colyseus = await boot(appConfig, 2576); });
  after(async () => { await colyseus.shutdown(); });
  afterEach(async () => { await colyseus.cleanup(); });

  /** Oda içi: doğuş korumasını kaldır (test hemen vurabilsin). */
  const unprotect = (room: any) => { for (const [, p] of room.state.players) p.protUntil = 0; };

  it("Takım Ölüm Maçı: takımlar dengeli, takım arkadaşına hasar yok, takım skoru", async () => {
    const a = await colyseus.sdk.create("private", { name: "A", mode: "tdm" }, MatchState);
    const b = await colyseus.sdk.joinById(a.roomId, { name: "B" }, MatchState);
    const c = await colyseus.sdk.joinById(a.roomId, { name: "C" }, MatchState);
    await sleep(100);
    const room = matchMaker.getLocalRoomById(a.roomId) as any;
    const pl = (s: string) => room.state.players.get(s);
    assert.equal(room.state.mode, "tdm");
    assert.deepEqual([pl(a.sessionId).team, pl(b.sessionId).team, pl(c.sessionId).team], [1, 2, 1]);
    unprotect(room);
    // A ve C aynı takım: hasar yok
    room.damage(c.sessionId, 50, a.sessionId, 0, false, 0, 0, room.now());
    assert.equal(pl(c.sessionId).hp, 100);
    // A, B'yi (rakip) vurur: ölür, mavi takım skoru 1
    room.damage(b.sessionId, 500, a.sessionId, 0, false, 0, 0, room.now());
    assert.equal(pl(b.sessionId).alive, false);
    assert.equal(room.state.score1, 1);
    assert.equal(room.state.score2, 0);
    // Hedefe ulaşınca mavi kazanır
    room.state.score1 = room.state.killLimit - 1;
    pl(b.sessionId).alive = true; pl(b.sessionId).hp = 100; pl(b.sessionId).protUntil = 0;
    room.damage(b.sessionId, 500, a.sessionId, 0, false, 0, 0, room.now());
    assert.equal(room.state.phase, 1);
    assert.equal(room.state.winner, "team:1");
  });

  it("Silah Oyunu: her öldürmede sıradaki silah, bıçakla zafer", async () => {
    const a = await colyseus.sdk.create("private", { name: "A", mode: "gungame" }, MatchState);
    const b = await colyseus.sdk.joinById(a.roomId, { name: "B" }, MatchState);
    await sleep(100);
    const room = matchMaker.getLocalRoomById(a.roomId) as any;
    const pa = room.state.players.get(a.sessionId), pb = room.state.players.get(b.sessionId);
    assert.equal(room.state.killLimit, GUN_LADDER.length);
    assert.equal(pa.weapon, GUN_LADDER[0]);
    assert.equal(pa.lock, true);
    assert.equal(pa.gren, 0);
    for (let lvl = 1; lvl < GUN_LADDER.length; lvl++) {
      pb.alive = true; pb.hp = 100; pb.protUntil = 0;
      room.damage(b.sessionId, 500, a.sessionId, pa.weapon, false, 0, 0, room.now());
      assert.equal(pa.weapon, GUN_LADDER[lvl], `seviye ${lvl}`);
    }
    assert.equal(pa.weapon, KNIFE_ID);
    assert.equal(pa.slot, SLOT_KNIFE);
    pb.alive = true; pb.hp = 100; pb.protUntil = 0;
    room.damage(b.sessionId, 500, a.sessionId, KNIFE_ID, false, 0, 0, room.now());
    assert.equal(room.state.phase, 1);
    assert.equal(room.state.winner, "A");
  });

  it("Sadece Bıçak: herkeste yalnız bıçak, silah değiştirilemez", async () => {
    const a = await colyseus.sdk.create("private", { name: "A", mode: "knife" }, MatchState);
    await sleep(100);
    const room = matchMaker.getLocalRoomById(a.roomId) as any;
    const pa = room.state.players.get(a.sessionId);
    assert.equal(pa.weapon, KNIFE_ID);
    assert.equal(pa.lock, true);
    assert.equal(pa.gren, 0);
  });
});
