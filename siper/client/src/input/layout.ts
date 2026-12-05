/**
 * DÜĞME DÜZENİ: dokunmatik düğmelerin yeri ve boyutu + sol el modu.
 *
 * Varsayılan yerler CSS'tedir (styles.css). Oyuncu bir düğmeyi taşırsa yeni
 * yeri ekranın oranı olarak saklanır (ör. x 0.85 = ekran genişliğinin %85'i),
 * böylece farklı boyutlu ekranlarda da aynı yerde durur.
 * Sol el modunda her şey yatay olarak aynalanır (x → 1 - x).
 */
import { saveSettings, settings, type ButtonPos } from "../settings.ts";

/** Yeri/boyutu değiştirilebilen düğmeler. (Skor ve menü sabit kalır.) */
export const EDITABLE = ["btn-fire", "btn-fire2", "btn-ads", "btn-jump", "btn-crouch", "btn-reload", "btn-switch", "btn-grenade", "btn-gtype", "btn-use", "btn-talk"] as const;

export const MIN_SCALE = 0.6;
export const MAX_SCALE = 1.6;

const el = (id: string) => document.getElementById(id) as HTMLElement;

/** Düğmeyi CSS'teki varsayılan yerine döndür ve oradaki merkezini oran olarak ölç. */
function measureDefault(b: HTMLElement): ButtonPos {
  b.style.left = b.style.top = b.style.right = b.style.bottom = b.style.scale = "";
  const r = b.getBoundingClientRect();
  return { x: (r.left + r.width / 2) / window.innerWidth, y: (r.top + r.height / 2) / window.innerHeight, s: 1 };
}

/** Düğmenin merkezini verilen orana yerleştir. */
function place(b: HTMLElement, p: ButtonPos): void {
  const w = b.offsetWidth, h = b.offsetHeight;
  b.style.left = `calc(${(p.x * 100).toFixed(3)}% - ${w / 2}px)`;
  b.style.top = `calc(${(p.y * 100).toFixed(3)}% - ${h / 2}px)`;
  b.style.right = b.style.bottom = "auto";
  b.style.scale = String(p.s);
}

/**
 * Kayıtlı düzeni ve sol el modunu uygula. Dokunmatik katman görünürken
 * çağrılmalı (gizliyken ölçülemez); ekran döndüğünde/boyutu değiştiğinde de.
 */
export function applyLayout(): void {
  document.body.classList.toggle("left-hand", settings.leftHand);
  for (const id of EDITABLE) {
    const b = el(id);
    if (!b) continue;
    const def = measureDefault(b);
    if (def.x === 0 && def.y === 0) continue; // katman gizli
    const p = { ...(settings.layout[id] ?? def) };
    if (settings.leftHand) p.x = 1 - p.x;
    if (settings.layout[id] || settings.leftHand) place(b, p);
  }
}

window.addEventListener("resize", () => {
  if (!document.getElementById("touch")?.classList.contains("hidden")) applyLayout();
});

/**
 * Düzen düzenleyici: düğmeleri parmakla sürükle, seçiliyi kaydırıcıyla büyüt/küçült.
 * `onDone` düzenleyici kapanınca çağrılır.
 */
