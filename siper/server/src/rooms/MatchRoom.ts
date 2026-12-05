/**
 * MAÇ ODASI (yetkili sunucu)
 *
 * - Her oyuncunun girdileri sabit 30 Hz adımda, istemcinin tahminde kullandığı
 *   AYNI `stepPlayer` fonksiyonuyla işlenir.
 * - Atışlarda hedefler, atan oyuncunun ekranında gördüğü ana geri sarılır
 *   (gecikme telafisi), sonra ışın testi yapılır. Hasar, ölüm ve skor kararını
 *   yalnızca sunucu verir.
 * - Prototip modu: Herkes Tek (FFA). 6 dakika veya 30 öldürme; sonra 10 sn skor
 *   tablosu ve yeni maç.
 */
import { matchMaker, Room, type Client, type CloseCode, type StepContext } from "colyseus";
import { MatchState, Player, PlayerInput, REWIND_FIELDS } from "@siper/shared/schema";
import { CollisionWorld, HitPart, newRayHit, rayPlayer, type PlayerHit } from "@siper/shared/physics";
import { EV_FIRE, newStepOut, stepPlayer } from "@siper/shared/sim";
import { getMap, MAPS, Surface, surfaceOf } from "@siper/shared/maps/index";
import { DEFAULT_WEAPON, weaponById } from "@siper/shared/weapons";
import { computeDamage, pickSpawn } from "@siper/shared/combat";
import { MAX_PLAYERS, randomCode, serverById } from "@siper/shared/servers";
import { MSG, type HitConfirm, type Hurt, type KillFeed, type ShotFx } from "@siper/shared/messages";
import {
  AXIS_MAX, MAX_HP, MAX_REWIND_MS, PATCH_INTERVAL_MS, PITCH_LIMIT, REGEN_DELAY_SECONDS, REGEN_PER_SECOND, RESPAWN_SECONDS,
  SPAWN_PROTECTION_SECONDS, TICK_RATE,
} from "@siper/shared/constants";

export interface MatchOptions {
  /** Sunucu listesindeki numara 1..10 (aynı numaralı istekler aynı odaya düşer). */
  serverId?: number;
  /** Özel oda: oda kuranın seçtiği arena ("depo" | "sehir" | "col"). */
  map?: string;
}

/** Odanın listede/arayüzde görünen bilgileri (matchMaker sorgularında kullanılır). */
export interface MatchMetadata {
  serverId: number;
  code: string;
  map: string;
  mode: string;
}

/** Oda adları: açık sunucular ve kodla girilen özel odalar. */
export const ROOM_PUBLIC = "match";
export const ROOM_PRIVATE = "private";

export interface JoinOptions {
  name?: string;
}

/** Maç süresi (ms). */
const MATCH_MS = 6 * 60 * 1000;
/** Maç sonu skor tablosu süresi (ms). */
const END_MS = 10 * 1000;
/** Haritadan düşen oyuncu bu yüksekliğin altında ölür. */
const KILL_Y = -20;

/** Kullanıcı adını temizler: boşluk, uzunluk, görünmez karakterler. */
export function cleanName(raw: unknown): string {
  const s = typeof raw === "string" ? raw : "";
  const cleaned = s.replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\ufeff]/g, "").trim().slice(0, 16);
  return cleaned || `Asker${Math.floor(Math.random() * 900 + 100)}`;
}

export class MatchRoom extends Room<{ state: MatchState; input: PlayerInput }> {
  maxClients = MAX_PLAYERS;
  state = new MatchState();

  /** Oyuncu girdileri: her alan yasal aralığa sıkıştırılır (hileli istemciye karşı). */
  inputs = this.defineInput(PlayerInput, {
    bufferMaxSize: 64,
    sanitize: {
      mf: [-AXIS_MAX, AXIS_MAX],
      mr: [-AXIS_MAX, AXIS_MAX],
      yaw: [-Math.PI, Math.PI],
      pitch: [-PITCH_LIMIT, PITCH_LIMIT],
    },
  });

