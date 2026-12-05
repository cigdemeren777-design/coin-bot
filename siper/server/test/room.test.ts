/**
 * Özel oda ayarları testleri: süre/hedef/kişi/gece, şifre, oda sahibi,
 * oyuncu atma, rövanş ve madalyalar.
 */
import { after, afterEach, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import { boot, type ColyseusTestServer } from "@colyseus/testing";
import { matchMaker } from "colyseus";
import appConfig from "../src/app.config.ts";
import { MatchState } from "@siper/shared/schema";
import { MSG } from "@siper/shared/messages";
import type { Medal } from "@siper/shared/medals";
import { KICK_CODE } from "../src/rooms/MatchRoom.ts";

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

describe("Özel oda ayarları", () => {
  let colyseus: ColyseusTestServer<typeof appConfig>;

  before(async () => { colyseus = await boot(appConfig, 2573); });
  after(async () => { await colyseus.shutdown(); });
  afterEach(async () => { await colyseus.cleanup(); });

  it("süre, öldürme hedefi, kişi sınırı ve gece uygulanır; geçersizler varsayılana döner", async () => {
    const a = await colyseus.sdk.create("private", { name: "A", map: "col", time: 5, kills: 20, max: 2, night: true }, MatchState);
    await sleep(100);
    assert.equal(a.state.mapId, "col");
    assert.equal(a.state.killLimit, 20);
    assert.equal(a.state.night, true);
    const left = a.state.phaseEndsAt - (matchMaker.getLocalRoomById(a.roomId) as any).clock.elapsedTime;
    assert.ok(left > 4.5 * 60000 && left <= 5 * 60000, `süre 5 dk değil: ${left}`);
    // 2 kişilik: üçüncü giremez
    await colyseus.sdk.joinById(a.roomId, { name: "B" }, MatchState);
    await assert.rejects(colyseus.sdk.joinById(a.roomId, { name: "C" }, MatchState));
    const b = await colyseus.sdk.create("private", { name: "X", time: 7, kills: 999, max: 50, night: "evet" }, MatchState);
    await sleep(100);
    assert.equal(b.state.killLimit, 30);
    assert.equal(b.state.night, false);
    assert.equal((matchMaker.getLocalRoomById(b.roomId) as any).maxClients, 12);
  });

  it("şifreli oda: şifresiz/yanlış şifreyle girilemez, doğru şifreyle girilir", async () => {
    const host = await colyseus.sdk.create("private", { name: "Kurucu", password: "gizli1" }, MatchState);
    await sleep(100);
    assert.equal(host.state.locked, true);
    const info = (await colyseus.http.get(`/api/private/${host.state.code}`)).data as { locked: boolean };
    assert.equal(info.locked, true);
    await assert.rejects(colyseus.sdk.joinById(host.roomId, { name: "Yabancı" }, MatchState));
    await assert.rejects(colyseus.sdk.joinById(host.roomId, { name: "Yabancı", password: "yanlis" }, MatchState));
    const friend = await colyseus.sdk.joinById(host.roomId, { name: "Arkadaş", password: "gizli1" }, MatchState);
    assert.ok(friend.sessionId);
  });

  it("oda sahibi oyuncu atar; başkası atamaz; sahip çıkınca sahiplik geçer", async () => {
    const host = await colyseus.sdk.create("private", { name: "Sahip" }, MatchState);
    const b = await colyseus.sdk.joinById(host.roomId, { name: "B" }, MatchState);
    const c = await colyseus.sdk.joinById(host.roomId, { name: "C" }, MatchState);
    await sleep(150);
    assert.equal(host.state.host, host.sessionId);
    // B, C'yi atamaz
    b.send(MSG.kick, { s: c.sessionId });
    await sleep(200);
    assert.equal(host.state.players.size, 3);
    // Sahip C'yi atar
    let code = 0;
    c.onLeave((cd) => { code = cd; });
    host.send(MSG.kick, { s: c.sessionId });
    await sleep(300);
    assert.equal(code, KICK_CODE);
    assert.equal(host.state.players.size, 2);
    // Sahip çıkar → B sahip olur
    await host.leave();
    await sleep(300);
    assert.equal(b.state.host, b.sessionId);
  });

  it("maç bitince madalyalar yazılır; oda sahibi rövanşı başlatır", async () => {
    const host = await colyseus.sdk.create("private", { name: "Sahip" }, MatchState);
    const b = await colyseus.sdk.joinById(host.roomId, { name: "B" }, MatchState);
    await sleep(150);
    const room = matchMaker.getLocalRoomById(host.roomId) as any;
    const ph = room.state.players.get(host.sessionId);
    ph.kills = 4;
    room.stats.get(host.sessionId).headshots = 2;
    room.stats.get(b.sessionId).grenadeKills = 1;
    room.endMatch();
    await sleep(200);
    assert.equal(host.state.phase, 1);
    const medals = JSON.parse(host.state.medals) as Medal[];
    assert.ok(medals.find((m) => m.id === "mvp" && m.name === "Sahip"), "mvp yok");
    assert.ok(medals.find((m) => m.id === "sharp" && m.value === 2), "keskin göz yok");
    assert.ok(medals.find((m) => m.id === "bomber" && m.name === "B"), "bombacı yok");
    // Özel odada otomatik yeniden başlama uzun (sahip bekler)
    assert.ok(host.state.phaseEndsAt - room.clock.elapsedTime > 30000);
    b.send(MSG.rematch); // sahip değil: işe yaramaz
    await sleep(200);
    assert.equal(host.state.phase, 1);
    host.send(MSG.rematch);
    await sleep(200);
    assert.equal(host.state.phase, 0);
    assert.equal(ph.kills, 0);
    assert.equal(host.state.medals, "");
  });
});