export function openLayoutEditor(onDone: () => void): void {
  const touch = el("touch");
  const bar = el("layout-bar");
  const size = el("layout-size") as HTMLInputElement;
  const wasHidden = touch.classList.contains("hidden");
  touch.classList.remove("hidden");
  document.body.classList.add("editing-layout");
  bar.classList.remove("hidden");
  applyLayout();

  // Düzenleme sırasında düğmelerin anlık konumu (ekranda görünen, aynalanmış hali)
  const pos = new Map<string, ButtonPos>();
  for (const id of EDITABLE) {
    const b = el(id);
    const r = b.getBoundingClientRect();
    pos.set(id, { x: (r.left + r.width / 2) / innerWidth, y: (r.top + r.height / 2) / innerHeight, s: Number(b.style.scale || 1) });
  }
  let sel: string = EDITABLE[0];
  const select = (id: string) => {
    sel = id;
    for (const i of EDITABLE) el(i).classList.toggle("selected", i === id);
    size.value = String(pos.get(id)!.s);
  };
  select(sel);

  /** "Sıfırla"dan sonra hiçbir şey değişmediyse kayıt boşaltılır (CSS varsayılanı geçerli olur). */
  let pristine = false;
  let drag: { id: string; touch: number; dx: number; dy: number } | null = null;
  // Yakalama aşamasında dinlenir: düğmelerin oyun işlevleri (ateş, zıpla...) çalışmaz
  const onStart = (e: TouchEvent) => {
    const b = (e.target as Element).closest<HTMLElement>(".tbtn");
    if (!b || !(EDITABLE as readonly string[]).includes(b.id)) return;
    e.stopPropagation();
    e.preventDefault();
    const t = e.changedTouches[0];
    const p = pos.get(b.id)!;
    drag = { id: b.id, touch: t.identifier, dx: p.x * innerWidth - t.clientX, dy: p.y * innerHeight - t.clientY };
    select(b.id);
  };
  const onMove = (e: TouchEvent) => {
    if (!drag) return;
    for (const t of Array.from(e.changedTouches)) {
      if (t.identifier !== drag.touch) continue;
      e.stopPropagation();
      e.preventDefault();
      const p = pos.get(drag.id)!;
      pristine = false;
      // Ekranın dışına taşmasın
      p.x = Math.min(0.97, Math.max(0.03, (t.clientX + drag.dx) / innerWidth));
      p.y = Math.min(0.97, Math.max(0.12, (t.clientY + drag.dy) / innerHeight));
      place(el(drag.id), p);
    }
  };
  const onEnd = (e: TouchEvent) => {
    if (drag && Array.from(e.changedTouches).some((t) => t.identifier === drag!.touch)) { e.stopPropagation(); drag = null; }
  };
  // Masaüstünde fareyle de denenebilsin
  const onMouse = (e: MouseEvent) => {
    const b = (e.target as Element).closest<HTMLElement>(".tbtn");
    if (!b || !(EDITABLE as readonly string[]).includes(b.id)) return;
    e.stopPropagation();
    e.preventDefault();
    const p = pos.get(b.id)!;
    select(b.id);
    const dx = p.x * innerWidth - e.clientX, dy = p.y * innerHeight - e.clientY;
    const mm = (ev: MouseEvent) => {
      pristine = false;
      p.x = Math.min(0.97, Math.max(0.03, (ev.clientX + dx) / innerWidth));
      p.y = Math.min(0.97, Math.max(0.12, (ev.clientY + dy) / innerHeight));
      place(b, p);
    };
    const mu = () => { window.removeEventListener("mousemove", mm); window.removeEventListener("mouseup", mu); };
    window.addEventListener("mousemove", mm);
    window.addEventListener("mouseup", mu);
  };
  const onSize = () => {
    const p = pos.get(sel)!;
    pristine = false;
    p.s = Number(size.value);
    place(el(sel), p);
  };
  touch.addEventListener("touchstart", onStart, { capture: true, passive: false });
  window.addEventListener("touchmove", onMove, { capture: true, passive: false });
  window.addEventListener("touchend", onEnd, { capture: true });
  touch.addEventListener("mousedown", onMouse, { capture: true });
  size.addEventListener("input", onSize);

  const close = (save: boolean) => {
    touch.removeEventListener("touchstart", onStart, { capture: true });
    window.removeEventListener("touchmove", onMove, { capture: true });
    window.removeEventListener("touchend", onEnd, { capture: true });
    touch.removeEventListener("mousedown", onMouse, { capture: true });
    size.removeEventListener("input", onSize);
    el("layout-save").onclick = el("layout-reset").onclick = el("layout-cancel").onclick = null;
    if (save) {
      const out: Record<string, ButtonPos> = {};
      for (const [id, p] of pos) {
        // Sol el modundaysa aynalanmamış (sağ el) hali saklanır
        out[id] = { x: settings.leftHand ? 1 - p.x : p.x, y: p.y, s: p.s };
      }
      settings.layout = pristine ? {} : out;
      saveSettings();
    }
    for (const i of EDITABLE) el(i).classList.remove("selected");
    bar.classList.add("hidden");
    document.body.classList.remove("editing-layout");
    applyLayout();
    if (wasHidden) touch.classList.add("hidden");
    onDone();
  };
  el("layout-save").onclick = () => close(true);
  el("layout-cancel").onclick = () => close(false);
  el("layout-reset").onclick = () => {
    // Varsayılana dön (kaydetmeden önce görünür)
    for (const id of EDITABLE) {
      const d = measureDefault(el(id));
      if (settings.leftHand) d.x = 1 - d.x;
      pos.set(id, d);
      if (settings.leftHand) place(el(id), d);
    }
    select(sel);
    pristine = true;
  };
}