  /** Gecikme telafisi: oyuncu konumlarının geçmişini tutar. */
  rewind = this.allowRewindState({ maxRewindMs: MAX_REWIND_MS });

  private world!: CollisionWorld;
  private stepOut = newStepOut();
  private rayHit = newRayHit();
  private playerHit: PlayerHit = { t: 0, part: HitPart.None };
  private colorCounter = 0;
  /** Oyuncunun son hasar aldığı an (can yenilenmesi için; ağa gönderilmez). */
  private lastHurt = new Map<Player, number>();
  /** Can yenilenmesinin kesirli birikimi (can tam sayı). */
  private regenAcc = new Map<Player, number>();

  async onCreate(options: MatchOptions = {}) {
    const isPrivate = this.roomName === ROOM_PRIVATE;
    let serverId = 0, code = "", mapId = "depo", mode = "ffa", serverName = "";

    if (isPrivate) {
      // Özel oda: benzersiz kod üret, oda listelerde ve hızlı oyunda görünmesin
      const taken = new Set((await matchMaker.query({ name: ROOM_PRIVATE })).map((r) => (r.metadata as MatchMetadata | undefined)?.code));
      do { code = randomCode(); } while (taken.has(code));
      await this.setPrivate(true);
      serverName = code;
      if (typeof options.map === "string" && MAPS[options.map]) mapId = options.map;
    } else {
      // Açık sunucu: bilgiler istemciden değil, sabit listeden alınır
      const def = serverById(Number(options.serverId));
      if (!def) throw new Error("Geçersiz sunucu numarası");
      // Aynı numarada çalışan oda varsa (dolu olduğu için yenisi açılmak isteniyor) reddet
      const running = await matchMaker.query({ name: ROOM_PUBLIC });
      if (running.some((r) => r.roomId !== this.roomId && (r.metadata as MatchMetadata | undefined)?.serverId === def.id)) {
        throw new Error("Sunucu dolu");
      }
      serverId = def.id;
      mapId = def.map;
      mode = def.mode;
      serverName = def.name.tr;
    }

    const map = getMap(mapId);
    this.world = new CollisionWorld(map);
    this.patchRate = PATCH_INTERVAL_MS;

    this.state.mapId = map.id;
    this.state.mode = mode;
    this.state.serverName = serverName;
    this.state.serverId = serverId;
    this.state.code = code;
    this.state.killLimit = 30;

    this.rewind.attachAll(this.state.players, { fields: [...REWIND_FIELDS] });
    this.setFixedTimestep((ctx) => this.step(ctx), TICK_RATE);
    this.startMatch();

    const meta: MatchMetadata = { serverId, code, map: map.id, mode };
    await this.setMetadata(meta as never);
    console.log(`[${this.roomId}] oda açıldı: ${isPrivate ? `özel ${code}` : `sunucu ${serverId}`}`);
  }

  onJoin(client: Client, options: JoinOptions = {}) {
    const p = new Player();
    p.name = cleanName(options.name);
    p.color = this.colorCounter++ % 8;
    p.team = 0;
    p.seed = Math.floor(Math.random() * 65536);
    this.state.players.set(client.sessionId, p);
    this.spawn(p);
    console.log(`[${this.roomId}] ${p.name} katıldı (${this.clients.length} oyuncu)`);
  }

  onDrop(client: Client, _code: CloseCode) {
    // Bağlantısı kopan oyuncuya 20 sn geri dönme şansı: yeri ve skoru korunur.
    this.allowReconnection(client, 20).catch(() => {});
  }

  onDispose() {
    console.log(`[${this.roomId}] oda kapandı (boş)`);
  }

  onLeave(client: Client, _code: CloseCode) {
    const p = this.state.players.get(client.sessionId);
    if (p) {
      console.log(`[${this.roomId}] ${p.name} ayrıldı`);
      this.lastHurt.delete(p);
      this.regenAcc.delete(p);
    }
    this.state.players.delete(client.sessionId);
  }

  // -------------------------------------------------------------------------
  // Maç akışı
  // -------------------------------------------------------------------------

