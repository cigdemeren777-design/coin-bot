/**
 * Bomba modu testleri (sunucu): raunt akışı, bombayı kurma ve imha, patlama,
 * eleme, taşıyan ölünce bombanın düşmesi, devre arası ve maç sonu.
 * Zamanlayıcılar beklenmez: raunt yöneticisinin adımı elle, büyük adımlarla çağrılır.
 */
import { after, afterEach, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import { boot, type ColyseusTestServer } from "@colyseus/testing";
import { matchMaker } from "colyseus";
import appConfig from "../src/app.config.ts";
import { MatchState } from "@siper/shared/schema";
import { getMap } from "@siper/shared/maps/index";
import { TEAM_BLUE, TEAM_RED } from "@siper/shared/modes";
import {
  BOMB_CARRIED, BOMB_DROPPED, BOMB_PLANTED, HALF_ROUND, ROUNDS_TO_WIN, RP_END, RP_FREEZE, RP_LIVE, RP_PLANTED,
  WHY_BOOM, WHY_DEFUSED, WHY_ELIM,
} from "@siper/shared/bomb";

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

describe("Bomba modu", () => {
  let colyseus: ColyseusTestServer<typeof appConfig>;

  before(async () => { colyseus = await boot(appConfig, 2578); });
  after(async () => { await colyseus.shutdown(); });
  afterEach(async () => { await colyseus.cleanup(); });

  /** İki kişilik bomba odası: A mavi (savunma), B kırmızı (saldırı, bomba onda). */
  async function setup() {
    const a = await colyseus.sdk.create("private", { name: "A", mode: "bomb", map: "depo" }, MatchState);
    const b = await colyseus.sdk.joinById(a.roomId, { name: "B" }, MatchState);
    await sleep(100);
    const room = matchMaker.getLocalRoomById(a.roomId) as any;
    const pa = room.state.players.get(a.sessionId), pb = room.state.players.get(b.sessionId);
    // Oyuncular gerçek girdi göndermiyor: "kullan" düğmesi testte elle ayarlanır
    const use = new Map<string, boolean>();
    const step = (dt = 0.25, n = 1) => { for (let i = 0; i < n; i++) room.bombR.step(dt, use); };
    /** Beklemeyi bitir: raunt başlasın. */
    const goLive = () => { room.state.phaseEndsAt = 0; step(); };
    /** Oyuncuyu bir noktaya koy (yerde, duran). */
    const put = (p: any, x: number, z: number) => { p.x = x; p.y = 0; p.z = z; p.vx = 0; p.vz = 0; p.grounded = true; };
    return { a, b, room, pa, pb, use, step, goLive, put };
  }

  it("raunt başı: takımlar, bekleme, bomba saldırana; bekleme bitince oyun başlar", async () => {
    const { room, pa, pb, b, goLive } = await setup();
    assert.equal(pa.team, TEAM_BLUE);
    assert.equal(pb.team, TEAM_RED);
    assert.equal(room.state.round, 1);
    assert.equal(room.state.atk, TEAM_RED);
    assert.equal(room.state.rphase, RP_FREEZE);
    assert.equal(pa.frz, true);
    assert.equal(room.state.bomb, BOMB_CARRIED);
    assert.equal(room.state.carrier, b.sessionId);
    // Saldıran "2" tarafında doğar (savunma tarafından uzak)
    assert.ok(pb.z > 0 && pa.z < 0, `doğuşlar: savunma z=${pa.z}, saldırı z=${pb.z}`);
    goLive();
    assert.equal(room.state.rphase, RP_LIVE);
    assert.equal(pa.frz, false);
  });

  it("bomba noktada kurulur, savunma imha eder: savunma kazanır", async () => {
    const { room, pa, pb, a, b, use, step, goLive, put } = await setup();
    goLive();
    const site = getMap("depo").bombSites![0];
    // Nokta dışında kurulmaz
    put(pb, 0, 10);
    use.set(b.sessionId, true);
    step(0.25, 20);
    assert.equal(room.state.bomb, BOMB_CARRIED);
    // Noktada: önce ilerleme, sonra kurulur
    put(pb, site.x, site.z);
    step(0.25, 4);
    assert.equal(pb.act, 1);
    assert.ok(pb.actT > 0 && pb.actT < 1);
    step(0.25, 10);
    assert.equal(room.state.bomb, BOMB_PLANTED);
    assert.equal(room.state.rphase, RP_PLANTED);
    assert.equal(room.state.bSite, 0);
    // Saldıran ölse de raunt sürer (bomba kurulu)
    pb.protUntil = 0;
    room.damage(b.sessionId, 500, a.sessionId, 0, false, 0, 0, room.now());
    assert.equal(room.state.rphase, RP_PLANTED);
    // Savunan bombanın yanında basılı tutar: hareket edince ilerleme sıfırlanır
    put(pa, site.x + 0.5, site.z);
    use.set(a.sessionId, true);
    step(0.25, 8);
    assert.ok(pa.actT > 0.3);
    pa.vx = 3;
    step(0.25);
    assert.equal(pa.actT, 0);
    pa.vx = 0;
    step(0.25, 22);
    assert.equal(room.state.rphase, RP_END);
    assert.equal(room.state.rWin, TEAM_BLUE);
    assert.equal(room.state.rWhy, WHY_DEFUSED);
    assert.equal(room.state.score1, 1);
  });

  it("kurulu bomba patlar: saldırı kazanır, yakındaki savunan ölür", async () => {
    const { room, pa, pb, b, use, step, goLive, put } = await setup();
    goLive();
    const site = getMap("depo").bombSites![1];
    put(pb, site.x, site.z);
    use.set(b.sessionId, true);
    step(0.25, 14);
    assert.equal(room.state.bomb, BOMB_PLANTED);
    put(pa, site.x + 3, site.z);
    pa.protUntil = 0;
    room.state.phaseEndsAt = 0;
    step();
    assert.equal(room.state.rWin, TEAM_RED);
    assert.equal(room.state.rWhy, WHY_BOOM);
    assert.equal(pa.alive, false);
    assert.equal(room.state.score2, 1);
  });

  it("taşıyan ölünce bomba düşer, takım arkadaşı alır; saldırı elenince savunma kazanır", async () => {
    const a = await colyseus.sdk.create("private", { name: "A", mode: "bomb", map: "depo" }, MatchState);
    const b = await colyseus.sdk.joinById(a.roomId, { name: "B" }, MatchState);
    const c = await colyseus.sdk.joinById(a.roomId, { name: "C" }, MatchState);
    const d = await colyseus.sdk.joinById(a.roomId, { name: "D" }, MatchState);
    await sleep(100);
    const room = matchMaker.getLocalRoomById(a.roomId) as any;
    const use = new Map<string, boolean>();
    room.state.phaseEndsAt = 0;
    room.bombR.step(0.25, use);
    const reds = [b, d].map((x) => x.sessionId);
    const carrier = room.state.carrier as string;
    assert.ok(reds.includes(carrier));
    const other = reds.find((s) => s !== carrier)!;
    const pc = room.state.players.get(carrier), po = room.state.players.get(other);
    for (const [, p] of room.state.players) p.protUntil = 0;
    room.damage(carrier, 500, a.sessionId, 0, false, 0, 0, room.now());
    assert.equal(room.state.bomb, BOMB_DROPPED);
    // Arkadaşı bombanın üstüne yürür ve alır
    po.x = pc.x; po.y = pc.y; po.z = pc.z;
    room.bombR.step(0.05, use);
    assert.equal(room.state.bomb, BOMB_CARRIED);
    assert.equal(room.state.carrier, other);
    room.damage(other, 500, c.sessionId, 0, false, 0, 0, room.now());
    assert.equal(room.state.rphase, RP_END);
    assert.equal(room.state.rWin, TEAM_BLUE);
    assert.equal(room.state.rWhy, WHY_ELIM);
    // Raunt sonunda ölüler yeniden doğar, yeni raunt başlar
    room.state.phaseEndsAt = 0;
    room.bombR.step(0.05, use);
    assert.equal(room.state.round, 2);
    assert.equal(pc.alive, true);
  });

  it("devre arasında taraflar değişir, 5 raunt alan maçı kazanır", async () => {
    const { room, pa, a, b, goLive, step } = await setup();
    const pb = room.state.players.get(b.sessionId);
    // Her rauntta kırmızı (B) ölür: ilk yarı savunma (mavi), ikinci yarı da mavi kazanır
    for (let r = 1; r <= ROUNDS_TO_WIN; r++) {
      assert.equal(room.state.round, r);
      assert.equal(room.state.atk, r <= HALF_ROUND ? TEAM_RED : TEAM_BLUE, `raunt ${r} saldıran`);
      goLive();
      pb.protUntil = 0;
      room.damage(b.sessionId, 500, a.sessionId, 0, false, 0, 0, room.now());
      assert.equal(room.state.rWin, TEAM_BLUE);
      room.state.phaseEndsAt = 0;
      step(0.05);
    }
    assert.equal(room.state.score1, ROUNDS_TO_WIN);
    assert.equal(room.state.phase, 1);
    assert.equal(room.state.winner, "team:1");
    void pa;
  });
});
