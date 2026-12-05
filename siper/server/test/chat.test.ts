/**
 * Hızlı sohbet ve sesli konuşma sinyal testleri: hazır mesaj herkese gider,
 * geçersiz/çok sık olanlar gitmez; ses bağlantı mesajları yalnız hedefe ve
 * yalnız sesli konuşmadakiler arasında iletilir.
 */
import { after, afterEach, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import { boot, type ColyseusTestServer } from "@colyseus/testing";
import appConfig from "../src/app.config.ts";
import { MatchState } from "@siper/shared/schema";
import { MSG } from "@siper/shared/messages";

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

describe("Hızlı sohbet ve sesli konuşma", () => {
  let colyseus: ColyseusTestServer<typeof appConfig>;

  before(async () => { colyseus = await boot(appConfig, 2575); });
  after(async () => { await colyseus.shutdown(); });
  afterEach(async () => { await colyseus.cleanup(); });

  it("hazır mesaj herkese gider; geçersiz ve çok sık olan gitmez", async () => {
    const a = await colyseus.sdk.create("private", { name: "A" }, MatchState);
    const b = await colyseus.sdk.joinById(a.roomId, { name: "B" }, MatchState);
    const got: Array<{ s: string; i: number }> = [];
    b.onMessage(MSG.chat, (m) => got.push(m));
    a.send(MSG.chat, { i: 2 });
    a.send(MSG.chat, { i: 3 });   // bekleme süresi dolmadan: gitmez
    a.send(MSG.chat, { i: 99 });  // geçersiz
    await sleep(200);
    assert.deepEqual(got, [{ s: a.sessionId, i: 2 }]);
  });

  it("katılana ses sunucuları gelir; bağlantı mesajı yalnız sesli konuşmadakiler arasında iletilir", async () => {
    let ice: { servers: Array<{ urls: unknown }> } | null = null;
    const a = await colyseus.sdk.create("private", { name: "A" }, MatchState);
    a.onMessage(MSG.iceCfg, (m) => { ice = m; });
    const b = await colyseus.sdk.joinById(a.roomId, { name: "B" }, MatchState);
    b.onMessage(MSG.iceCfg, () => {});
    await sleep(150);
    const got = ice as { servers: Array<{ urls: unknown }> } | null;
    assert.ok(got && got.servers.length >= 1, "STUN listesi gelmedi");

    const toB: unknown[] = [];
    const lists: string[][] = [];
    const joined: Array<{ s: string; on: boolean }> = [];
    b.onMessage(MSG.rtc, (m) => toB.push(m));
    let listIce: unknown[] = [];
    b.onMessage(MSG.voiceList, (m) => { lists.push(m.list); listIce = m.ice; });
    a.onMessage(MSG.voiceList, (m) => lists.push(m.list));
    a.onMessage(MSG.voice, (m) => joined.push(m));
    b.onMessage(MSG.voice, () => {});
    // B sesli konuşmada değilken ona mesaj gitmez
    a.send(MSG.voice, { on: true });
    await sleep(100);
    a.send(MSG.rtc, { to: b.sessionId, d: { sdp: "x" } });
    await sleep(100);
    assert.equal(toB.length, 0);
    b.send(MSG.voice, { on: true });
    await sleep(100);
    assert.deepEqual(lists.at(-1), [a.sessionId], "B'ye ses listesi gelmedi");
    assert.ok(Array.isArray(listIce) && listIce.length >= 1, "ses listesiyle STUN/TURN gelmedi");
    assert.deepEqual(joined, [{ s: b.sessionId, on: true }], "A, B'nin katıldığını duymadı");
    a.send(MSG.rtc, { to: b.sessionId, d: { sdp: "teklif" } });
    a.send(MSG.rtc, { to: b.sessionId, d: { sdp: "x".repeat(20000) } }); // çok büyük: gitmez
    await sleep(150);
    assert.deepEqual(toB, [{ from: a.sessionId, d: { sdp: "teklif" } }]);
  });
});
