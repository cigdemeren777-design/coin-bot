/**
 * OYUN MODLARI: kurallar (sunucu ve istemci aynı tabloyu kullanır).
 *
 * - Herkes Tek (ffa): herkes herkese karşı; öldürme hedefine ilk ulaşan kazanır.
 * - Takım Ölüm Maçı (tdm): Mavi ve Kırmızı takım (5'e 5'e kadar). Takım arkadaşına
 *   hasar yok; takımların öldürmeleri toplanır, hedefe ilk ulaşan takım kazanır.
 * - Silah Oyunu (gungame): her öldürmede sıradaki silaha geçilir; son silah bıçak.
 *   Bıçakla öldüren maçı kazanır. Silah seçimi ve el bombası yok.
 * - Sadece Bıçak (knife): herkes yalnız bıçakla (vurma + fırlatma) oynar.
 * - Bomba (bomb): raunt raunt; saldıran takım bombayı kurar, savunan imha eder (bkz. bomb.ts).
 */
import { KNIFE_ID, PISTOL_ID } from "./weapons.ts";
import type { ModeId } from "./servers.ts";

export const TEAM_NONE = 0;
export const TEAM_BLUE = 1;
export const TEAM_RED = 2;

/**
 * Silah Oyunu sırası: tüfek → makineli → pompalı → keskin nişancı → tabanca → bıçak.
 * Oyuncunun seviyesi = öldürme sayısı; son seviyede (bıçak) bir öldürme daha = zafer.
 */
export const GUN_LADDER: readonly number[] = [0, 2, 3, 4, PISTOL_ID, KNIFE_ID];

export interface ModeRules {
  /** Takımlı mı? */
  teams: boolean;
  /** Silah değiştirilemez (elde tek silah). */
  lockWeapon: boolean;
  /** Doğuşta el bombası verilir mi? */
  grenades: boolean;
  /** Ana silah seçimi (menü/ölüm ekranı) geçerli mi? */
  loadout: boolean;
  /** Sabit öldürme hedefi (yoksa oda ayarı kullanılır). */
  fixedKills?: number;
  /** Raunt raunt oynanır (bomba modu): ölen raunt sonuna kadar doğmaz, can yenilenmez. */
  rounds?: boolean;
}

const RULES: Record<ModeId, ModeRules> = {
  ffa: { teams: false, lockWeapon: false, grenades: true, loadout: true },
  tdm: { teams: true, lockWeapon: false, grenades: true, loadout: true },
  gungame: { teams: false, lockWeapon: true, grenades: false, loadout: false, fixedKills: GUN_LADDER.length },
  knife: { teams: false, lockWeapon: true, grenades: false, loadout: false },
  bomb: { teams: true, lockWeapon: false, grenades: true, loadout: true, rounds: true },
};

export const MODE_IDS = Object.keys(RULES) as ModeId[];

export function validMode(m: unknown): ModeId {
  return typeof m === "string" && (MODE_IDS as string[]).includes(m) ? (m as ModeId) : "ffa";
}

export function modeRules(m: string): ModeRules {
  return RULES[validMode(m)];
}

/** Silah Oyunu: bu seviyedeki silah (seviye sıranın dışındaysa son silah). */
export function gunLevelWeapon(level: number): number {
  return GUN_LADDER[Math.max(0, Math.min(GUN_LADDER.length - 1, level))];
}

/** Takımlı modda yeni gelen oyuncunun takımı: kalabalık olmayan taraf (eşitse mavi). */
export function balanceTeam(blue: number, red: number): number {
  return red < blue ? TEAM_RED : TEAM_BLUE;
}

/** Takımlı modda maç sonucu `winner` alanında bu biçimde yazılır ("team:1", "team:2", berabere "team:0"). */
export function teamWinner(score1: number, score2: number): string {
  return `team:${score1 > score2 ? TEAM_BLUE : score2 > score1 ? TEAM_RED : TEAM_NONE}`;
}

/** Odanın oyuncu sınırı: takım maçı 5'e 5. */
export function modeMaxPlayers(mode: string, max: number): number {
  return modeRules(mode).teams ? Math.min(max, 10) : max;
}

/** Takım renginin forma sırası (character.ts SHIRT_COLORS: 1 mavi, 2 kırmızı). */
export function teamShirt(team: number): number {
  return team === TEAM_BLUE ? 1 : 2;
}
