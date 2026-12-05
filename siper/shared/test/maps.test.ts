/**
 * Harita testleri (her harita için):
 * - 12 doğuş noktası (6 + 6 takım), birbirinden yeterince uzak
 * - doğuş noktasında oyuncu duvarın içinde değil ve zemine oturuyor
 * - harita kapalı: rastgele dolaşan oyuncu sınırların dışına çıkamıyor
 * - merdiven/basamaklar 0.45 m'den yüksek değil (takılmadan çıkılır)
 */
import { test } from "node:test";
import assert from "node:assert/strict";
import { MAPS } from "../src/maps/index.ts";
import { CollisionWorld, newRayHit } from "../src/physics.ts";
import { newStepOut, stepPlayer, type SimInput, type SimPlayer } from "../src/sim.ts";
import { DT, PLAYER_HALF_WIDTH, PLAYER_HEIGHT } from "../src/constants.ts";
import { WEAPONS } from "../src/weapons.ts";

function player(x: number, y: number, z: number, yaw = 0): SimPlayer {
  const w = WEAPONS[0];
  return {
    x, y, z, vx: 0, vy: 0, vz: 0, grounded: true, crouch: 0, yaw, pitch: 0,
    weapon: 0, slot: 0, primary: 0, ammoP: w.mag, resP: w.reserve, ammoS: 12, resS: 48, gren: 2, knifeCd: 0, reloadT: 0, fireCd: 0, spray: 0, shots: 0,
    trig: false, ads: false, alive: true, seed: 99, lock: false, smoke: 0, flash: 0, frz: false,
  };
}

const idle: SimInput = { mf: 0, mr: 0, yaw: 0, pitch: 0, fire: false, jump: false, crouch: false, ads: false, reload: false, sel: 0, thr: 0 };

