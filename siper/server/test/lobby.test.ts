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
    assert.ok(empty.every((s) => s.players === 0 && s.max === (s.mode === "tdm" || s.mode === "bomb" ? 10 : MAX_PLAYERS)), "takım (ve bomba) sunucuları 10, diğerleri 12 kişilik");

    const a = await colyseus.sdk.joinOrCreate("match", { serverId: 3, name: "A" }, MatchState);
    const b = await colyseus.sdk.joinOrCreate("match", { serverId: 3, name: "B" }, MatchState);
    assert.equal(a.roomId, b.roomId, "aynı numara aynı odaya düşmeli");
    await sleep(100);
    const list = (await colyseus.http.get("/api/servers")).data as ServerListEntry[];
    assert.equal(list.find((s) => s.id === 3)!.players, 2);
    assert.equal(list.find((s) => s.id === 4)!.players, 0);
    assert.equal(a.state.serverName, "Sunucu 3");
    assert.equal(a.state.mapId, "col", "3 numaralı sunucu Çöl arenası");
    await a.leave(); await b.leave();
  });

  it("özel oda: seçilen arena kurulur, geçersiz arena Depo olur", async () => {
    const a = await colyseus.sdk.create("private", { name: "A", map: "sehir" }, MatchState);
    const b = await colyseus.sdk.create("private", { name: "B", map: "olmayan" }, MatchState);
    await sleep(100);
    assert.equal(a.state.mapId, "sehir");
    assert.equal(b.state.mapId, "depo");
    const found = (await colyseus.http.get(`/api/private/${a.state.code}`)).data as { map: string };
    assert.equal(found.map, "sehir");
    await a.leave(); await b.leave();
  });

  it("can yenilenmesi: hasar almayan oyuncunun canı yavaşça dolar", async () => {
    const c = await colyseus.sdk.joinOrCreate("match", { serverId: 2, name: "Yarali" }, MatchState);
    await sleep(100);
    const room = matchMaker.getLocalRoomById(c.roomId) as unknown as { state: MatchState };
    const p = room.state.players.get(c.sessionId)!;
    p.hp = 40;
    await sleep(1100);
    assert.ok(p.hp >= 50 && p.hp <= 56, `1 sn'de ~12 can dolmalı: ${p.hp}`);
    await c.leave();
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
