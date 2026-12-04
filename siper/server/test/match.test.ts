/**
 * Maç odası testleri: katılma, girdiyle hareket, hileli girdinin sınırlanması,
 * atış → isabet → ölüm → yeniden doğma.
 */
import { after, afterEach, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import { boot, type ColyseusTestServer } from "@colyseus/testing";
import appConfig from "../src/app.config.ts";
import type { MatchState, PlayerInput } from "@siper/shared/schema";
import { MAX_HP, RESPAWN_SECONDS } from "@siper/shared/constants";
import { MSG, type HitConfirm, type KillFeed } from "@siper/shared/messages";

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

describe("Maç odası", () => {
  let colyseus: ColyseusTestServer<typeof appConfig>;

  before(async () => { colyseus = await boot(appConfig, 2572); });
  after(async () => { await colyseus.shutdown(); });
  afterEach(async () => { await colyseus.cleanup(); });

  it("katılan oyuncu canlı ve tam canla doğar, adı temizlenir", async () => {
    const room = await colyseus.createRoom<MatchState>("match", { serverId: 1 });
    const c = await colyseus.connectTo(room, { name: "  Ali​  " });
    const p = room.state.players.get(c.sessionId)!;
    assert.ok(p, "oyuncu oluşturulmadı");
    assert.equal(p.alive, true);
    assert.equal(p.hp, MAX_HP);
    assert.equal(p.name, "Ali");
    assert.equal(p.ammo, 30);
  });

  it("girdi oyuncuyu hareket ettirir; aşırı değer sınırlanır", async () => {
    const room = await colyseus.createRoom<MatchState>("match", { serverId: 1 });
    const c = await colyseus.connectTo(room, { name: "Test" });
    const p = room.state.players.get(c.sessionId)!;
    // Açık alana koy (batı avlusu), doğuya baksın
    p.x = -28; p.y = 0; p.z = 0;
    const input = c.input<PlayerInput>({ mode: "reliable" });
    input.data.yaw = -Math.PI / 2;
    input.data.mf = 127 as any; // hileli: en fazla 100 olmalı
    for (let i = 0; i < 30; i++) input.send();
    await room.waitForNextMessage();
    await room.waitForNextTimestep();
    await room.waitForNextTimestep();
    assert.ok(p.x > -28 + 2, `hareket etmedi: x=${p.x}`);
    // 1 sn'de 5.6 m/sn * 0.92 hız sınırını aşmamalı (+ivmelenme payı)
    assert.ok(p.x < -28 + 5.6, `hız sınırı aşıldı: x=${p.x}`);
  });

  it("atış isabet eder, öldürür, skor yazılır ve oyuncu yeniden doğar", async () => {
    const room = await colyseus.createRoom<MatchState>("match", { serverId: 1 });
    const shooterC = await colyseus.connectTo(room, { name: "Atan" });
    const targetC = await colyseus.connectTo(room, { name: "Hedef" });
    const shooter = room.state.players.get(shooterC.sessionId)!;
    const target = room.state.players.get(targetC.sessionId)!;

    // Batı avlusunda 8 m arayla, arada engel yok
    shooter.x = -28; shooter.y = 0; shooter.z = 0;
    target.x = -20; target.y = 0; target.z = 0;
    target.protUntil = 0;
    // Konum geçmişi (geri sarma) yeni konumla dolsun
    await sleep(700);

    const hits: HitConfirm[] = [];
    const kills: KillFeed[] = [];
    shooterC.onMessage(MSG.hit, (m: HitConfirm) => hits.push(m));
    shooterC.onMessage(MSG.kill, (m: KillFeed) => kills.push(m));

    const input = shooterC.input<PlayerInput>({ mode: "reliable" });
    input.data.yaw = -Math.PI / 2;
    input.data.pitch = Math.atan2(1.1 - 1.62, 8); // göğse nişan
    input.data.ads = true;
    input.data.fire = true;
    for (let i = 0; i < 45; i++) input.send();

    await room.waitForNextMessage();
    for (let i = 0; i < 4; i++) await room.waitForNextTimestep();
    await sleep(100);

    assert.equal(target.alive, false, `hedef ölmedi (hp=${target.hp})`);
    assert.equal(shooter.kills, 1);
    assert.equal(target.deaths, 1);
    assert.ok(hits.length >= 4, `isabet onayı az: ${hits.length}`);
    assert.ok(hits.some((h) => h.k), "öldürme onayı gelmedi");
    assert.equal(kills.length, 1);
    assert.equal(kills[0].k, shooterC.sessionId);
    assert.equal(kills[0].v, targetC.sessionId);

    // Yeniden doğma
    await sleep(RESPAWN_SECONDS * 1000 + 200);
    assert.equal(target.alive, true, "yeniden doğmadı");
    assert.equal(target.hp, MAX_HP);
  });

  it("duvarın arkasındaki oyuncu vurulamaz", async () => {
    const room = await colyseus.createRoom<MatchState>("match", { serverId: 1 });
    const shooterC = await colyseus.connectTo(room, { name: "Atan" });
    const targetC = await colyseus.connectTo(room, { name: "Saklanan" });
    const shooter = room.state.players.get(shooterC.sessionId)!;
    const target = room.state.players.get(targetC.sessionId)!;
    // Depo batı duvarı x = -12; atan dışarıda, hedef içeride (kapıdan uzak, z = -5)
    shooter.x = -16; shooter.y = 0; shooter.z = -5;
    target.x = -10.5; target.y = 0; target.z = -5;
    target.protUntil = 0;
    await sleep(700);

    const input = shooterC.input<PlayerInput>({ mode: "reliable" });
    input.data.yaw = -Math.PI / 2;
    input.data.pitch = Math.atan2(1.1 - 1.62, 5.5);
    input.data.ads = true;
    input.data.fire = true;
    for (let i = 0; i < 30; i++) input.send();
    await room.waitForNextMessage();
    for (let i = 0; i < 3; i++) await room.waitForNextTimestep();
    assert.equal(target.hp, MAX_HP, "duvarın arkasından hasar aldı");
  });
});