  private now(): number {
    return this.clock.elapsedTime;
  }

  private startMatch() {
    this.state.phase = 0;
    this.state.winner = "";
    this.state.phaseEndsAt = this.now() + MATCH_MS;
    for (const [, p] of this.state.players) {
      p.kills = 0;
      p.deaths = 0;
      p.streak = 0;
      this.spawn(p);
    }
  }

  private endMatch() {
    let best: Player | undefined;
    for (const [, p] of this.state.players) {
      if (!best || p.kills > best.kills || (p.kills === best.kills && p.deaths < best.deaths)) best = p;
    }
    this.state.phase = 1;
    this.state.winner = best?.name ?? "";
    this.state.phaseEndsAt = this.now() + END_MS;
  }

  /** Oyuncuyu güvenli bir doğuş noktasına koyar, canını ve mermisini doldurur. */
  private spawn(p: Player) {
    const others: Array<{ x: number; z: number }> = [];
    for (const [, o] of this.state.players) if (o !== p && o.alive) others.push({ x: o.x, z: o.z });
    const sp = pickSpawn(this.world.map, others, p.team, Math.random);
    const w = weaponById(DEFAULT_WEAPON);
    p.x = sp.x; p.y = sp.y; p.z = sp.z;
    p.vx = 0; p.vy = 0; p.vz = 0;
    p.yaw = sp.yaw; p.pitch = 0;
    p.grounded = true;
    p.crouch = 0;
    p.weapon = w.id;
    p.ammo = w.mag;
    p.reserve = w.reserve;
    p.reloadT = 0; p.fireCd = 0; p.spray = 0; p.trig = false; p.ads = false;
    p.hp = MAX_HP;
    p.alive = true;
    p.protUntil = this.now() + SPAWN_PROTECTION_SECONDS * 1000;
  }

  // -------------------------------------------------------------------------
  // Sabit adım
  // -------------------------------------------------------------------------

  private step(ctx: StepContext) {
    const now = this.now();
    const playing = this.state.phase === 0;

    for (const [sid, p] of this.state.players) {
      const channel = this.inputs.get(sid);
      if (channel) {
        // Her girdi tam bir adım: istemci de tam olarak bunları tahmin etti.
        for (const cmd of channel) {
          if (!playing) { cmd.fire = false; }
          stepPlayer(p, cmd, ctx.dt, this.world, this.stepOut);
          if (this.stepOut.events & EV_FIRE) this.handleShot(sid, p, now);
        }
      }
      // Haritadan düşme
      if (p.alive && p.y < KILL_Y) this.kill(p, sid, "", 0, false, now);
      // Yeniden doğma
      if (!p.alive && playing && now >= p.respawnAt) this.spawn(p);
      // Can yenilenmesi: son hasardan REGEN_DELAY sn sonra yavaşça dolar
      if (p.alive && p.hp < MAX_HP && now - (this.lastHurt.get(p) ?? -Infinity) >= REGEN_DELAY_SECONDS * 1000) {
        const acc = (this.regenAcc.get(p) ?? 0) + REGEN_PER_SECOND * ctx.dt;
        const whole = Math.floor(acc);
        if (whole > 0) p.hp = Math.min(MAX_HP, p.hp + whole);
        this.regenAcc.set(p, acc - whole);
      }
    }

    // Maç zamanlayıcısı
    if (now >= this.state.phaseEndsAt) {
      if (playing) this.endMatch();
      else this.startMatch();
    }
  }

