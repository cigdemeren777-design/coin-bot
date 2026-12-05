/**
 * BOMBA MODU: raunt akışı (sunucu tarafı).
 *
 * MatchRoom bu sınıfı yalnız "bomb" modunda kullanır. Kurallar ve sabitler
 * `@siper/shared/bomb` içindedir; burada zamanlama, bomba taşıma/düşürme,
 * kurma/imha ilerlemesi ve raunt sonucu işlenir.
 *
 * Akış: bekleme (FREEZE_MS, kimse yürüyemez) → oyun (ROUND_MS) → [bomba kuruldu
 * (BOMB_TIMER_MS)] → raunt sonu (ROUND_END_MS) → sonraki raunt ... 5 raunt
 * kazanan maçı alır; 4. rauntun sonunda taraflar değişir.
 */
import type { MatchState, Player } from "@siper/shared/schema";
import type { MapDef } from "@siper/shared/maps/index";
import { MSG, type BombEvent } from "@siper/shared/messages";
import { TEAM_BLUE, TEAM_NONE, TEAM_RED } from "@siper/shared/modes";
import {
  ACT_DEFUSE, ACT_MAX_SPEED, ACT_NONE, ACT_PLANT, attackTeam, BOMB_CARRIED, BOMB_DEFUSED, BOMB_DROPPED, BOMB_EXPLODED,
  BOMB_PLANTED, BOMB_TIMER_MS, DEFUSE_RANGE, DEFUSE_TIME, FREEZE_MS, HALF_ROUND, PICKUP_RANGE, PLANT_TIME, ROUND_END_MS,
  ROUND_MS, ROUNDS_TO_WIN, roundResult, RP_END, RP_FREEZE, RP_LIVE, RP_PLANTED, siteAt, spawnSide, WHY_BOOM,
} from "@siper/shared/bomb";

/** MatchRoom'un bu sınıfa açtığı işlemler. */
export interface BombHost {
  readonly state: MatchState;
  readonly map: MapDef;
  now(): number;
  /** Oyuncuyu verilen taraftaki doğuş noktalarından birine doğurur. */
  spawnAt(p: Player, side: 1 | 2): void;
  /** Kurulu bomba patladı: çevresine hasar. `planter`: kuran (savunanları o öldürmüş sayılır). */
  bombBlast(x: number, y: number, z: number, planter: string): void;
  /** Raunt başı temizlik: eşyalar, havadaki cisimler. */
  resetRound(): void;
  broadcast(type: string, msg: unknown): void;
  endMatch(): void;
}

export class BombRounds {
  /** Bombayı kuran (patlamada öldürülenler ona yazılır). */
  private planter = "";

  constructor(private host: BombHost) {}

  private get st(): MatchState { return this.host.state; }

  /** Maç başı: skorlar sıfır, ilk raunt. */
  startMatch(): void {
    this.st.round = 0;
    this.st.score1 = 0;
    this.st.score2 = 0;
    this.startRound();
  }

  /** Yeni raunt: herkes kendi tarafında doğar, bekleme başlar, bomba bir saldırana verilir. */
  private startRound(): void {
    const st = this.st, now = this.host.now();
    st.round += 1;
    const atk = attackTeam(st.round);
    if (st.round === HALF_ROUND + 1) this.event({ e: "half" });
    st.atk = atk;
    st.rphase = RP_FREEZE;
    st.phaseEndsAt = now + FREEZE_MS;
    st.rWin = 0;
    st.rWhy = 0;
    st.bSite = -1;
    this.planter = "";
    this.host.resetRound();
    const attackers: string[] = [];
    for (const [sid, p] of st.players) {
      if (p.team === TEAM_NONE) continue;
      this.host.spawnAt(p, spawnSide(p.team, atk));
      p.frz = true;
      p.act = ACT_NONE;
      p.actT = 0;
      if (p.team === atk) attackers.push(sid);
    }
    // Bomba: rastgele bir saldırana (saldıran yoksa saldırı tarafının ilk doğuşunda yerde durur)
    st.bomb = BOMB_CARRIED;
    st.carrier = attackers.length ? attackers[Math.floor(Math.random() * attackers.length)] : "";
    if (!st.carrier) {
      const sp = this.host.map.spawns.find((s) => s.team === 2) ?? this.host.map.spawns[0];
      this.drop(sp.x, sp.y, sp.z);
    }
    this.event({ e: "round", r: st.round, a: atk });
  }

  /** Raunt ortasında gelen oyuncu: beklemedeyse hemen doğar, değilse raunt sonuna kadar izler. */
  onJoin(sid: string, p: Player): void {
    const st = this.st;
    if (st.phase === 0 && st.rphase === RP_FREEZE) {
      this.host.spawnAt(p, spawnSide(p.team, st.atk));
      p.frz = true;
      // Raunt boş odada başladıysa bomba yerde bekliyor: ilk gelen saldırana verilir
      if (p.team === st.atk && st.bomb === BOMB_DROPPED && !st.carrier) { st.bomb = BOMB_CARRIED; st.carrier = sid; }
    } else {
      p.alive = false;
      p.hp = 0;
      p.respawnAt = Number.MAX_SAFE_INTEGER;
    }
  }

  /** Oyuncu öldü ya da çıktı: bomba ondaysa yere düşer. */
  onGone(sid: string, p: Player | undefined): void {
    if (p) { p.act = ACT_NONE; p.actT = 0; }
    if (this.st.bomb === BOMB_CARRIED && this.st.carrier === sid) {
      if (p) this.drop(p.x, p.y, p.z);
      else this.drop(this.st.bx, this.st.by, this.st.bz);
      this.event({ e: "drop", s: sid });
    }
  }

