/**
 * BOMBA MODU: kurallar ve saf hesaplar (sunucu ve istemci aynı dosyayı kullanır).
 *
 * İki takım raunt raunt oynar. Saldıran takım bombayı A veya B noktasına kurmaya,
 * savunan takım engellemeye çalışır. Raunt içinde ölen bir sonraki raunda kadar
 * doğmaz (takım arkadaşını izler).
 *
 * Raunt şöyle biter:
 * - Saldırı kazanır: bomba patlar ya da (bomba kurulmadan veya kurulduktan sonra) savunmada kimse kalmaz.
 * - Savunma kazanır: süre biter ve bomba kurulmamıştır, bomba imha edilir ya da bomba
 *   kurulmadan saldırıda kimse kalmaz. (Bomba kurulduysa saldırıda kimse kalmasa da
 *   savunma bombayı imha etmek zorundadır.)
 *
 * 5 raunt kazanan maçı kazanır. 4. rauntun sonunda taraflar değişir (devre arası).
 */
import type { MapDef } from "./maps/types.ts";
import { TEAM_BLUE, TEAM_RED } from "./modes.ts";

/** Maçı kazanmak için gereken raunt sayısı ve taraf değişimi (bu rauntun sonunda). */
export const ROUNDS_TO_WIN = 5;
export const HALF_ROUND = 4;
/** Raunt başı bekleme (hareket yok, ms), raunt süresi, raunt sonu arası. */
export const FREEZE_MS = 4000;
export const ROUND_MS = 100 * 1000;
export const ROUND_END_MS = 5000;
/** Kurma ve imha süreleri (sn), kurulu bombanın patlama süresi (ms). */
export const PLANT_TIME = 3.2;
export const DEFUSE_TIME = 5;
export const BOMB_TIMER_MS = 40 * 1000;
/** Kurulu bombayı imha etmek için en fazla uzaklık ve yerdeki bombayı alma uzaklığı (m). */
export const DEFUSE_RANGE = 1.7;
export const PICKUP_RANGE = 1.3;
/** Patlama: merkezde öldürür, bu mesafede hasar biter (m). */
export const BOMB_BLAST_RADIUS = 16;
export const BOMB_BLAST_DAMAGE = 400;
/** Kurarken/imha ederken bu hızdan hızlı hareket ilerlemeyi sıfırlar (m/sn). */
export const ACT_MAX_SPEED = 0.6;

/** Raunt evresi (MatchState.rphase). */
export const RP_FREEZE = 0;
export const RP_LIVE = 1;
export const RP_PLANTED = 2;
export const RP_END = 3;

/** Bombanın durumu (MatchState.bomb). */
export const BOMB_CARRIED = 0;
export const BOMB_DROPPED = 1;
export const BOMB_PLANTED = 2;
export const BOMB_DEFUSED = 3;
export const BOMB_EXPLODED = 4;

/** Oyuncunun yaptığı iş (Player.act). */
export const ACT_NONE = 0;
export const ACT_PLANT = 1;
export const ACT_DEFUSE = 2;

/** Raunt sonucu nedeni (MatchState.rWhy). */
export const WHY_ELIM = 1;
export const WHY_BOOM = 2;
export const WHY_DEFUSED = 3;
export const WHY_TIME = 4;

/** Bu rauntta saldıran takım: ilk yarı Kırmızı, devre arasından sonra Mavi. */
export function attackTeam(round: number): number {
  return round <= HALF_ROUND ? TEAM_RED : TEAM_BLUE;
}

/**
 * Doğuş tarafı: saldıranlar haritanın "2" doğuşlarından, savunanlar "1" doğuşlarından
 * (bomba noktaları 1 tarafına yakındır).
 */
export function spawnSide(team: number, attacker: number): 1 | 2 {
  return team === attacker ? 2 : 1;
}

/** (x, y, z) bir bomba noktasının içinde mi? Noktanın sırası (0 = A, 1 = B) ya da -1. */
export function siteAt(map: MapDef, x: number, y: number, z: number): number {
  const sites = map.bombSites ?? [];
  for (let i = 0; i < sites.length; i++) {
    const s = sites[i];
    if (Math.abs(y - s.y) < 2.5 && (x - s.x) ** 2 + (z - s.z) ** 2 <= s.r * s.r) return i;
  }
  return -1;
}

export interface RoundSnapshot {
  /** Takımlardaki oyuncu sayısı ve canlı sayısı. */
  atkPlayers: number; atkAlive: number;
  defPlayers: number; defAlive: number;
  bomb: number;
  /** Raunt süresi doldu mu (bomba kurulmadan)? */
  timeUp: boolean;
  /** Kurulu bombanın süresi doldu mu? */
  boomDue: boolean;
}

/**
 * Raunt bitti mi? Kazanan takım rolü ("atk" / "def") ve nedeni; bitmediyse null.
 * Takımda hiç oyuncu yoksa o takımın "hepsi öldü" kuralı uygulanmaz
 * (tek başına deneme yapılabilsin).
 */
export function roundResult(s: RoundSnapshot): { win: "atk" | "def"; why: number } | null {
  if (s.bomb === BOMB_DEFUSED) return { win: "def", why: WHY_DEFUSED };
  if (s.bomb === BOMB_PLANTED && s.boomDue) return { win: "atk", why: WHY_BOOM };
  if (s.defPlayers > 0 && s.defAlive === 0) return { win: "atk", why: WHY_ELIM };
  if (s.bomb !== BOMB_PLANTED) {
    if (s.atkPlayers > 0 && s.atkAlive === 0) return { win: "def", why: WHY_ELIM };
    if (s.timeUp) return { win: "def", why: WHY_TIME };
  }
  return null;
}

/** Bombanın patlama hasarı (mesafeye göre). */
export function bombDamage(dist: number): number {
  if (dist >= BOMB_BLAST_RADIUS) return 0;
  const k = 1 - dist / BOMB_BLAST_RADIUS;
  return Math.round(BOMB_BLAST_DAMAGE * k * k);
}