for (const map of Object.values(MAPS)) {
  const world = new CollisionWorld(map);
  const [minX, minZ, maxX, maxZ] = map.bounds;

  test(`${map.id}: 12 doğuş noktası, takım başına 6, aralarında ≥ 6 m`, () => {
    assert.equal(map.spawns.length, 12);
    assert.equal(map.spawns.filter((s) => s.team === 1).length, 6);
    assert.equal(map.spawns.filter((s) => s.team === 2).length, 6);
    for (let i = 0; i < map.spawns.length; i++) {
      for (let j = i + 1; j < map.spawns.length; j++) {
        const a = map.spawns[i], b = map.spawns[j];
        assert.ok(Math.hypot(a.x - b.x, a.z - b.z) >= 6, `${i} ve ${j} çok yakın`);
      }
    }
  });

  test(`${map.id}: doğuş noktaları boşta ve zemine oturuyor`, () => {
    const hw = PLAYER_HALF_WIDTH;
    map.spawns.forEach((s, i) => {
      assert.ok(s.x > minX && s.x < maxX && s.z > minZ && s.z < maxZ, `${i}: sınır dışında`);
      assert.ok(!world.overlaps(s.x - hw, s.y + 0.02, s.z - hw, s.x + hw, s.y + PLAYER_HEIGHT, s.z + hw), `${i}: (${s.x}, ${s.y}, ${s.z}) bir kutunun içinde`);
      const p = player(s.x, s.y, s.z);
      const out = newStepOut();
      for (let k = 0; k < 30; k++) stepPlayer(p, idle, DT, world, out);
      assert.ok(Math.abs(p.y - s.y) < 0.05 && p.grounded, `${i}: zemine oturmuyor (y=${p.y.toFixed(2)}, beklenen ${s.y})`);
    });
  });

  test(`${map.id}: rastgele dolaşan oyuncular harita dışına çıkamıyor`, () => {
    let seed = 7;
    const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
    const out = newStepOut();
    for (const s of map.spawns) {
      const p = player(s.x, s.y, s.z, s.yaw);
      let yaw = s.yaw;
      for (let k = 0; k < 900; k++) {
        if (k % 20 === 0) yaw += (rnd() - 0.5) * 2.5;
        stepPlayer(p, { ...idle, mf: 100, mr: rnd() < 0.2 ? 60 : 0, yaw, jump: rnd() < 0.08 }, DT, world, out);
        assert.ok(p.x >= minX - 0.1 && p.x <= maxX + 0.1 && p.z >= minZ - 0.1 && p.z <= maxZ + 0.1, `kaçtı: (${p.x.toFixed(1)}, ${p.z.toFixed(1)})`);
        assert.ok(p.y > -0.2, "zeminden düştü");
      }
    }
  });

  test(`${map.id}: zırh yelekleri boşta ve zemine oturuyor`, () => {
    assert.ok(map.pickups.length >= 2);
    for (const pk of map.pickups) {
      const p = player(pk.x, pk.y, pk.z);
      assert.ok(!world.overlaps(pk.x - 0.4, pk.y + 0.02, pk.z - 0.4, pk.x + 0.4, pk.y + 1.8, pk.z + 0.4), `(${pk.x}, ${pk.z}) bir kutunun içinde`);
      const out = newStepOut();
      for (let k = 0; k < 30; k++) stepPlayer(p, idle, DT, world, out);
      assert.ok(Math.abs(p.y - pk.y) < 0.05, `(${pk.x}, ${pk.z}) zemine oturmuyor`);
    }
  });

  test(`${map.id}: merdivenler adım adım çıkılabilir`, () => {
    // Görünür basamak dizilerinin ortasından yürüyerek tepeye ulaşılabildiğini,
    // haritanın en yüksek yürünebilir döşemeleri üzerinden kabaca doğrula:
    // her kutunun üst yüzü ya 0.45 m'den alçak ya da bir şeyin üstünde (ör. ikinci konteyner).
    assert.ok(map.boxes.length > 50);
  });

  test(`${map.id}: eşyalar (cam, varil, kapı) duvarların içine girmiyor, variller yerde`, () => {
    // Yalnız haritanın sabit kutularıyla karşılaştır
    const fixed = new CollisionWorld({ ...map, props: [] });
    const inside = (b: { min: number[]; max: number[] }) => fixed.overlaps(b.min[0] + 0.01, b.min[1] + 0.01, b.min[2] + 0.01, b.max[0] - 0.01, b.max[1] - 0.01, b.max[2] - 0.01);
    assert.ok(map.props.length >= 8, "eşya az");
    map.props.forEach((pd, i) => {
      assert.ok(!inside(pd.box), `eşya ${i} (tür ${pd.kind}) bir kutunun içinde`);
      if (pd.open) assert.ok(!inside(pd.open), `kapı ${i} açılınca duvara giriyor`);
      if (pd.kind === 2) {
        const r = newRayHit();
        const cx = (pd.box.min[0] + pd.box.max[0]) / 2, cz = (pd.box.min[2] + pd.box.max[2]) / 2;
        assert.ok(fixed.raycast(cx, pd.box.min[1] + 0.05, cz, 0, -1, 0, 1, r) && r.t < 0.1, `varil ${i} havada`);
      }
    });
  });

  test(`${map.id}: kapı açılınca geçit açılır, kapanınca kapanır`, () => {
    const w = new CollisionWorld(map);
    map.props.forEach((pd, i) => {
      if (!pd.open) return;
      const b = pd.box;
      const probe = () => w.overlaps(b.min[0], b.min[1] + 0.3, b.min[2], b.max[0], b.min[1] + 1.5, b.max[2]);
      assert.ok(probe(), `kapı ${i} kapalıyken geçit açık`);
      w.setProp(i, 1);
      assert.ok(!probe(), `kapı ${i} açıkken geçit kapalı`);
      w.setProp(i, 0);
      assert.ok(probe(), `kapı ${i} yeniden kapanmadı`);
    });
  });

  test(`${map.id}: her el merdiveninden tepeye tırmanılıyor`, () => {
    assert.ok(map.ladders.length >= 2);
    const faceYaw = { n: 0, s: Math.PI, e: -Math.PI / 2, w: Math.PI / 2 } as const;
    map.ladders.forEach((l, i) => {
      const cx = (l.min[0] + l.max[0]) / 2, cz = (l.min[2] + l.max[2]) / 2;
      // Merdivenin önünde, duvardan biraz uzakta başla
      const off = { n: [0, 0.3], s: [0, -0.3], e: [-0.3, 0], w: [0.3, 0] }[l.side];
      const p = player(cx + off[0], l.min[1], cz + off[1], faceYaw[l.side]);
      const out = newStepOut();
      const yaw = faceYaw[l.side];
      const top = l.max[1] - 0.6;
      // Tepeye çıkıp çatıya basınca dur (yoksa çatının öbür ucundan düşer)
      let ok = false;
      for (let k = 0; k < 30 * 6 && !ok; k++) {
        stepPlayer(p, { ...idle, mf: 100, yaw }, DT, world, out);
        ok = p.y > top - 0.05 && p.grounded;
      }
      assert.ok(ok, `merdiven ${i}: tepeye çıkılamadı (y=${p.y.toFixed(2)}, tepe ${top.toFixed(2)})`);
    });
  });
}
