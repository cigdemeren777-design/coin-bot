/**
 * SAHTE OYUNCULAR (test botları)
 *
 * Kullanım:  npm run bots -- [sunucu-adresi] [bot-sayısı] [süre-sn]
 * Örnek:     npm run bots -- ws://localhost:2567 4 60
 *
 * Her bot gerçek bir istemci gibi bağlanır, saniyede 30 girdi gönderir,
 * dolaşır, görüş hattındaki en yakın oyuncuya nişan alıp ateş eder.
 * Çok oyunculu bağlantıyı ve sunucu yükünü test etmek için kullanılır.
 */
import { Client, type Room } from "@colyseus/sdk";
import { MatchState, PlayerInput, type Player } from "@siper/shared/schema";
import { CollisionWorld, newRayHit } from "@siper/shared/physics";
import { getMap } from "@siper/shared/maps/index";
import { serverById } from "@siper/shared/servers";
import { curAmmo, eyeHeight } from "@siper/shared/sim";
import { PRIMARY_IDS } from "@siper/shared/weapons";
import { TICK_RATE } from "@siper/shared/constants";
import { MSG, type HitConfirm, type KillFeed } from "@siper/shared/messages";

const url = process.argv[2] ?? "ws://localhost:2567";
const count = Number(process.argv[3] ?? 3);
const seconds = Number(process.argv[4] ?? 30);
const serverId = Number(process.env.SERVER_ID ?? 1);

const NAMES = ["Kartal", "Bozkurt", "Şahin", "Atmaca", "Doğan", "Pars", "Kaplan", "Aslan", "Yıldırım", "Fırtına"];
// Botlar girdikleri sunucunun arenasında dolaşır
const world = new CollisionWorld(getMap(serverById(serverId)?.map ?? "depo"));
const ray = newRayHit();

interface Stats { hits: number; kills: number; deaths: number; }

function wrapAngle(a: number): number {
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return a;
}

function canSee(a: Player, b: Player): boolean {
  const ox = a.x, oy = a.y + eyeHeight(a.crouch), oz = a.z;
  const tx = b.x, ty = b.y + 1.2, tz = b.z;
  const dx = tx - ox, dy = ty - oy, dz = tz - oz;
  const d = Math.hypot(dx, dy, dz);
  if (d < 0.01) return false;
  return !world.raycast(ox, oy, oz, dx / d, dy / d, dz / d, d, ray);
}

async function runBot(i: number, stats: Stats): Promise<Room<any>> {
  const client = new Client(url);
  const room = await client.joinOrCreate("match", { serverId, name: `${NAMES[i % NAMES.length]}🤖`, primary: PRIMARY_IDS[i % PRIMARY_IDS.length] }, MatchState);
  room.onMessage(MSG.hit, (_m: HitConfirm) => { stats.hits++; });
  room.onMessage(MSG.kill, (m: KillFeed) => {
    if (m.k === room.sessionId) stats.kills++;
    if (m.v === room.sessionId) stats.deaths++;
  });
  room.onMessage(MSG.shot, () => {});
  room.onMessage(MSG.hurt, () => {});
  room.onMessage(MSG.throw, () => {});
  room.onMessage(MSG.projEnd, () => {});

  const input = room.input({ type: PlayerInput, mode: "reliable" });
  let wanderYaw = Math.random() * Math.PI * 2 - Math.PI;
  let nextTurn = 0;
  let burst = 0;
  let t = 0;

  const timer = setInterval(() => {
    t += 1 / TICK_RATE;
    const me = room.state.players.get(room.sessionId);
    if (!me) return;
    // En yakın görünür hedef
    let target: Player | undefined;
    let best = 40;
    room.state.players.forEach((o: Player, id: string) => {
      if (id === room.sessionId || !o.alive) return;
      const d = Math.hypot(o.x - me.x, o.z - me.z);
      if (d < best && canSee(me, o)) { best = d; target = o; }
    });

    const d = input.data;
    if (t > nextTurn) {
      wanderYaw = wrapAngle(wanderYaw + (Math.random() - 0.5) * 2.5);
      nextTurn = t + 1 + Math.random() * 2;
    }
    // Takıldıysa (hız ~0) yön değiştir
    if (Math.hypot(me.vx, me.vz) < 0.3 && me.grounded) wanderYaw = wrapAngle(wanderYaw + 0.15);

    if (target) {
      const tx = target.x - me.x, tz = target.z - me.z;
      const aimYaw = Math.atan2(-tx, -tz);
      const ty = target.y + 1.2 - (me.y + eyeHeight(me.crouch));
      // Botlar mükemmel nişancı olmasın: biraz titreme
      d.yaw = wrapAngle(aimYaw + (Math.random() - 0.5) * 0.08);
      d.pitch = Math.atan2(ty, Math.hypot(tx, tz)) + (Math.random() - 0.5) * 0.05;
      if (burst <= 0 && Math.random() < 0.08) burst = 6 + Math.floor(Math.random() * 10);
      d.mf = 40; d.mr = Math.round(Math.sin(t * 2 + i) * 100);
    } else {
      d.yaw = wanderYaw;
      d.pitch = 0;
      d.mf = 100; d.mr = 0;
    }
    d.fire = burst > 0;
    if (burst > 0) burst--;
    d.jump = Math.random() < 0.01;
    d.crouch = false;
    d.ads = !!target && best > 15;
    d.reload = curAmmo(me) === 0;
    // Ara sıra el bombası (hedef orta mesafedeyse)
    d.thr = target && best > 8 && best < 22 && Math.random() < 0.004 ? [1, 3, 4][Math.floor(Math.random() * 3)] : 0;
    d.sel = 0;
    input.send();
  }, 1000 / TICK_RATE);

  room.onLeave(() => clearInterval(timer));
  return room;
}

async function main() {
  console.log(`${count} bot ${url} adresine bağlanıyor (sunucu ${serverId}, ${seconds} sn)...`);
  const stats: Stats = { hits: 0, kills: 0, deaths: 0 };
  const rooms: Room<any>[] = [];
  for (let i = 0; i < count; i++) {
    rooms.push(await runBot(i, stats));
    await new Promise((r) => setTimeout(r, 150));
  }
  console.log(`Bağlandı: ${rooms.length} bot, oda ${rooms[0]?.roomId}`);
  const report = setInterval(() => {
    const st = rooms[0]?.state as MatchState | undefined;
    console.log(`isabet=${stats.hits} öldürme=${stats.kills} ölüm=${stats.deaths} odadaki oyuncu=${st?.players.size ?? 0}`);
  }, 5000);
  await new Promise((r) => setTimeout(r, seconds * 1000));
  clearInterval(report);
  for (const r of rooms) await r.leave();
  console.log(`BİTTİ → isabet=${stats.hits} öldürme=${stats.kills} ölüm=${stats.deaths}`);
  process.exit(0);
}

main().catch((e) => { console.error(e); process.exit(1); });
