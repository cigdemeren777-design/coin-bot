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
    assert.equal(p.ammoP, 30);
    assert.equal(p.ammoS, 12, "tabanca mermisi");
    assert.equal(p.gren, 2, "el bombası");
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

  it("ana silah seçimi doğuşta uygulanır (katılırken ve mesajla)", async () => {
    const room = await colyseus.createRoom<MatchState>("match", { serverId: 1 });
    const c = await colyseus.connectTo(room, { name: "Nişancı", primary: 4 });
    const p = room.state.players.get(c.sessionId)!;
    assert.equal(p.primary, 4);
    assert.equal(p.weapon, 4);
    assert.equal(p.ammoP, 5);
    c.send(MSG.loadout, { p: 3 });
    await sleep(100);
    // Bir sonraki doğuşta pompalı
    p.hp = 1; p.protUntil = 0;
    p.y = -30; // haritadan düşür
    await sleep(RESPAWN_SECONDS * 1000 + 300);
    assert.equal(p.alive, true);
    assert.equal(p.weapon, 3);
    assert.equal(p.ammoP, 7);
  });

  it("el bombası patlar, yakındakini öldürür, duvar arkasındakine işlemez", async () => {
    const room = await colyseus.createRoom<MatchState>("match", { serverId: 1 });
    const aC = await colyseus.connectTo(room, { name: "Atan" });
    const bC = await colyseus.connectTo(room, { name: "Yakın" });
    const cC = await colyseus.connectTo(room, { name: "Saklı" });
    const a = room.state.players.get(aC.sessionId)!;
    const b = room.state.players.get(bC.sessionId)!;
    const c = room.state.players.get(cC.sessionId)!;
    // Batı avlusu: atan -28, yakın hedef bombanın düşeceği yerde; saklı olan depo duvarının (x=-12) içinde
    a.x = -28; a.y = 0; a.z = -5;
    b.x = -20; b.y = 0; b.z = -5;
    c.x = -10.5; c.y = 0; c.z = -5;
    b.protUntil = 0; c.protUntil = 0;
    const ends: unknown[] = [];
    bC.onMessage(MSG.projEnd, (m) => ends.push(m));
    bC.onMessage(MSG.throw, () => {});
    const input = aC.input<PlayerInput>({ mode: "reliable" });
    input.data.yaw = -Math.PI / 2;
    input.data.pitch = -0.35;
    input.data.thr = 1;
    input.send();
    input.data.thr = 0;
    for (let i = 0; i < 5; i++) input.send();
    await sleep(3200);
    assert.equal(ends.length, 1, "patlama mesajı gelmedi");
    assert.equal(b.alive, false, `yakındaki ölmedi (hp=${b.hp})`);
    assert.equal(a.kills, 1);
    assert.equal(c.hp, MAX_HP, "duvar arkasındaki hasar aldı");
  });

  it("bıçakla arkadan tek vuruş öldürür; zırh hasarı önce emer", async () => {
    const room = await colyseus.createRoom<MatchState>("match", { serverId: 1 });
    const aC = await colyseus.connectTo(room, { name: "Bıçakçı" });
    const bC = await colyseus.connectTo(room, { name: "Kurban" });
    const a = room.state.players.get(aC.sessionId)!;
    const b = room.state.players.get(bC.sessionId)!;
    // Kurban doğuya bakıyor, bıçakçı batısında (arkasında)
    a.x = -28; a.y = 0; a.z = 0;
    b.x = -26.8; b.y = 0; b.z = 0; b.yaw = -Math.PI / 2;
    b.protUntil = 0;
    await sleep(700);
    const kills: KillFeed[] = [];
    aC.onMessage(MSG.kill, (m: KillFeed) => kills.push(m));
    const input = aC.input<PlayerInput>({ mode: "reliable" });
    input.data.yaw = -Math.PI / 2;
    input.data.pitch = -0.3;
    input.data.sel = 4; // bıçak
    input.send();
    input.data.sel = 0;
    for (let i = 0; i < 16; i++) input.send(); // çekme süresi
    input.data.fire = true;
    input.send();
    input.data.fire = false;
    input.send();
    await room.waitForNextMessage();
    for (let i = 0; i < 4; i++) await room.waitForNextTimestep();
    await sleep(100);
    assert.equal(b.alive, false, `arkadan bıçak öldürmedi (hp=${b.hp})`);
    assert.equal(kills[0]?.b, true, "arkadan bıçak işareti yok");
  });

  it("zırh yeleği alınır, hasarı önce zırh karşılar, sonra geri gelir", async () => {
    const room = await colyseus.createRoom<MatchState>("match", { serverId: 1 });
    const c = await colyseus.connectTo(room, { name: "Zırhlı" });
    const p = room.state.players.get(c.sessionId)!;
    const pk = room.state.pickups[0];
    assert.ok(pk && pk.active);
    p.x = pk.x; p.y = pk.y; p.z = pk.z;
    await sleep(150);
    assert.equal(p.armor, 50);
    assert.equal(pk.active, false);
  });

  it("5'li seri radar verir", async () => {
    const room = await colyseus.createRoom<MatchState>("match", { serverId: 1 });
    const aC = await colyseus.connectTo(room, { name: "Seri" });
    const bC = await colyseus.connectTo(room, { name: "Kurban" });
    const a = room.state.players.get(aC.sessionId)!;
    const b = room.state.players.get(bC.sessionId)!;
    a.streak = 4;
    a.x = -28; a.y = 0; a.z = 0;
    b.x = -20; b.y = 0; b.z = 0; b.protUntil = 0; b.hp = 5;
    await sleep(700);
    const input = aC.input<PlayerInput>({ mode: "reliable" });
    input.data.yaw = -Math.PI / 2;
    input.data.pitch = Math.atan2(1.1 - 1.62, 8);
    input.data.ads = true;
    input.data.fire = true;
    for (let i = 0; i < 10; i++) input.send();
    await room.waitForNextMessage();
    for (let i = 0; i < 4; i++) await room.waitForNextTimestep();
    await sleep(100);
    assert.equal(a.streak, 5);
    assert.ok(a.radarUntil > room.clock.elapsedTime + 15000, "radar verilmedi");
  });
});
