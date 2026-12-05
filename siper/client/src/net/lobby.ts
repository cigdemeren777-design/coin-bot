/**
 * LOBİ: sunucu listesi, ping ölçümü, özel oda kodu sorgusu (HTTP).
 */
import type { ServerListEntry } from "@siper/shared/servers";

async function getJson<T>(url: string, timeoutMs = 8000): Promise<T> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const res = await fetch(url, { cache: "no-store", signal: ctrl.signal });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) throw Object.assign(new Error((body as { error?: string }).error ?? `HTTP ${res.status}`), { status: res.status });
    return body as T;
  } finally {
    clearTimeout(timer);
  }
}

/** 10 açık sunucunun güncel durumu. */
export function fetchServers(base: string): Promise<ServerListEntry[]> {
  return getJson<ServerListEntry[]>(`${base}/api/servers`);
}

/**
 * Sunucuya gidiş-dönüş süresi (ms). 3 ölçümün en küçüğü alınır
 * (ilk istekteki bağlantı kurma süresi ping'i şişirmesin).
 */
export async function measurePing(base: string): Promise<number> {
  let best = Infinity;
  for (let i = 0; i < 3; i++) {
    const t0 = performance.now();
    try {
      await fetch(`${base}/health`, { cache: "no-store" });
      best = Math.min(best, performance.now() - t0);
    } catch { /* yok say */ }
  }
  return Number.isFinite(best) ? Math.round(best) : -1;
}

export type PrivateLookup =
  | { ok: true; roomId: string; players: number; max: number; map: string; locked: boolean }
  | { ok: false; reason: "not_found" | "full" | "bad_code" | "network" };

/** Özel oda kodunu oda kimliğine çevirir. */
export async function lookupPrivate(base: string, code: string): Promise<PrivateLookup> {
  try {
    const r = await getJson<{ roomId: string; players: number; max: number; map: string; locked?: boolean }>(`${base}/api/private/${encodeURIComponent(code)}`);
    return { ok: true, ...r, locked: !!r.locked };
  } catch (e) {
    const status = (e as { status?: number }).status;
    if (status === 404) return { ok: false, reason: "not_found" };
    if (status === 409) return { ok: false, reason: "full" };
    if (status === 400) return { ok: false, reason: "bad_code" };
    return { ok: false, reason: "network" };
  }
}

/** Hızlı oyun: dolmamış en kalabalık sunucu (hepsi boşsa 1 numara). */
export function pickQuickServer(list: ServerListEntry[]): number {
  const open = list.filter((s) => s.players < s.max);
  if (open.length === 0) return -1;
  open.sort((a, b) => b.players - a.players || a.id - b.id);
  return open[0].id;
}
