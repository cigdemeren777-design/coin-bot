/**
 * MAÇ ODASI (yetkili sunucu)
 *
 * - Her oyuncunun girdileri sabit 30 Hz adımda, istemcinin tahminde kullandığı
 *   AYNI `stepPlayer` fonksiyonuyla işlenir.
 * - Atışlarda hedefler, atan oyuncunun ekranında gördüğü ana geri sarılır
 *   (gecikme telafisi), sonra ışın testi yapılır. Hasar, ölüm ve skor kararını
 *   yalnızca sunucu verir.
 * - Modlar (bkz. modes.ts): Herkes Tek, Takım Ölüm Maçı, Silah Oyunu, Sadece Bıçak.
 *   Süre dolunca veya öldürme hedefine ulaşılınca skor tablosu ve yeni maç.
 * - Fırlatılan cisimler (el bombası, bıçak) paylaşılan `stepProjectile` ile
 *   sunucuda simüle edilir; patlama ve isabet kararını sunucu verir.
 * - Zırh yelekleri haritada belirli noktalarda durur, alınınca 25 sn sonra geri gelir.
 * - 5'li öldürme serisi: 20 sn radar (tüm rakipler mini haritada).
 */
import { matchMaker, Room, type Client, type CloseCode, type StepContext } from "colyseus";
import { MatchState, Pickup, Player, PlayerInput, REWIND_FIELDS } from "@siper/shared/schema";
import { CollisionWorld, HitPart, newRayHit, rayPlayer, type PlayerHit } from "@siper/shared/physics";
import { EV_FIRE, EV_THROW, eyeHeight, newStepOut, stepPlayer, THROW_GRENADE, isBomb } from "@siper/shared/sim";
import {
  fuseOf, GRENADE_RADIUS, grenadeDamage, KNIFE_LIFETIME, newProjectile, stepProjectile, type Projectile,
} from "@siper/shared/projectile";
import { getMap, MAP_IDS, Mat, PropKind, Surface, surfaceOf } from "@siper/shared/maps/index";
import {
  BACKSTAB_DAMAGE, GRENADE_ID, KNIFE_ID, GRENADES_PER_LIFE, PISTOL_ID, SLOT_KNIFE, SLOT_PRIMARY, SWITCH_TIME, THROWN_KNIFE_DAMAGE, THROWN_KNIFE_ID,
  validPrimary, weaponById,
} from "@siper/shared/weapons";
import { computeDamage, pickSpawn } from "@siper/shared/combat";
import { cleanRoomSettings, MAX_PLAYERS, randomCode, serverById } from "@siper/shared/servers";
import { computeMedals, type MatchStats } from "@siper/shared/medals";
import { bombDamage } from "@siper/shared/bomb";
import { BombRounds } from "./bombRounds.ts";
import { MSG, type HitConfirm, type Hurt, type KillFeed, type Loadout, type ProjEnd, type ShotFx, type ThrowFx } from "@siper/shared/messages";
import {
  AXIS_MAX, MAX_HP, MAX_REWIND_MS, PATCH_INTERVAL_MS, PITCH_LIMIT, PLAYER_HALF_WIDTH, PLAYER_HEIGHT, REGEN_DELAY_SECONDS, REGEN_PER_SECOND, RESPAWN_SECONDS,
  SPAWN_PROTECTION_SECONDS, TICK_RATE,
} from "@siper/shared/constants";

export interface MatchOptions {
  /** Sunucu listesindeki numara 1..10 (aynı numaralı istekler aynı odaya düşer). */
  serverId?: number;
  /** Özel oda: oda kuranın seçtiği arena ("depo" | "sehir" | "col"). */
  map?: string;
  /** Özel oda: maç süresi (dk), öldürme hedefi, oyuncu sınırı, gece, şifre. */
  time?: number;
  kills?: number;
  max?: number;
  night?: boolean;
  password?: string;
  /** Özel oda: oyun modu. */
  mode?: string;
}

/** Odanın listede/arayüzde görünen bilgileri (matchMaker sorgularında kullanılır). */
export interface MatchMetadata {
  serverId: number;
  code: string;
  map: string;
  mode: string;
  /** Şifreli özel oda. */
  locked?: boolean;
}

/** Oda adları: açık sunucular ve kodla girilen özel odalar. */
export const ROOM_PUBLIC = "match";
export const ROOM_PRIVATE = "private";

export interface JoinOptions {
  name?: string;
  /** Ana silah seçimi (PRIMARY_IDS). */
  primary?: number;
  /** Şifreli özel odanın şifresi. */
  password?: string;
  /** Karakter görünümü (forma + ten rengi). */
  look?: unknown;
}

/** Oda sahibinin attığı oyuncunun bağlantı kapanış kodu (istemci "atıldın" yazar). */
export { KICK_CODE } from "@siper/shared/messages";
import { KICK_CODE } from "@siper/shared/messages";
import { packLook, SHIRT_COUNT, validLook } from "@siper/shared/look";
import { CHAT_COOLDOWN_MS, DEFAULT_ICE, RTC_MAX_LEN, validChat } from "@siper/shared/chat";
import { balanceTeam, GUN_LADDER, gunLevelWeapon, modeRules, TEAM_BLUE, TEAM_NONE, TEAM_RED, teamWinner, modeMaxPlayers, type ModeRules } from "@siper/shared/modes";

/**
 * Ses için ağ sunucuları: varsayılan herkese açık STUN; ortam değişkenleriyle
 * TURN (aktarıcı) eklenebilir. TURN, mobil veride/katı ağlarda doğrudan
 * bağlantı kurulamadığında sesi aktarır. Şifre koda yazılmaz:
 * TURN_URL (virgülle birden çok), TURN_USERNAME, TURN_CREDENTIAL.
 */
