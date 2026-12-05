/**
 * İLERLEME SİSTEMİ: deneyim puanı (XP), seviye, günlük görevler, açılan kaplamalar.
 *
 * Kurallar burada, saf fonksiyonlar olarak durur (test edilebilir). İstemci bunları
 * oyun olaylarına (öldürme, maç sonu, bomba kurma...) uygular ve sonucu telefonun
 * hafızasında saklar. Hesap/şifre yok; ödüller yalnızca görünüştür (silah kaplaması),
 * oyunda avantaj sağlamaz. Gerçek para, ganimet kutusu yok.
 */
import { GRENADE_ID, THROWN_KNIFE_ID } from "./weapons.ts";

/** Ulaşılabilecek en yüksek seviye. */
export const MAX_LEVEL = 50;

/** Olay başına XP. */
export const XP = {
  kill: 100,
  headshot: 25,
  /** Bıçakla (yakın, fırlatma veya arkadan) öldürme ek puanı. */
  knife: 50,
  grenade: 25,
  /** 3'lü ve üstü seride her öldürmeye ek. */
  streak: 25,
  plant: 150,
  defuse: 200,
  /** Maçı sonuna kadar oynamak. */
  match: 200,
  win: 300,
  medal: 150,
} as const;

/** `level`'dan bir sonrakine geçmek için gereken XP (seviye 1 → 2: 500). */
export function xpToNext(level: number): number {
  return 400 + 100 * level;
}

/** Toplam XP'den seviye ve o seviyedeki ilerleme. */
export function levelOf(xp: number): { level: number; into: number; need: number } {
  let level = 1, rest = Math.max(0, Math.floor(xp));
  while (level < MAX_LEVEL && rest >= xpToNext(level)) {
    rest -= xpToNext(level);
    level++;
  }
  return { level, into: level >= MAX_LEVEL ? 0 : rest, need: level >= MAX_LEVEL ? 0 : xpToNext(level) };
}

// ---------------------------------------------------------------------------
// İstatistikler ve olaylar
// ---------------------------------------------------------------------------

export interface Stats {
  kills: number;
  deaths: number;
  headshots: number;
  knifeKills: number;
  grenadeKills: number;
  matches: number;
  wins: number;
  plants: number;
  defuses: number;
  bestStreak: number;
  /** Silah kimliğine göre öldürme (0..5). */
  byWeapon: number[];
}

/** Oyundan gelen, ilerlemeyi etkileyen olay. */
export type ProgressEvent =
  | { t: "kill"; w: number; head: boolean; back: boolean; streak: number }
  | { t: "death" }
  | { t: "plant" }
  | { t: "defuse" }
  | { t: "match"; won: boolean; medals: number };

// ---------------------------------------------------------------------------
// Günlük görevler
// ---------------------------------------------------------------------------

export interface MissionDef {
  id: string;
  /** Hedef sayı. */
  goal: number;
  /** Tamamlayınca verilen XP. */
  xp: number;
  /** Olay bu görevi kaç ilerletir (0 = ilgisiz). */
  step: (e: ProgressEvent) => number;
}

const isKnife = (e: { w: number; back: boolean }) => e.w === 5 || e.w === THROWN_KNIFE_ID || e.back;
const killWith = (w: number) => (e: ProgressEvent) => (e.t === "kill" && e.w === w ? 1 : 0);

