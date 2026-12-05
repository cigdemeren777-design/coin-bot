/**
 * MAÇ SONU MADALYALARI
 *
 * Maç bitince her oyuncunun istatistiğine bakılır; her madalya en iyi olan
 * oyuncuya verilir (eşitlikte önce gelen). Bir madalyanın en az değeri
 * tutmuyorsa (ör. hiç kafadan vuruş yoksa) o madalya verilmez.
 */

export interface MatchStats {
  /** Oturum kimliği. */
  sid: string;
  name: string;
  kills: number;
  deaths: number;
  headshots: number;
  bestStreak: number;
  grenadeKills: number;
  knifeKills: number;
  damage: number;
}

export interface Medal {
  /** Madalya türü (arayüzde ad ve simge bununla seçilir). */
  id: "mvp" | "sharp" | "streak" | "bomber" | "blade" | "damage" | "survivor";
  sid: string;
  name: string;
  value: number;
}

/** Madalyaları hesaplar. */
export function computeMedals(stats: readonly MatchStats[]): Medal[] {
  const out: Medal[] = [];
  const best = (id: Medal["id"], score: (s: MatchStats) => number, min: number, lowerIsBetter = false, pool = stats) => {
    let top: MatchStats | null = null;
    for (const s of pool) {
      const v = score(s);
      if (lowerIsBetter ? v > min : v < min) continue;
      if (!top || (lowerIsBetter ? v < score(top) : v > score(top))) top = s;
    }
    if (top) out.push({ id, sid: top.sid, name: top.name, value: score(top) });
  };
  best("mvp", (s) => s.kills, 1);
  best("sharp", (s) => s.headshots, 1);
  best("streak", (s) => s.bestStreak, 3);
  best("bomber", (s) => s.grenadeKills, 1);
  best("blade", (s) => s.knifeKills, 1);
  best("damage", (s) => s.damage, 1);
  // Hayatta kalan: en az ölen (en az 2 oyuncu ve en az 1 öldürmesi olanlar arasından)
  if (stats.length >= 2) best("survivor", (s) => s.deaths, Infinity, true, stats.filter((s) => s.kills > 0));
  return out;
}
