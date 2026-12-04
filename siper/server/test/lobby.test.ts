/**
 * Lobi testleri: 10 sunuculu liste, dolu sunucu, özel oda kodu, boşalınca kapanma.
 */
import { after, afterEach, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import { boot, type ColyseusTestServer } from "@colyseus/testing";
import { matchMaker } from "colyseus";
import appConfig from "../src/app.config.ts";
import { MatchState } from "@siper/shared/schema";
import { MAX_PLAYERS, normalizeCode, type ServerListEntry } from "@siper/shared/servers";

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

describe("Lobi", () => {
  let colyseus: ColyseusTestServer<typeof appConfig>;

  before(async () => { colyseus = await boot(appConfig, 2571); });
  after(async () => { await colyseus.shutdown(); });
  afterEach(async () => { await colyseus.cleanup(); });

  it("sunucu listesi her zaman 10 satır, oyuncu sayısı doğru", async () => {
    const empty = (await colyseus.http.get("/api/servers")).data as ServerListEntry[];
    assert.equal(empty.length, 10);
    assert.ok(empty.every((s) => s.players === 0 && s.max === MAX_PLAYERS));

    const a = await colyseus.sdk.joinOrCreate("match", { serverId: 3, name: "A" }, MatchState);
    const b = await colyseus.sdk.joinOrCreate("match", { serverId: 3, name: "B" }, MatchState);
    assert.equal(a.roomId, b.roomId, "aynı numara aynı odaya düşmeli");
    await sleep(100);
    const list = (await colyseus.http.get("/api/servers")).data as ServerListEntry[];
    assert.equal(list.find((s) => s.id === 3)!.players, 2);
    assert.equal(list.find((s) => s.id === 4)!.players, 0);
    assert.equal(a.state.serverName, "Kapadokya");
    await a.leave(); await b.leave();
  });

  it("geçersiz sunucu numarası reddedilir", async () => {
    await assert.rejects(colyseus.sdk.joinOrCreate("match", { serverId: 99 }, MatchState));
  });

  it("dolu sunucuya 13. oyuncu giremez (ikinci oda açılmaz)", async () => {
    const rooms = [];
    for (let i = 0; i < MAX_PLAYERS; i++) rooms.push(await colyseus.sdk.joinOrCreate("match", { serverId: 5, name: `P${i}` }, MatchState));
    await assert.rejects(colyseus.sdk.joinOrCreate("match", { serverId: 5, name: "Fazla" }, MatchState));
    const running = (await matchMaker.query({ name: "match" })).filter((r) => (r.metadata as { serverId: number }).serverId === 5);
    assert.equal(running.length, 1);
    for (const r of rooms) await r.leave();
  });

  it("özel oda: kod üretilir, kodla bulunur, arkadaş katılır", async () => {
    const host = await colyseus.sdk.create("private", { name: "Kurucu" }, MatchState);
    await sleep(100);
    const code = host.state.code;
    assert.equal(normalizeCode(code), code, `kod geçersiz: "${code}"`);
    // Özel oda açık listede görünmez
    const list = (await colyseus.http.get("/api/servers")).data as ServerListEntry[];
    assert.ok(list.every((s) => s.players === 0));
    // Küçük harf ve boşlukla yazılsa da bulunur
    const found = (await colyseus.http.get(`/api/private/${code.toLowerCase()}`)).data as { roomId: string };
    assert.equal(found.roomId, host.roomId);
    const friend = await colyseus.sdk.joinById(found.roomId, { name: "Arkadaş" }, MatchState);
    await sleep(100);
    assert.equal(host.state.players.size, 2);
    // Hızlı oyun özel odaya düşmez
    const pub = await colyseus.sdk.joinOrCreate("match", { serverId: 1, name: "Yabancı" }, MatchState);
    assert.notEqual(pub.roomId, host.roomId);
    await host.leave(); await friend.leave(); await pub.leave();
  });

  it("yanlış kod 404 döner", async () => {
    await assert.rejects(colyseus.http.get("/api/private/ZZZZZ"), (e: { statusCode?: number }) => e.statusCode === 404);
    await assert.rejects(colyseus.http.get("/api/private/ab"), (e: { statusCode?: number }) => e.statusCode === 400);
  });

  it("son oyuncu çıkınca oda kapanır (sıfırlanır)", async () => {
    const a = await colyseus.sdk.joinOrCreate("match", { serverId: 7, name: "A" }, MatchState);
    const firstId = a.roomId;
    await a.leave(true);
    await sleep(300);
    const running = (await matchMaker.query({ name: "match" })).filter((r) => (r.metadata as { serverId: number }).serverId === 7);
    assert.equal(running.length, 0, "boş oda kapanmadı");
    const b = await colyseus.sdk.joinOrCreate("match", { serverId: 7, name: "B" }, MatchState);
    assert.notEqual(b.roomId, firstId, "yeni ve temiz oda açılmalı");
    await sleep(100);
    assert.equal(b.state.players.size, 1);
    await b.leave();
  });
});