function iceServers() {
  const list = [...DEFAULT_ICE];
  const url = process.env.TURN_URL?.trim();
  if (url) list.push({ urls: url.split(",").map((u) => u.trim()), username: process.env.TURN_USERNAME, credential: process.env.TURN_CREDENTIAL });
  return list;
}

/** Patlayıcı varilin canı (bir şarjörün birkaç mermisi). */
const BARREL_HP = 40;
/** Patlayan varilin geri gelme süresi (ms). */
const BARREL_RESPAWN_MS = 40 * 1000;
/** Kapının açılması için oyuncunun yaklaşması gereken mesafe (m). */
const DOOR_RADIUS = 1.9;
/** Kimse kalmayınca kapının kapanma gecikmesi (ms). */
const DOOR_CLOSE_MS = 1500;

/** Zırh yeleğinin verdiği zırh. */
export const ARMOR_AMOUNT = 50;
/** Alınan yeleğin geri gelme süresi (ms). */
const PICKUP_RESPAWN_MS = 25 * 1000;
/** Radar (seri ödülü) süresi (ms). */
const RADAR_MS = 20 * 1000;
/** Kaç öldürmelik seride radar verilir (5, 10, 15...). */
const RADAR_STREAK = 5;

/** Açık sunucularda maç süresi (ms). */
const MATCH_MS = 6 * 60 * 1000;
/** Maç sonu skor tablosu süresi (ms). */
const END_MS = 10 * 1000;
/** Özel odada maç sonu: oda sahibi rövanşa basmazsa bu süre sonunda yeni maç (ms). */
const PRIVATE_END_MS = 60 * 1000;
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
  /** Oyuncunun bir sonraki doğuşta alacağı ana silah. */
  private wantPrimary = new Map<string, number>();
  /** Havadaki cisimler (el bombası, bıçak). */
  private projectiles: Projectile[] = [];
  /** Alınmış yeleklerin geri geleceği an (indeks → ms). */
  private pickupBack = new Map<number, number>();
  /** Bu odanın maç süresi (ms). */
  private matchMs = MATCH_MS;
  /** Özel oda şifresi ("" = yok). Ağa gönderilmez. */
  private password = "";
  /** Bu odanın mod kuralları. */
  private rules: ModeRules = modeRules("ffa");
  /** Maç istatistikleri (madalyalar için; oturum kimliği → istatistik). */
  private stats = new Map<string, MatchStats>();
  /** Bomba modu raunt yöneticisi (yalnız bomba modunda). */
  private bombR: BombRounds | null = null;
  /** Oyuncuların "kullan" düğmesini basılı tutup tutmadığı (son girdiye göre). */
  private useHeld = new Map<string, boolean>();

  async onCreate(options: MatchOptions = {}) {
    const isPrivate = this.roomName === ROOM_PRIVATE;
    let serverId = 0, code = "", mapId = "depo", mode = "ffa", serverName = "";

    if (isPrivate) {
      // Özel oda: benzersiz kod üret, oda listelerde ve hızlı oyunda görünmesin
      const taken = new Set((await matchMaker.query({ name: ROOM_PRIVATE })).map((r) => (r.metadata as MatchMetadata | undefined)?.code));
      do { code = randomCode(); } while (taken.has(code));
      await this.setPrivate(true);
      serverName = code;
      // Oda kuranın ayarları (geçersiz değerler varsayılana döner)
      const rs = cleanRoomSettings(options, MAP_IDS);
      mapId = rs.map;
      this.matchMs = rs.time * 60 * 1000;
      this.maxClients = rs.max;
      this.password = rs.password;
      this.state.night = rs.night;
      this.state.weather = rs.weather;
      this.state.locked = rs.password !== "";
      this.state.killLimit = rs.kills;
      mode = rs.mode;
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
      this.state.weather = def.weather;
    }

    this.rules = modeRules(mode);
    const map = getMap(mapId);
    this.world = new CollisionWorld(map);
    if (this.rules.rounds) {
      // Bomba modu: raunt akışı ayrı sınıfta; oda ona doğurma, patlama ve yayın işlemlerini açar
      this.bombR = new BombRounds({
        state: this.state,
        map,
        now: () => this.now(),
        spawnAt: (p, side) => this.spawn(p, side),
        bombBlast: (x, y, z, planter) => this.bombBlast(x, y, z, planter),
        resetRound: () => {
          this.resetProps();
          this.projectiles = [];
          this.pickupBack.clear();
          for (const pk of this.state.pickups) pk.active = true;
        },
        broadcast: (type, msg) => this.broadcast(type, msg),
        endMatch: () => this.endMatch(),
      });
    }
    this.patchRate = PATCH_INTERVAL_MS;

    this.state.mapId = map.id;
    this.state.props = "0".repeat(map.props.length);
    this.state.mode = mode;
    this.state.serverName = serverName;
    this.state.serverId = serverId;
    this.state.code = code;
    if (!isPrivate) this.state.killLimit = mode === "tdm" ? 50 : 30;
    if (this.rules.fixedKills) this.state.killLimit = this.rules.fixedKills;
    // Takım maçı en fazla 5'e 5
    this.maxClients = modeMaxPlayers(mode, this.maxClients);

    for (const pt of map.pickups) {
      const pk = new Pickup();
      pk.x = pt.x; pk.y = pt.y; pk.z = pt.z; pk.kind = 1; pk.active = true;
      this.state.pickups.push(pk);
    }

    // Oyuncu ana silah seçimini değiştirir (bir sonraki doğuşta geçerli)
    this.onMessage(MSG.loadout, (client, m: Loadout) => {
      this.wantPrimary.set(client.sessionId, validPrimary(m?.p));
    });

    // Oda sahibi: oyuncu atma ve rövanş
    this.onMessage(MSG.kick, (client, m: { s?: unknown }) => {
      if (client.sessionId !== this.state.host || typeof m?.s !== "string" || m.s === client.sessionId) return;
      const target = this.clients.getById(m.s);
      if (target) {
        console.log(`[${this.roomId}] oda sahibi ${this.state.players.get(m.s)?.name} adlı oyuncuyu attı`);
        this.kicked.add(m.s);
        target.leave(KICK_CODE);
      }
    });
    this.onMessage(MSG.rematch, (client) => {
      if (client.sessionId === this.state.host && this.state.phase === 1) this.startMatch();
    });

    // Hızlı sohbet: hazır mesajın numarası herkese gider (oyuncu başına bekleme süresiyle)
    this.onMessage(MSG.chat, (client, m: { i?: unknown }) => {
      const i = validChat(m?.i);
      const now = this.now();
      if (i < 0 || !this.state.players.has(client.sessionId)) return;
      if (now - (this.lastChat.get(client.sessionId) ?? -Infinity) < CHAT_COOLDOWN_MS) return;
      this.lastChat.set(client.sessionId, now);
      this.broadcast(MSG.chat, { s: client.sessionId, i });
    });

    // Sesli konuşma: katılanları duyur; bağlantı mesajlarını yalnız hedefe ilet
    this.onMessage(MSG.voice, (client, m: { on?: unknown }) => {
      const on = m?.on === true;
      if (on === this.voice.has(client.sessionId)) return;
      if (on) {
        client.send(MSG.voiceList, { list: [...this.voice], ice: iceServers() });
        this.voice.add(client.sessionId);
      } else {
        this.voice.delete(client.sessionId);
      }
      this.broadcast(MSG.voice, { s: client.sessionId, on }, { except: client });
    });
    this.onMessage(MSG.rtc, (client, m: { to?: unknown; d?: unknown }) => {
      if (typeof m?.to !== "string" || !this.voice.has(client.sessionId) || !this.voice.has(m.to)) return;
      if (JSON.stringify(m.d ?? null).length > RTC_MAX_LEN) return;
      this.clients.getById(m.to)?.send(MSG.rtc, { from: client.sessionId, d: m.d });
    });
    this.onMessage(MSG.talk, (client, m: { on?: unknown }) => {
      if (!this.voice.has(client.sessionId)) return;
      this.broadcast(MSG.talk, { s: client.sessionId, on: m?.on === true }, { except: client });
    });

    this.rewind.attachAll(this.state.players, { fields: [...REWIND_FIELDS] });
    this.setFixedTimestep((ctx) => this.step(ctx), TICK_RATE);
    this.startMatch();

    const meta: MatchMetadata = { serverId, code, map: map.id, mode, locked: this.state.locked };
    await this.setMetadata(meta as never);
    console.log(`[${this.roomId}] oda açıldı: ${isPrivate ? `özel ${code}` : `sunucu ${serverId}`}`);
  }

  /** Şifreli odaya yanlış şifreyle girilemez. */
  onAuth(_client: Client, options: JoinOptions = {}) {
    if (this.password && options.password !== this.password) throw new Error("password");
    return true;
  }

  onJoin(client: Client, options: JoinOptions = {}) {
    const p = new Player();
    p.name = cleanName(options.name);
    // Oyuncunun seçtiği görünüm; seçmediyse sırayla farklı forma rengi
    p.color = validLook(options.look) ? packLook(options.look) : packLook({ shirt: this.colorCounter++ % SHIRT_COUNT, skin: 0 });
    p.team = this.rules.teams ? this.pickTeam() : TEAM_NONE;
    p.seed = Math.floor(Math.random() * 65536);
    this.wantPrimary.set(client.sessionId, validPrimary(options.primary));
    p.primary = validPrimary(options.primary);
    this.state.players.set(client.sessionId, p);
    this.stats.set(client.sessionId, newStats(client.sessionId, p.name));
    // Özel odada ilk giren oda sahibi olur
    if (this.state.code && !this.state.host) this.state.host = client.sessionId;
    this.spawn(p);
    this.bombR?.onJoin(client.sessionId, p);
    client.send(MSG.iceCfg, { servers: iceServers() });
    console.log(`[${this.roomId}] ${p.name} katıldı (${this.clients.length} oyuncu)`);
  }

  /** Takımlı modda yeni gelenin takımı: kalabalık olmayan taraf. */
  private pickTeam(): number {
    let blue = 0, red = 0;
    for (const [, o] of this.state.players) { if (o.team === TEAM_BLUE) blue++; else if (o.team === TEAM_RED) red++; }
    return balanceTeam(blue, red);
  }

  /** İki oyuncu takım arkadaşı mı? (takımsız modda hiç kimse) */
  private mates(a: string, b: string): boolean {
    if (!this.rules.teams || a === b) return false;
    const pa = this.state.players.get(a), pb = this.state.players.get(b);
    return !!pa && !!pb && pa.team !== TEAM_NONE && pa.team === pb.team;
  }

  /** Son hızlı sohbet anı (oyuncu başına). */
  private lastChat = new Map<string, number>();
  /** Sesli konuşmadaki oyuncular. */
  private voice = new Set<string>();

  /** Oda sahibinin attığı oyuncular (yeniden bağlanma hakkı yok). */
  private kicked = new Set<string>();

  onDrop(client: Client, code: CloseCode) {
    // Atılan oyuncu geri dönemez: hemen tamamen çıkarılır.
    if (code === KICK_CODE || this.kicked.has(client.sessionId)) {
      this.kicked.delete(client.sessionId);
      this.onLeave(client, code);
      return;
    }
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
    this.bombR?.onGone(client.sessionId, p);
    this.useHeld.delete(client.sessionId);
    this.wantPrimary.delete(client.sessionId);
    this.stats.delete(client.sessionId);
    this.lastChat.delete(client.sessionId);
    if (this.voice.delete(client.sessionId)) this.broadcast(MSG.voice, { s: client.sessionId, on: false });
    this.state.players.delete(client.sessionId);
    this.bombR?.checkEnd();
    // Oda sahibi çıktıysa sahiplik odadaki bir sonraki oyuncuya geçer
    if (this.state.host === client.sessionId) {
      const next = [...this.state.players.keys()][0] ?? "";
      this.state.host = next;
    }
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
    this.state.phaseEndsAt = this.now() + this.matchMs;
    this.state.medals = "";
    this.state.score1 = 0;
    this.state.score2 = 0;
    this.resetProps();
    for (const [sid, p] of this.state.players) this.stats.set(sid, newStats(sid, p.name));
    for (const [, p] of this.state.players) {
      p.kills = 0;
      p.deaths = 0;
      p.streak = 0;
      p.radarUntil = 0;
      this.spawn(p);
    }
    this.projectiles = [];
    this.pickupBack.clear();
    for (const pk of this.state.pickups) pk.active = true;
    // Bomba modu: raunt 1'den, herkes kendi tarafında
    this.bombR?.startMatch();
  }

  private endMatch() {
    let best: Player | undefined;
    for (const [, p] of this.state.players) {
      if (!best || p.kills > best.kills || (p.kills === best.kills && p.deaths < best.deaths)) best = p;
    }
    this.state.phase = 1;
    this.state.winner = this.rules.teams ? teamWinner(this.state.score1, this.state.score2) : best?.name ?? "";
    this.state.phaseEndsAt = this.now() + (this.state.code ? PRIVATE_END_MS : END_MS);
    // Madalyalar: skor tablosundaki öldürme/ölüm ile maç boyu toplanan istatistikler
    const list: MatchStats[] = [];
    for (const [sid, p] of this.state.players) {
      const st = this.stats.get(sid) ?? newStats(sid, p.name);
      list.push({ ...st, name: p.name, kills: p.kills, deaths: p.deaths });
    }
    this.state.medals = JSON.stringify(computeMedals(list));
  }

  /**
   * Oyuncuyu güvenli bir doğuş noktasına koyar, canını ve mermisini doldurur.
   * `side`: doğuş tarafı (bomba modunda takım değil saldırı/savunma rolü belirler).
   */
  private spawn(p: Player, side: number = p.team) {
    const others: Array<{ x: number; z: number }> = [];
    for (const [, o] of this.state.players) if (o !== p && o.alive) others.push({ x: o.x, z: o.z });
    const sp = pickSpawn(this.world.map, others, side, Math.random);
    const sid = [...this.state.players.entries()].find(([, o]) => o === p)?.[0] ?? "";
    p.primary = this.wantPrimary.get(sid) ?? p.primary;
    const w = weaponById(p.primary);
    const pistol = weaponById(PISTOL_ID);
    p.x = sp.x; p.y = sp.y; p.z = sp.z;
    p.vx = 0; p.vy = 0; p.vz = 0;
    p.yaw = sp.yaw; p.pitch = 0;
    p.grounded = true;
    p.crouch = 0;
    p.slot = SLOT_PRIMARY;
    p.weapon = w.id;
    p.ammoP = w.mag; p.resP = w.reserve;
    p.ammoS = pistol.mag; p.resS = pistol.reserve;
    p.gren = this.rules.grenades ? GRENADES_PER_LIFE : 0;
    // Sis ve flaş: el bombası olan modlarda birer tane
    p.smoke = p.flash = this.rules.grenades ? 1 : 0;
    p.knifeCd = 0;
    p.lock = this.rules.lockWeapon;
    p.armor = 0;
    p.reloadT = 0; p.fireCd = 0; p.spray = 0; p.trig = false; p.ads = false;
    p.hp = MAX_HP;
    p.alive = true;
    p.frz = false;
    p.act = 0;
    p.actT = 0;
    // Mod silahı: Silah Oyunu seviyedeki silah, Sadece Bıçak bıçak
    if (this.state.mode === "gungame") this.giveWeapon(p, gunLevelWeapon(p.kills));
    else if (this.state.mode === "knife") this.giveWeapon(p, KNIFE_ID);
    p.protUntil = this.now() + SPAWN_PROTECTION_SECONDS * 1000;
  }

  /** Elde tek silah (kilitli modlar): bıçaksa bıçak yuvası, değilse ana yuva; mermi dolu. */
  private giveWeapon(p: Player, id: number) {
    const w = weaponById(id);
    p.reloadT = 0; p.spray = 0; p.ads = false;
    if (id === KNIFE_ID) {
      p.slot = SLOT_KNIFE;
      p.ammoP = 0; p.resP = 0;
    } else {
      p.slot = SLOT_PRIMARY;
      p.primary = id;
      p.ammoP = w.mag; p.resP = w.reserve;
    }
    p.ammoS = 0; p.resS = 0;
    p.weapon = id;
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
          this.useHeld.set(sid, cmd.use);
          stepPlayer(p, cmd, ctx.dt, this.world, this.stepOut);
          if (this.stepOut.events & EV_FIRE) this.handleShot(sid, p, now);
          if (this.stepOut.events & EV_THROW) this.handleThrow(sid);
        }
      }
      // Haritadan düşme
      if (p.alive && p.y < KILL_Y) this.kill(p, sid, "", 0, false, now);
      // Yeniden doğma
      if (!p.alive && playing && now >= p.respawnAt) this.spawn(p);
      // Can yenilenmesi: son hasardan REGEN_DELAY sn sonra yavaşça dolar
      // (Bomba modunda can yenilenmez)
      if (p.alive && !this.rules.rounds && p.hp < MAX_HP && now - (this.lastHurt.get(p) ?? -Infinity) >= REGEN_DELAY_SECONDS * 1000) {
        const acc = (this.regenAcc.get(p) ?? 0) + REGEN_PER_SECOND * ctx.dt;
        const whole = Math.floor(acc);
        if (whole > 0) p.hp = Math.min(MAX_HP, p.hp + whole);
        this.regenAcc.set(p, acc - whole);
      }
    }

    this.stepProjectiles(ctx.dt, now);
    if (playing) this.stepPickups(now);
    this.stepProps(now);

    // Bomba modu: raunt zamanlayıcıları, kurma/imha
    this.bombR?.step(ctx.dt, this.useHeld);

    // Maç zamanlayıcısı (bomba modunda maç süresi yok: raunt yöneticisi bitirir)
    if (now >= this.state.phaseEndsAt) {
      if (!playing) this.startMatch();
      else if (!this.bombR) this.endMatch();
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
    const backstab = new Set<string>();
    const propDamage = new Map<number, number>();

    for (let i = 0; i < out.pellets; i++) {
      const dx = out.dirs[i * 3], dy = out.dirs[i * 3 + 1], dz = out.dirs[i * 3 + 2];
      let bestT = w.range;
      let surface: number = -1;
      let nAxis = 0;
      let propHit = -1;
      if (this.world.raycast(out.ox, out.oy, out.oz, dx, dy, dz, w.range, this.rayHit)) {
        bestT = this.rayHit.t;
        surface = surfaceOf(this.world.mats[this.rayHit.box] as Mat);
        propHit = this.world.propOf[this.rayHit.box];
        nAxis = this.rayHit.nx !== 0 ? (this.rayHit.nx > 0 ? 1 : 2) : this.rayHit.ny !== 0 ? (this.rayHit.ny > 0 ? 3 : 4) : (this.rayHit.nz > 0 ? 5 : 6);
      }
      let victimId = "";
      let part: HitPart = HitPart.None;
      for (const [vid, v] of this.state.players) {
        // Takım arkadaşı mermiyi durdurmaz (içinden geçer)
        if (vid === shooterId || !v.alive || this.mates(shooterId, vid)) continue;
        const vx = seen.value(v, "x"), vy = seen.value(v, "y"), vz = seen.value(v, "z"), vc = seen.value(v, "crouch");
        if (rayPlayer(out.ox, out.oy, out.oz, dx, dy, dz, vx, vy, vz, vc, bestT, this.playerHit)) {
          bestT = this.playerHit.t;
          victimId = vid;
          part = this.playerHit.part;
        }
      }
      // Bıçak: ışın ıskaladıysa önündeki koniye bak (telefonda tam nişan zor)
      if (!victimId && w.melee) {
        const near = this.meleeAssist(shooterId, shooter, seen);
        if (near) { victimId = near.id; part = HitPart.Body; bestT = near.dist; }
      }
      if (victimId) {
        let dmg = computeDamage(w, part, bestT);
        if (w.melee) {
          const v = this.state.players.get(victimId)!;
          if (isBehind(v.yaw, v.x, v.z, shooter.x, shooter.z)) { dmg = BACKSTAB_DAMAGE; backstab.add(victimId); }
        }
        const acc = damageTo.get(victimId) ?? { dmg: 0, head: false };
        acc.dmg += dmg;
        acc.head ||= part === HitPart.Head;
        damageTo.set(victimId, acc);
        surface = Surface.Flesh;
        nAxis = 0;
      } else if (propHit >= 0) {
        propDamage.set(propHit, (propDamage.get(propHit) ?? 0) + computeDamage(w, HitPart.Body, bestT));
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
      this.damage(vid, dmg, shooterId, w.id, head, shooter.x, shooter.z, now, backstab.has(vid));
    }
    for (const [prop, dmg] of propDamage) this.hitProp(prop, dmg, shooterId, now);
  }

  // -------------------------------------------------------------------------
  // Etkileşimli eşyalar: cam, patlayıcı varil, kapı
  // -------------------------------------------------------------------------

  /** Varillerin kalan canı (eşya indisi → can). */
  private barrelHp = new Map<number, number>();
  /** Patlayan varilin geri geleceği an. */
  private barrelBack = new Map<number, number>();
  /** Kapının yanında en son oyuncu görülen an (kapanma gecikmesi için). */
  private doorSeen = new Map<number, number>();

  /** Eşyanın durumunu hem çarpışma dünyasına hem odanın durumuna yazar. */
  private setProp(i: number, state: number) {
    if (this.world.propState[i] === state) return;
    this.world.setProp(i, state);
    const s = this.state.props;
    this.state.props = s.slice(0, i) + String(state) + s.slice(i + 1);
  }

  /** Maç başı: camlar takılır, variller yerine konur, kapılar kapanır. */
  private resetProps() {
    this.world.map.props.forEach((_pd, i) => this.setProp(i, 0));
    this.barrelHp.clear();
    this.barrelBack.clear();
  }

  /** Kurşun/patlama bir eşyaya isabet etti. */
  private hitProp(i: number, dmg: number, attackerId: string, now: number) {
    const pd = this.world.map.props[i];
    if (!pd || this.world.propState[i] !== 0) return;
    if (pd.kind === PropKind.Glass) {
      this.setProp(i, 1);
    } else if (pd.kind === PropKind.Barrel) {
      const hp = (this.barrelHp.get(i) ?? BARREL_HP) - dmg;
      this.barrelHp.set(i, hp);
      if (hp <= 0) this.explodeBarrel(i, attackerId, now);
    }
  }

  private explodeBarrel(i: number, attackerId: string, now: number) {
    const b = this.world.map.props[i].box;
    this.setProp(i, 1);
    this.barrelHp.delete(i);
    this.barrelBack.set(i, now + BARREL_RESPAWN_MS);
    const x = (b.min[0] + b.max[0]) / 2, y = b.min[1] + 0.5, z = (b.min[2] + b.max[2]) / 2;
    this.broadcast(MSG.blast, { x: round2(x), y: round2(y), z: round2(z) });
    this.blast(x, y, z, attackerId, now);
  }

  /** Kapılar yaklaşınca açılır; kimse kalmayınca (ve kapının yerinde kimse yokken) kapanır. Variller geri gelir. */
  private stepProps(now: number) {
    const props = this.world.map.props;
    for (let i = 0; i < props.length; i++) {
      const pd = props[i];
      if (pd.kind === PropKind.Door) {
        const b = pd.box;
        const cx = (b.min[0] + b.max[0]) / 2, cz = (b.min[2] + b.max[2]) / 2;
        let near = false;
        for (const [, p] of this.state.players) {
          if (p.alive && Math.hypot(p.x - cx, p.z - cz) < DOOR_RADIUS && Math.abs(p.y - b.min[1]) < 2) { near = true; break; }
        }
        if (near) {
          this.doorSeen.set(i, now);
          this.setProp(i, 1);
        } else if (this.world.propState[i] === 1 && now - (this.doorSeen.get(i) ?? 0) > DOOR_CLOSE_MS && !this.boxOccupied(pd.box)) {
          this.setProp(i, 0);
        }
      } else if (pd.kind === PropKind.Barrel && this.world.propState[i] === 1) {
        if (now >= (this.barrelBack.get(i) ?? Infinity) && !this.boxOccupied(pd.box)) {
          this.barrelBack.delete(i);
          this.setProp(i, 0);
        }
      }
    }
  }

  /** Kutunun içinde (veya çok yakınında) bir oyuncu var mı? */
  private boxOccupied(b: { min: number[]; max: number[] }): boolean {
    const hw = PLAYER_HALF_WIDTH + 0.05;
    for (const [, p] of this.state.players) {
      if (!p.alive) continue;
      if (p.x + hw <= b.min[0] || p.x - hw >= b.max[0]) continue;
      if (p.z + hw <= b.min[2] || p.z - hw >= b.max[2]) continue;
      if (p.y + PLAYER_HEIGHT <= b.min[1] || p.y >= b.max[1]) continue;
      return true;
    }
    return false;
  }

  /**
   * Hasar verir: önce zırhtan düşer, kalan candan. Doğuş korumasında etkisiz.
   * Atana isabet onayı, vurulana yön bilgisi gider; ölürse öldürme işlenir.
   */
  private damage(vid: string, dmg: number, attackerId: string, weapon: number, head: boolean, fromX: number, fromZ: number, now: number, backstab = false) {
    const v = this.state.players.get(vid);
    if (!v || !v.alive || dmg <= 0) return;
    if (now < v.protUntil) return; // doğuş koruması
    if (this.mates(attackerId, vid)) return; // takım arkadaşına hasar yok
    const absorbed = Math.min(v.armor, dmg);
    if (attackerId && attackerId !== vid) {
      const st = this.stats.get(attackerId);
      if (st) st.damage += Math.min(dmg, v.hp + v.armor);
    }
    v.armor -= absorbed;
    const rest = dmg - absorbed;
    const killed = rest >= v.hp;
    v.hp = killed ? 0 : v.hp - rest;
    this.lastHurt.set(v, now);
    this.regenAcc.set(v, 0);
    if (attackerId && attackerId !== vid) {
      const confirm: HitConfirm = { d: dmg, h: head, k: killed };
      this.clients.get(attackerId)?.send(MSG.hit, confirm);
    }
    const hurt: Hurt = { d: dmg, x: round2(fromX), z: round2(fromZ) };
    this.clients.get(vid)?.send(MSG.hurt, hurt);
    if (killed) this.kill(v, vid, attackerId, weapon, head, now, backstab);
  }

  /** Bıçak yardımı: 2 m içinde, nişanın ±35° konisinde, görüş hattındaki en yakın rakip. */
  private meleeAssist(shooterId: string, shooter: Player, seen: { value(p: Player, f: "x" | "y" | "z" | "crouch"): number }): { id: string; dist: number } | null {
    const out = this.stepOut;
    const fx = out.dirs[0], fz = out.dirs[2];
    const fl = Math.hypot(fx, fz) || 1;
    let best: { id: string; dist: number } | null = null;
    for (const [vid, v] of this.state.players) {
      if (vid === shooterId || !v.alive || this.mates(shooterId, vid)) continue;
      const vx = seen.value(v, "x"), vy = seen.value(v, "y"), vz = seen.value(v, "z");
      const dx = vx - shooter.x, dz = vz - shooter.z;
      const d = Math.hypot(dx, dz);
      if (d > 2.0 || d < 1e-3 || Math.abs(vy - shooter.y) > 1.4) continue;
      if ((dx * fx + dz * fz) / (d * fl) < Math.cos(35 * Math.PI / 180)) continue;
      const cy = vy + 1.0;
      const ddy = cy - out.oy;
      const len = Math.hypot(dx, ddy, dz);
      if (this.world.raycast(out.ox, out.oy, out.oz, dx / len, ddy / len, dz / len, len, this.rayHit)) continue;
      if (!best || d < best.dist) best = { id: vid, dist: d };
    }
    return best;
  }

  /** Fırlatma: cismi oluştur, diğer oyunculara bildir. */
  private handleThrow(ownerId: string) {
    const o = this.stepOut;
    const id = `${ownerId}:${o.throwId}`;
    this.projectiles.push(newProjectile(id, ownerId, o.throwKind, o.tx, o.ty, o.tz, o.tvx, o.tvy, o.tvz));
    const fx: ThrowFx = { i: id, k: o.throwKind, s: ownerId, o: [o.tx, o.ty, o.tz], v: [o.tvx, o.tvy, o.tvz] };
    const owner = this.clients.get(ownerId);
    this.broadcast(MSG.throw, fx, owner ? { except: owner } : undefined);
  }

  /** Cisimleri ilerletir: bıçak isabeti, el bombası patlaması. */
  private stepProjectiles(dt: number, now: number) {
    if (this.projectiles.length === 0) return;
    const keep: Projectile[] = [];
    for (const pr of this.projectiles) {
      const px = pr.x, py = pr.y, pz = pr.z;
      stepProjectile(pr, dt, this.world);
      if (isBomb(pr.kind)) {
        if (pr.age >= fuseOf(pr.kind)) {
          if (pr.kind === THROW_GRENADE) this.explode(pr, now);
          // Sis/flaş hasar vermez: yalnızca herkese "patladı" bildirilir, etkisini istemci hesaplar
          else this.broadcast(MSG.projEnd, { i: pr.id, k: pr.kind, x: round2(pr.x), y: round2(pr.y), z: round2(pr.z) } satisfies ProjEnd);
          continue;
        }
      } else {
        // Bıçak: bu adımda kat ettiği yol bir oyuncuya değdi mi?
        if (pr.x !== px || pr.y !== py || pr.z !== pz) {
          const hit = this.knifeHit(pr, px, py, pz);
          if (hit) {
            this.damage(hit, THROWN_KNIFE_DAMAGE, pr.owner, THROWN_KNIFE_ID, false, px, pz, now);
            const end: ProjEnd = { i: pr.id, k: pr.kind, x: round2(pr.x), y: round2(pr.y), z: round2(pr.z) };
            this.broadcast(MSG.projEnd, end);
            continue;
          }
        }
        if (pr.age >= KNIFE_LIFETIME) continue;
      }
      keep.push(pr);
    }
    this.projectiles = keep;
  }

  /** Bıçağın son adımdaki yolu (önceki konum → şimdiki) bir oyuncuyu kesiyor mu? */
  private knifeHit(pr: Projectile, px: number, py: number, pz: number): string {
    const dx = pr.x - px, dy = pr.y - py, dz = pr.z - pz;
    const len = Math.hypot(dx, dy, dz);
    if (len < 1e-4) return "";
    let best = "", bestT = len;
    for (const [vid, v] of this.state.players) {
      // Atıştan hemen sonra atanın kendi gövdesine çarpmasın
      if (!v.alive || (vid === pr.owner && pr.age < 0.3) || this.mates(pr.owner, vid)) continue;
      if (rayPlayer(px, py, pz, dx / len, dy / len, dz / len, v.x, v.y, v.z, v.crouch, bestT, this.playerHit)) {
        bestT = this.playerHit.t;
        best = vid;
      }
    }
    return best;
  }

  /** El bombası patlaması. */
  private explode(pr: Projectile, now: number) {
    const end: ProjEnd = { i: pr.id, k: pr.kind, x: round2(pr.x), y: round2(pr.y), z: round2(pr.z) };
    this.broadcast(MSG.projEnd, end);
    this.blast(pr.x, pr.y + 0.15, pr.z, pr.owner, now);
  }

  /**
   * Patlama (el bombası veya varil): yarıçap içindeki ve duvar arkasında olmayan
   * herkese hasar; yakındaki camlar kırılır, variller zincirleme patlar.
   */
  private blast(ex: number, ey: number, ez: number, owner: string, now: number) {
    for (const [vid, v] of this.state.players) {
      if (!v.alive) continue;
      // Gövde ortası ve kafa: biri görünüyorsa hasar alır
      let best = Infinity;
      for (const hy of [0.9, eyeHeight(v.crouch)]) {
        const dx = v.x - ex, dy = v.y + hy - ey, dz = v.z - ez;
        const d = Math.hypot(dx, dy, dz);
        if (d >= GRENADE_RADIUS) continue;
        if (d > 0.05 && this.world.raycast(ex, ey, ez, dx / d, dy / d, dz / d, d, this.rayHit)) continue;
        best = Math.min(best, d);
      }
      if (best === Infinity) continue;
      let dmg = grenadeDamage(best);
      if (vid === owner) dmg = Math.round(dmg * 0.5); // kendine yarı hasar
      this.damage(vid, dmg, owner, GRENADE_ID, false, ex, ez, now);
    }
    // Eşyalar: camlar ve variller (eşya kutusunun en yakın noktasına uzaklık)
    this.world.map.props.forEach((pd, i) => {
      if (this.world.propState[i] !== 0 || pd.kind === PropKind.Door) return;
      const b = pd.box;
      const d = Math.hypot(
        Math.max(b.min[0] - ex, 0, ex - b.max[0]),
        Math.max(b.min[1] - ey, 0, ey - b.max[1]),
        Math.max(b.min[2] - ez, 0, ez - b.max[2]),
      );
      if (d < GRENADE_RADIUS * 0.6) this.hitProp(i, grenadeDamage(d), owner, now);
    });
  }

  /**
   * Kurulu bombanın patlaması: duvar arkası dahil, mesafeye göre büyük hasar.
   * Savunanlar bombayı kurana, saldıranlar "dünya"ya ölmüş sayılır (takım arkadaşı korumasına takılmasın).
   */
  private bombBlast(ex: number, ey: number, ez: number, planter: string) {
    const now = this.now();
    for (const [vid, v] of this.state.players) {
      if (!v.alive) continue;
      const d = Math.hypot(v.x - ex, v.y + 0.9 - ey, v.z - ez);
      const dmg = bombDamage(d);
      if (dmg <= 0) continue;
      v.protUntil = 0;
      const by = planter && !this.mates(planter, vid) && planter !== vid ? planter : "";
      this.damage(vid, dmg, by, GRENADE_ID, false, ex, ez, now);
    }
  }

  /** Zırh yelekleri: üstünden geçen (zırhı dolu olmayan) oyuncu alır. */
  private stepPickups(now: number) {
    this.state.pickups.forEach((pk, i) => {
      if (!pk.active) {
        if (now >= (this.pickupBack.get(i) ?? 0)) pk.active = true;
        return;
      }
      for (const [, p] of this.state.players) {
        if (!p.alive || p.armor >= ARMOR_AMOUNT) continue;
        if (Math.hypot(p.x - pk.x, p.z - pk.z) < 1.1 && Math.abs(p.y - pk.y) < 1.2) {
          p.armor = ARMOR_AMOUNT;
          pk.active = false;
          this.pickupBack.set(i, now + PICKUP_RESPAWN_MS);
          break;
        }
      }
    });
  }

  /** Ölüm: skor, seri, öldürme akışı, yeniden doğma zamanı. */
  private kill(victim: Player, victimId: string, killerId: string, weapon: number, head: boolean, now: number, backstab = false) {
    victim.alive = false;
    victim.hp = 0;
    victim.deaths += 1;
    victim.streak = 0;
    // Bomba modunda raunt bitene kadar doğulmaz
    victim.respawnAt = this.rules.rounds ? Number.MAX_SAFE_INTEGER : now + RESPAWN_SECONDS * 1000;
    let streak = 0;
    const killer = killerId ? this.state.players.get(killerId) : undefined;
    if (killer && killer !== victim) {
      killer.kills += 1;
      killer.streak = Math.min(255, killer.streak + 1);
      streak = killer.streak;
      const st = this.stats.get(killerId);
      if (st) {
        st.bestStreak = Math.max(st.bestStreak, streak);
        if (head) st.headshots += 1;
        if (weapon === GRENADE_ID) st.grenadeKills += 1;
        if (weapon === THROWN_KNIFE_ID || weapon === KNIFE_ID) st.knifeKills += 1;
      }
      if (streak % RADAR_STREAK === 0) killer.radarUntil = now + RADAR_MS;
      if (this.rules.rounds) {
        // Bomba modunda skor rauntlarla: öldürme takım skoruna eklenmez
      } else if (this.rules.teams) {
        // Takım skoru; hedefe ulaşan takım kazanır
        if (killer.team === TEAM_BLUE) this.state.score1 += 1; else if (killer.team === TEAM_RED) this.state.score2 += 1;
        if (this.state.phase === 0 && Math.max(this.state.score1, this.state.score2) >= this.state.killLimit) this.endMatch();
      } else if (this.state.phase === 0 && killer.kills >= this.state.killLimit) {
        this.endMatch();
      } else if (this.state.mode === "gungame" && killer.alive) {
        // Silah Oyunu: sıradaki silah hemen ele gelir
        this.giveWeapon(killer, gunLevelWeapon(killer.kills));
        killer.fireCd = SWITCH_TIME;
      }
    }
    const feed: KillFeed = { k: killerId, v: victimId, w: weapon, h: head, st: streak, b: backstab };
    this.broadcast(MSG.kill, feed);
    if (this.bombR) {
      this.bombR.onGone(victimId, victim);
      this.bombR.checkEnd(now);
    }
  }
}

function newStats(sid: string, name: string): MatchStats {
  return { sid, name, kills: 0, deaths: 0, headshots: 0, bestStreak: 0, grenadeKills: 0, knifeKills: 0, damage: 0 };
}

/** Saldıran kurbanın arkasında mı? (kurbanın baktığı yönün ters yarısında, ~±60°) */
function isBehind(victimYaw: number, vx: number, vz: number, ax: number, az: number): boolean {
  const fx = -Math.sin(victimYaw), fz = -Math.cos(victimYaw);
  const dx = ax - vx, dz = az - vz;
  const d = Math.hypot(dx, dz);
  if (d < 1e-3) return false;
  return (fx * dx + fz * dz) / d < -0.5;
}

function round2(v: number): number {
  return Math.round(v * 100) / 100;
}