/** Görev havuzu: her gün bunlardan 3'ü seçilir. Adları arayüzde `mission_<id>` ile çevrilir. */
export const MISSIONS: readonly MissionDef[] = [
  { id: "kills", goal: 25, xp: 400, step: (e) => (e.t === "kill" ? 1 : 0) },
  { id: "heads", goal: 8, xp: 450, step: (e) => (e.t === "kill" && e.head ? 1 : 0) },
  { id: "knife", goal: 3, xp: 450, step: (e) => (e.t === "kill" && isKnife(e) ? 1 : 0) },
  { id: "grenade", goal: 3, xp: 400, step: (e) => (e.t === "kill" && e.w === GRENADE_ID ? 1 : 0) },
  { id: "rifle", goal: 10, xp: 350, step: killWith(0) },
  { id: "pistol", goal: 5, xp: 400, step: killWith(1) },
  { id: "smg", goal: 10, xp: 350, step: killWith(2) },
  { id: "shotgun", goal: 8, xp: 400, step: killWith(3) },
  { id: "sniper", goal: 6, xp: 450, step: killWith(4) },
  { id: "play", goal: 3, xp: 350, step: (e) => (e.t === "match" ? 1 : 0) },
  { id: "win", goal: 1, xp: 400, step: (e) => (e.t === "match" && e.won ? 1 : 0) },
  { id: "streak", goal: 1, xp: 450, step: (e) => (e.t === "kill" && e.streak === 5 ? 1 : 0) },
  { id: "bomb", goal: 2, xp: 450, step: (e) => (e.t === "plant" || e.t === "defuse" ? 1 : 0) },
];