  /**
   * Bir atışı işler: ışın(lar)ı haritaya ve geri sarılmış oyunculara karşı test eder,
   * hasarı uygular, efekt mesajını yayınlar.
   */
  private handleShot(shooterId: string, shooter: Player, now: number) {
    const out = this.stepOut;
    const w = weaponById(out.weapon);
    // Atan oyuncunun gördüğü an: hedefler oraya geri sarılır.
    const seen = this.rewind.lastSeenBy(shooterId);

    const ends: number[] = [];
    const damageTo = new Map<string, { dmg: number; head: boolean }>();

    for (let i = 0; i < out.pellets; i++) {
      const dx = out.dirs[i * 3], dy = out.dirs[i * 3 + 1], dz = out.dirs[i * 3 + 2];
      let bestT = w.range;
      let surface: number = -1;
      let nAxis = 0;
      if (this.world.raycast(out.ox, out.oy, out.oz, dx, dy, dz, w.range, this.rayHit)) {
        bestT = this.rayHit.t;
        surface = surfaceOf(this.world.map.boxes[this.rayHit.box].mat);
        nAxis = this.rayHit.nx !== 0 ? (this.rayHit.nx > 0 ? 1 : 2) : this.rayHit.ny !== 0 ? (this.rayHit.ny > 0 ? 3 : 4) : (this.rayHit.nz > 0 ? 5 : 6);
      }
      let victimId = "";
      let part: HitPart = HitPart.None;
      for (const [vid, v] of this.state.players) {
        if (vid === shooterId || !v.alive) continue;
        const vx = seen.value(v, "x"), vy = seen.value(v, "y"), vz = seen.value(v, "z"), vc = seen.value(v, "crouch");
        if (rayPlayer(out.ox, out.oy, out.oz, dx, dy, dz, vx, vy, vz, vc, bestT, this.playerHit)) {
          bestT = this.playerHit.t;
          victimId = vid;
          part = this.playerHit.part;
        }
      }
      if (victimId) {
        const dmg = computeDamage(w, part, bestT);
        const acc = damageTo.get(victimId) ?? { dmg: 0, head: false };
        acc.dmg += dmg;
        acc.head ||= part === HitPart.Head;
        damageTo.set(victimId, acc);
        surface = Surface.Flesh;
        nAxis = 0;
      }
      ends.push(
        round2(out.ox + dx * bestT), round2(out.oy + dy * bestT), round2(out.oz + dz * bestT),
        surface, nAxis,
      );
    }

    // Diğer oyunculara atış efekti
    const fx: ShotFx = { s: shooterId, w: w.id, o: [round2(out.ox), round2(out.oy), round2(out.oz)], e: ends };
    const shooterClient = this.clients.get(shooterId);
    this.broadcast(MSG.shot, fx, shooterClient ? { except: shooterClient } : undefined);

    // Hasar uygula
    for (const [vid, { dmg, head }] of damageTo) {
      const v = this.state.players.get(vid);
      if (!v || !v.alive) continue;
      if (now < v.protUntil) continue; // doğuş koruması
      const killed = dmg >= v.hp;
      v.hp = killed ? 0 : v.hp - dmg;
      this.lastHurt.set(v, now);
      this.regenAcc.set(v, 0);
      const confirm: HitConfirm = { d: dmg, h: head, k: killed };
      shooterClient?.send(MSG.hit, confirm);
      const hurt: Hurt = { d: dmg, x: round2(shooter.x), z: round2(shooter.z) };
      this.clients.get(vid)?.send(MSG.hurt, hurt);
      if (killed) this.kill(v, vid, shooterId, w.id, head, now);
    }
  }

  /** Ölüm: skor, seri, öldürme akışı, yeniden doğma zamanı. */
  private kill(victim: Player, victimId: string, killerId: string, weapon: number, head: boolean, now: number) {
    victim.alive = false;
    victim.hp = 0;
    victim.deaths += 1;
    victim.streak = 0;
    victim.respawnAt = now + RESPAWN_SECONDS * 1000;
    let streak = 0;
    const killer = killerId ? this.state.players.get(killerId) : undefined;
    if (killer && killer !== victim) {
      killer.kills += 1;
      killer.streak = Math.min(255, killer.streak + 1);
      streak = killer.streak;
      if (this.state.phase === 0 && killer.kills >= this.state.killLimit) this.endMatch();
    }
    const feed: KillFeed = { k: killerId, v: victimId, w: weapon, h: head, st: streak };
    this.broadcast(MSG.kill, feed);
  }
}

function round2(v: number): number {
  return Math.round(v * 100) / 100;
}
