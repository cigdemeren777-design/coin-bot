/**
 * Etkileşimli eşya testleri: cam kırılır, varil patlar (yakındakine hasar,
 * süre sonra geri gelir), kapı yaklaşınca açılır, uzaklaşınca kapanır,
 * hava durumu odaya yazılır.
 */
import { after, afterEach, before, describe, it } from "node:test";
import assert from "node:assert/strict";
import { boot, type ColyseusTestServer } from "@colyseus/testing";
import { matchMaker } from "colyseus";
import appConfig from "../src/app.config.ts";
import { MatchState } from "@siper/shared/schema";
import { MSG } from "@siper/shared/messages";
import { getMap, PropKind } from "@siper/shared/maps/index";

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const depo = getMap("depo");
const idxOf = (kind: number) => depo.props.findIndex((p) => p.kind === kind);

describe("Etkileşimli eşyalar", () => {
  let colyseus: ColyseusTestServer<typeof appConfig>;

  before(async () => { colyseus = await boot(appConfig, 2574); });
  after(async () => { await colyseus.shutdown(); });
  afterEach(async () => { await colyseus.cleanup(); });

  it("oda havası ve eşya durumları (hepsi sağlam/kapalı) gelir", async () => {
    const a = await colyseus.sdk.create("private", { name: "A", map: "depo", weather: 2 }, MatchState);
    await sleep(150);
    assert.equal(a.state.weather, 2);
    assert.equal(a.state.props, "0".repeat(depo.props.length));
  });

  it("cam vurulunca kırılır; varil patlayınca yakındakine hasar verir ve geri gelir", async () => {
    const a = await colyseus.sdk.create("private", { name: "A", map: "depo" }, MatchState);
    await sleep(150);
    const room = matchMaker.getLocalRoomById(a.roomId) as any;
    const now = () => room.clock.elapsedTime;
    const g = idxOf(PropKind.Glass);
    room.hitProp(g, 10, a.sessionId, now());
    await sleep(100);
    assert.equal(a.state.props[g], "1", "cam kırılmadı");

    const bi = idxOf(PropKind.Barrel);
    const bb = depo.props[bi].box;
    // Oyuncuyu varilin 1.5 m yanına koy, doğuş korumasını kaldır
    const p = room.state.players.get(a.sessionId);
    p.x = bb.max[0] + 1.5; p.z = (bb.min[2] + bb.max[2]) / 2; p.y = 0; p.protUntil = 0;
    const hp0 = p.hp;
    let blasts = 0;
    a.onMessage(MSG.blast, () => { blasts++; });
    room.hitProp(bi, 20, "", now());
    assert.equal(room.world.propState[bi], 0, "20 hasarla patlamamalı");
    room.hitProp(bi, 30, "", now());
    await sleep(150);
    assert.equal(a.state.props[bi], "1", "varil patlamadı");
    assert.equal(blasts, 1);
    assert.ok(p.hp < hp0 || !p.alive, "yakındaki oyuncu hasar almadı");
    // Süre dolunca geri gelir
    room.barrelBack.set(bi, now());
    p.x = bb.max[0] + 6; // varilin yerinde durmasın
    await sleep(150);
    assert.equal(a.state.props[bi], "0", "varil geri gelmedi");
  });

  it("kapı yaklaşınca açılır, uzaklaşınca kapanır", async () => {
    const a = await colyseus.sdk.create("private", { name: "A", map: "depo" }, MatchState);
    await sleep(150);
    const room = matchMaker.getLocalRoomById(a.roomId) as any;
    const di = idxOf(PropKind.Door);
    const b = depo.props[di].box;
    const p = room.state.players.get(a.sessionId);
    const cx = (b.min[0] + b.max[0]) / 2, cz = (b.min[2] + b.max[2]) / 2;
    // Kapının hemen önü (kapalı kutunun dışında, yarıçap içinde)
    const thinX = b.max[0] - b.min[0] < b.max[2] - b.min[2];
    p.x = thinX ? cx + 1.2 : cx; p.z = thinX ? cz : cz + 1.2; p.y = 0;
    await sleep(150);
    assert.equal(a.state.props[di], "1", "kapı açılmadı");
    p.x = cx + 15; p.z = cz + 15;
    await sleep(1900);
    assert.equal(a.state.props[di], "0", "kapı kapanmadı");
  });
});