/** Günün anahtarı (yerel tarih, YYYY-AA-GG). */
export function dayKey(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

/** O günün 3 görevi (tarihten türetilir: aynı gün hep aynı görevler). */
export function dailyMissions(day: string): MissionDef[] {
  let s = 0;
  for (const ch of day) s = (s * 31 + ch.charCodeAt(0)) >>> 0;
  const rnd = () => ((s = (Math.imul(s ^ (s >>> 15), 2246822519) + 0x9e3779b9) >>> 0) / 4294967296);
  const pool = MISSIONS.slice();
  const out: MissionDef[] = [];
  while (out.length < 3) out.push(pool.splice(Math.floor(rnd() * pool.length), 1)[0]);
  return out;
}

// ---------------------------------------------------------------------------
// Kaplamalar (silah görünüşü)
// ---------------------------------------------------------------------------

export interface CamoDef {
  /** Arayüzde `camo_<key>` ile çevrilir. */
  key: string;
  /** Açılma koşulu: seviye ve/veya tamamlanan toplam görev sayısı. */
  level: number;
  missions: number;
}

/** 0 = standart (kaplamasız). Sıra, ağ üzerinden gönderilen numaradır: değiştirmeyin. */
export const CAMOS: readonly CamoDef[] = [
  { key: "none", level: 1, missions: 0 },
  { key: "woodland", level: 3, missions: 0 },
  { key: "desert", level: 6, missions: 0 },
  { key: "urban", level: 10, missions: 0 },
  { key: "tiger", level: 15, missions: 0 },
  { key: "digital", level: 20, missions: 0 },
  { key: "crimson", level: 1, missions: 10 },
  { key: "gold", level: 30, missions: 0 },
];

export function camoUnlocked(i: number, level: number, missionsDone: number): boolean {
  const c = CAMOS[i];
  return !!c && level >= c.level && missionsDone >= c.missions;
}

// ---------------------------------------------------------------------------
// Kayıtlı durum ve olay uygulama
// ---------------------------------------------------------------------------

export interface MissionState {
  id: string;
  n: number;
  done: boolean;
}

export interface Progress {
  v: 1;
  xp: number;
  stats: Stats;
  /** Görevlerin ait olduğu gün. */
  day: string;
  missions: MissionState[];
  /** Bugüne kadar tamamlanan görev sayısı. */
  missionsDone: number;
}

export function newProgress(day: string): Progress {
  return {
    v: 1, xp: 0, day, missionsDone: 0,
    stats: { kills: 0, deaths: 0, headshots: 0, knifeKills: 0, grenadeKills: 0, matches: 0, wins: 0, plants: 0, defuses: 0, bestStreak: 0, byWeapon: [0, 0, 0, 0, 0, 0] },
    missions: dailyMissions(day).map((m) => ({ id: m.id, n: 0, done: false })),
  };
}

const num = (v: unknown) => (typeof v === "number" && Number.isFinite(v) && v >= 0 ? Math.floor(v) : 0);

/** Kayıttan okunan (bozuk/eski olabilecek) veriyi düzeltir. */
export function sanitize(raw: unknown, day: string): Progress {
  const base = newProgress(day);
  const r = raw as Partial<Progress> | null;
  if (!r || typeof r !== "object") return base;
  base.xp = num(r.xp);
  base.missionsDone = num(r.missionsDone);
  const s = (r.stats ?? {}) as Partial<Stats>;
  for (const k of Object.keys(base.stats) as Array<keyof Stats>) {
    if (k === "byWeapon") base.stats.byWeapon = base.stats.byWeapon.map((_, i) => num(s.byWeapon?.[i]));
    else base.stats[k] = num(s[k]);
  }
  if (r.day === day && Array.isArray(r.missions)) {
    base.missions = base.missions.map((m) => {
      const old = r.missions!.find((o) => o && o.id === m.id);
      return old ? { id: m.id, n: num(old.n), done: !!old.done } : m;
    });
  }
  return base;
}

/** Yeni güne geçildiyse görevleri yeniler. */
export function rollDay(p: Progress, day: string): void {
  if (p.day === day) return;
  p.day = day;
  p.missions = dailyMissions(day).map((m) => ({ id: m.id, n: 0, done: false }));
}

/** Olayın sonucu: kazanılan XP'nin dökümü, biten görevler, seviye atlama. */
export interface ApplyResult {
  xp: number;
  /** Ekranda gösterilecek parçalar (ör. ["kill", 100], ["headshot", 25]). */
  parts: Array<[string, number]>;
  missions: string[];
  levelUp: number;
  /** Bu olayla açılan kaplamalar (numaraları). */
  camos: number[];
}

/** Olayı uygular: istatistik, XP ve görevler güncellenir. */
export function applyEvent(p: Progress, e: ProgressEvent): ApplyResult {
  const before = levelOf(p.xp).level, doneBefore = p.missionsDone;
  const parts: Array<[string, number]> = [];
  const s = p.stats;
  switch (e.t) {
    case "kill":
      s.kills++;
      if (e.w >= 0 && e.w < s.byWeapon.length) s.byWeapon[e.w]++;
      s.bestStreak = Math.max(s.bestStreak, e.streak);
      parts.push(["kill", XP.kill]);
      if (e.head) { s.headshots++; parts.push(["headshot", XP.headshot]); }
      if (isKnife(e)) { s.knifeKills++; parts.push(["knife", XP.knife]); }
      if (e.w === GRENADE_ID) { s.grenadeKills++; parts.push(["grenade", XP.grenade]); }
      if (e.streak >= 3) parts.push(["streak", XP.streak]);
      break;
    case "death": s.deaths++; break;
    case "plant": s.plants++; parts.push(["plant", XP.plant]); break;
    case "defuse": s.defuses++; parts.push(["defuse", XP.defuse]); break;
    case "match":
      s.matches++;
      parts.push(["match", XP.match]);
      if (e.won) { s.wins++; parts.push(["win", XP.win]); }
      if (e.medals > 0) parts.push(["medal", XP.medal * e.medals]);
      break;
  }
  const missions: string[] = [];
  for (const m of p.missions) {
    const def = MISSIONS.find((d) => d.id === m.id);
    if (!def || m.done) continue;
    const add = def.step(e);
    if (!add) continue;
    m.n = Math.min(def.goal, m.n + add);
    if (m.n >= def.goal) {
      m.done = true;
      p.missionsDone++;
      missions.push(m.id);
      parts.push([`mission_${m.id}`, def.xp]);
    }
  }
  const xp = parts.reduce((a, [, v]) => a + v, 0);
  p.xp += xp;
  const after = levelOf(p.xp).level;
  const camos: number[] = [];
  CAMOS.forEach((_, i) => {
    if (camoUnlocked(i, after, p.missionsDone) && !camoUnlocked(i, before, doneBefore)) camos.push(i);
  });
  return { xp, parts, missions, levelUp: after > before ? after : 0, camos };
}
