/**
 * SUNUCU BAĞLANTISI
 *
 * Oyun sunucusunun adresi şu sırayla aranır:
 *   1. Sayfa adresinde `?server=...` varsa o (test için).
 *   2. Derleme sırasında verilen VITE_SERVER_URL (Render'da elle ayarlanabilir).
 *   3. Derleme sırasında Render'ın verdiği servis adı (VITE_SERVER_HOST) → https://<ad>.onrender.com
 *   4. Yerel ağdan açıldıysa (geliştirme) aynı makinenin 2567 portu.
 *   5. Sayfayı oyun sunucusu kendisi sunuyorsa aynı adres.
 *   6. Varsayılan üretim adresi.
 *
 * Ücretsiz sunucu boştayken uyur. `/health` adresine istek atılarak uyandırılır;
 * hangi aday ilk cevap verirse o kullanılır.
 */

/** Varsayılan üretim sunucusu (render.yaml'daki servis adıyla aynı). */
export const PROD_SERVER = "https://siper-oyun-sunucu.onrender.com";

function normalize(url: string): string {
  let u = url.trim().replace(/\/+$/, "");
  if (u.startsWith("ws://")) u = "http://" + u.slice(5);
  else if (u.startsWith("wss://")) u = "https://" + u.slice(6);
  else if (!/^https?:\/\//.test(u)) u = "https://" + u;
  return u;
}

function isLocalHost(host: string): boolean {
  return host === "localhost" || host === "127.0.0.1" || /^(10|192\.168|172\.(1[6-9]|2\d|3[01]))\./.test(host) || host.endsWith(".local");
}

/** Denenecek sunucu adresleri (http/https biçiminde, sırayla). */
export function serverCandidates(): string[] {
  const out: string[] = [];
  const add = (u: string | undefined) => {
    if (!u) return;
    const n = normalize(u);
    if (!out.includes(n)) out.push(n);
  };
  const q = new URLSearchParams(location.search).get("server");
  if (q) return [normalize(q)];

  add(import.meta.env.VITE_SERVER_URL as string | undefined);
  const host = (import.meta.env.VITE_SERVER_HOST as string | undefined)?.trim();
  if (host) add(host.includes(".") ? host : `${host}.onrender.com`);
  if (isLocalHost(location.hostname)) add(`http://${location.hostname}:2567`);
  if (location.protocol.startsWith("http")) add(location.origin);
  add(PROD_SERVER);
  return out;
}

interface HealthReply {
  ok: boolean;
  /** Sunucunun ağ protokolü sürümü (eski sunucularda yok). */
  protocol?: number;
  rooms?: number;
  players?: number;
}

/** Tek bir adayın /health cevabı (oyun sunucusu değilse ya da uyuyorsa null). */
async function probe(base: string, signal: AbortSignal): Promise<HealthReply | null> {
  try {
    const res = await fetch(`${base}/health`, { cache: "no-store", signal });
    if (!res.ok) return null;
    const data = (await res.json()) as HealthReply;
    return data && data.ok === true ? data : null;
  } catch {
    return null;
  }
}

/** Son uyandırılan sunucunun protokol sürümü (yoksa 0: çok eski sunucu). */
export let serverProtocol = 0;

/** Elle yapılan /health isteğinin cevabından protokol sürümünü kaydet. */
export function noteHealth(h: unknown): void {
  serverProtocol = (h as HealthReply | null)?.protocol ?? 0;
}

/**
 * Sunucuyu uyandırır ve çalışan adresi döndürür.
 * @param onWait her denemede çağrılır (geçen saniye) — ekranda "uyanıyor" göstermek için.
 * @param timeoutMs bu süreden sonra vazgeçer.
 */
export async function wakeServer(
  onWait: (elapsedSec: number) => void,
  signal: AbortSignal,
  timeoutMs = 120_000,
): Promise<string> {
  const candidates = serverCandidates();
  const start = performance.now();
  while (!signal.aborted) {
    const elapsed = performance.now() - start;
    if (elapsed > timeoutMs) break;
    onWait(Math.floor(elapsed / 1000));
    // Tüm adayları aynı anda dene; ilk cevap veren kazanır.
    const ctrl = new AbortController();
    const abortAll = () => ctrl.abort();
    signal.addEventListener("abort", abortAll, { once: true });
    const timer = setTimeout(abortAll, 8000);
    const winner = await new Promise<string | null>((resolve) => {
      let pending = candidates.length;
      for (const c of candidates) {
        probe(c, ctrl.signal).then((r) => {
          if (r) { serverProtocol = r.protocol ?? 0; resolve(c); }
          else if (--pending === 0) resolve(null);
        });
      }
    });
    clearTimeout(timer);
    ctrl.abort();
    signal.removeEventListener("abort", abortAll);
    if (winner) return winner;
    await new Promise((r) => setTimeout(r, 2500));
  }
  throw new Error(signal.aborted ? "aborted" : "timeout");
}