  private drop(x: number, y: number, z: number): void {
    const st = this.st;
    st.bomb = BOMB_DROPPED;
    st.carrier = "";
    st.bx = x; st.by = y; st.bz = z;
  }

  private event(ev: BombEvent): void {
    this.host.broadcast(MSG.bomb, ev);
  }

  /**
   * Her sabit adımda: evre zamanlayıcıları, bombayı alma, kurma/imha ilerlemesi, raunt sonucu.
   * `use`: oyuncunun "kullan" düğmesini basılı tutup tutmadığı.
   */
  step(dt: number, use: ReadonlyMap<string, boolean>): void {
    const st = this.st, now = this.host.now();
    if (st.phase !== 0) return;

    if (st.rphase === RP_END) {
      if (now >= st.phaseEndsAt) {
        if (Math.max(st.score1, st.score2) >= ROUNDS_TO_WIN) this.host.endMatch();
        else this.startRound();
      }
      return;
    }
    if (st.rphase === RP_FREEZE) {
      if (now < st.phaseEndsAt) return;
      st.rphase = RP_LIVE;
      st.phaseEndsAt = now + ROUND_MS;
      for (const [, p] of st.players) p.frz = false;
    }

    // Taşıyan bomba haritayla birlikte hareket eder (düşerse bu konumda kalır)
    const carrier = st.bomb === BOMB_CARRIED ? st.players.get(st.carrier) : undefined;
    if (carrier) { st.bx = carrier.x; st.by = carrier.y; st.bz = carrier.z; }

    for (const [sid, p] of st.players) {
      if (!p.alive) continue;
      const atk = p.team === st.atk;
      // Yerdeki bombayı üstünden geçen saldıran alır
      if (atk && st.bomb === BOMB_DROPPED && Math.hypot(p.x - st.bx, p.z - st.bz) < PICKUP_RANGE && Math.abs(p.y - st.by) < 1.5) {
        st.bomb = BOMB_CARRIED;
        st.carrier = sid;
        this.event({ e: "pick", s: sid });
      }
      const holding = use.get(sid) === true && p.grounded && Math.hypot(p.vx, p.vz) <= ACT_MAX_SPEED;
      let act = ACT_NONE;
      if (holding && atk && st.bomb === BOMB_CARRIED && st.carrier === sid && st.rphase === RP_LIVE && siteAt(this.host.map, p.x, p.y, p.z) >= 0) act = ACT_PLANT;
      if (holding && !atk && st.bomb === BOMB_PLANTED && Math.hypot(p.x - st.bx, p.z - st.bz) < DEFUSE_RANGE && Math.abs(p.y - st.by) < 1.8) act = ACT_DEFUSE;
      if (act !== p.act) p.actT = 0;
      p.act = act;
      if (act === ACT_NONE) continue;
      p.actT = Math.min(1, p.actT + dt / (act === ACT_PLANT ? PLANT_TIME : DEFUSE_TIME));
      if (p.actT < 1) continue;
      p.act = ACT_NONE;
      p.actT = 0;
      if (act === ACT_PLANT) {
        st.bomb = BOMB_PLANTED;
        st.carrier = "";
        st.bx = p.x; st.by = p.y; st.bz = p.z;
        st.bSite = siteAt(this.host.map, p.x, p.y, p.z);
        this.planter = sid;
        st.rphase = RP_PLANTED;
        st.phaseEndsAt = now + BOMB_TIMER_MS;
        this.event({ e: "plant", s: sid, site: st.bSite });
      } else {
        st.bomb = BOMB_DEFUSED;
        this.event({ e: "defuse", s: sid });
      }
    }

    // Kurulu bombanın süresi doldu: patlama
    const boomDue = st.bomb === BOMB_PLANTED && now >= st.phaseEndsAt;
    if (boomDue) {
      st.bomb = BOMB_EXPLODED;
      this.event({ e: "boom", x: st.bx, y: st.by, z: st.bz });
      // Önce raunt sonucu (patlamada ölenler ikinci kez "eleme" sonucu doğurmasın), sonra hasar
      this.finish(st.atk, WHY_BOOM);
      this.host.bombBlast(st.bx, st.by + 0.3, st.bz, st.players.has(this.planter) ? this.planter : "");
      return;
    }
    this.checkEnd(now);
  }

  /** Öldürme/çıkış/süre sonrası: raunt bitti mi? */
  checkEnd(now = this.host.now()): void {
    const st = this.st;
    if (st.phase !== 0 || st.rphase === RP_END || st.rphase === RP_FREEZE) return;
    let atkPlayers = 0, atkAlive = 0, defPlayers = 0, defAlive = 0;
    for (const [, p] of st.players) {
      if (p.team === TEAM_NONE) continue;
      if (p.team === st.atk) { atkPlayers++; if (p.alive) atkAlive++; } else { defPlayers++; if (p.alive) defAlive++; }
    }
    const res = roundResult({
      atkPlayers, atkAlive, defPlayers, defAlive, bomb: st.bomb,
      timeUp: st.rphase === RP_LIVE && now >= st.phaseEndsAt,
      boomDue: false,
    });
    if (!res) return;
    const def = st.atk === TEAM_RED ? TEAM_BLUE : TEAM_RED;
    this.finish(res.win === "atk" ? st.atk : def, res.why);
  }

  /** Raunt bitti: skor, kısa ara. */
  private finish(team: number, why: number): void {
    const st = this.st;
    st.rphase = RP_END;
    st.rWin = team;
    st.rWhy = why;
    if (team === TEAM_BLUE) st.score1 += 1; else if (team === TEAM_RED) st.score2 += 1;
    st.phaseEndsAt = this.host.now() + ROUND_END_MS;
    for (const [, p] of st.players) { p.act = ACT_NONE; p.actT = 0; }
    this.event({ e: "end", t: team, w: why });
  }
}
