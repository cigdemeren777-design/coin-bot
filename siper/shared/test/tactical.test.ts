/** Sis ve flaş bombası hesapları. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { flashDuration, FLASH_MAX, SMOKE_DURATION, SMOKE_RADIUS, smokeBlocks, smokeRadius } from "../src/tactical.ts";
import { fuseOf, GRENADE_FUSE, newProjectile, stepProjectile } from "../src/projectile.ts";
import { THROW_GRENADE, THROW_SMOKE, THROW_FLASH, isBomb, THROW_KNIFE } from "../src/sim.ts";
import { CollisionWorld, newRayHit } from "../src/physics.ts";
import { getMap } from "../src/maps/index.ts";

const smoke = { x: 0, y: 0, z: 0, t0: 0 };

test("duman büyür, durur ve süresi bitince kaybolur", () => {
  assert.equal(smokeRadius(smoke, -1), 0);
  assert.ok(smokeRadius(smoke, 0.3) < smokeRadius(smoke, 1.6));
  assert.ok(Math.abs(smokeRadius(smoke, 6) - SMOKE_RADIUS) < 1e-6);
  assert.equal(smokeRadius(smoke, SMOKE_DURATION), 0);
});

test("dumanın içinden geçen görüş kesilir, yanından geçen kesilmez", () => {
  const t = 6;
  assert.equal(smokeBlocks([smoke], t, -10, 1.6, 0, 10, 1.6, 0), true);
  assert.equal(smokeBlocks([smoke], t, -10, 1.6, 8, 10, 1.6, 8), false);
  // Duman bitmişse kesmez; iki nokta da dumanın aynı tarafındaysa kesmez
  assert.equal(smokeBlocks([smoke], SMOKE_DURATION + 1, -10, 1.6, 0, 10, 1.6, 0), false);
  assert.equal(smokeBlocks([smoke], t, -20, 1.6, 0, -10, 1.6, 0), false);
});

test("flaş: karşıdan bakana uzun, arkası dönüğe kısa, duvar arkasına etkisiz", () => {
  const map = getMap("depo");
  const world = new CollisionWorld(map);
  const hit = newRayHit();
  // Açık alanda bir nokta bul: göz ile flaş arası boş olsun
  let ex = 0, ez = 0, found = false;
  for (let x = -20; x <= 20 && !found; x += 2) for (let z = -20; z <= 20 && !found; z += 2) {
    // +X yönünde 5 m boş ve yere 1,6 m yukarıdan bakıldığında zemin var (duvar içi değil)
    if (!world.raycast(x, 1.6, z, 1, 0, 0, 5, hit) && world.raycast(x, 1.6, z, 0, -1, 0, 1.7, hit)) { ex = x; ez = z; found = true; }
  }
  assert.ok(found, "açık alan bulunamadı");
  const facing = flashDuration(world, hit, ex, 1.6, ez, 1, 0, 0, ex + 4, 1.6, ez);
  const behind = flashDuration(world, hit, ex, 1.6, ez, -1, 0, 0, ex + 4, 1.6, ez);
  assert.ok(facing > 2 && facing <= FLASH_MAX, `karşıdan ${facing}`);
  assert.ok(behind < facing / 3, `arkadan ${behind}`);
  // Duvar arkasında etkisiz: bir yönde duvar bul, flaşı duvarın 1 m arkasına koy
  let walled = false;
  for (let a = 0; a < Math.PI * 2 && !walled; a += 0.2) {
    const dx = Math.cos(a), dz = Math.sin(a);
    if (world.raycast(ex, 1.6, ez, dx, 0, dz, 15, hit)) {
      const d = hit.t + 1;
      assert.equal(flashDuration(world, hit, ex, 1.6, ez, dx, 0, dz, ex + dx * d, 1.6, ez + dz * d), 0);
      walled = true;
    }
  }
  assert.ok(walled, "duvar bulunamadı");
  // Çok uzakta etkisiz
  assert.equal(flashDuration(world, hit, ex, 1.6, ez, 1, 0, 0, ex + 60, 1.6, ez), 0);
});

test("sis ve flaş bombası el bombası gibi kavisli uçar, kendi süresinde patlar", () => {
  assert.ok(isBomb(THROW_SMOKE) && isBomb(THROW_FLASH) && isBomb(THROW_GRENADE) && !isBomb(THROW_KNIFE));
  assert.equal(fuseOf(THROW_GRENADE), GRENADE_FUSE);
  assert.ok(fuseOf(THROW_SMOKE) > 0 && fuseOf(THROW_FLASH) > 0);
  const world = new CollisionWorld(getMap("depo"));
  const a = newProjectile("a", "x", THROW_GRENADE, 0, 3, 0, 5, 3, 0);
  const b = newProjectile("b", "x", THROW_SMOKE, 0, 3, 0, 5, 3, 0);
  for (let i = 0; i < 30; i++) { stepProjectile(a, 1 / 30, world); stepProjectile(b, 1 / 30, world); }
  assert.deepEqual([b.x, b.y, b.z], [a.x, a.y, a.z]);
});
