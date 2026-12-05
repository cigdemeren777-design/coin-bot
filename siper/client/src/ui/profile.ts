/**
 * PROFİL EKRANI: seviye, günlük görevler, istatistikler ve silah kaplaması seçimi.
 *
 * Kaplama önizlemesi için ekran açıkken küçük, ayrı bir çizici çalışır (seçili ana
 * silah döner); ekran kapanınca bırakılır.
 */
import * as THREE from "three";
import { CAMOS, camoUnlocked, MISSIONS } from "@siper/shared/progress";
import { currentLevel, progress, refreshDay } from "../progress.ts";
import { saveSettings, settings } from "../settings.ts";
import { applyCamo, camoMaterial } from "../game/guns/camo.ts";
import { buildModel } from "../game/guns/models.ts";
import { sharedGunMats } from "../game/guns/world.ts";
import { t, type I18nKey } from "./i18n.ts";

interface Preview {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  gun: THREE.Object3D | null;
  raf: number;
}

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;

/** Menüdeki seviye rozetini günceller. */
export function updateLevelChip(): void {
  const lv = currentLevel();
  $("chip-level").textContent = String(lv.level);
  $("chip-text").textContent = lv.need ? `${t("levelN", { n: lv.level })} · ${t("xpOf", { a: lv.into, b: lv.need })}` : t("maxLevel");
  $("chip-bar").style.width = `${lv.need ? (lv.into / lv.need) * 100 : 100}%`;
}

/** Kaplama düğmesinin küçük resmi (desen dokusundan). */
function camoSwatch(i: number): string {
  if (i === 0) return "linear-gradient(135deg, #34373c, #1f2124)";
  const m = camoMaterial(i)!;
  const img = m.map?.image as HTMLCanvasElement | undefined;
  return img ? `url(${img.toDataURL()})` : "linear-gradient(135deg, #f6d27a, #b98a1e 55%, #ffe39a)";
}

export function mountProfile(canvas: HTMLCanvasElement): { open(): void; close(): void } {
  let preview: Preview | null = null;
  const swatchCache = new Map<number, string>();

  /** Önizlemedeki silahı seçili kaplamayla yeniden kurar. */
  function rebuildGun(): void {
    if (!preview) return;
    if (preview.gun) {
      preview.scene.remove(preview.gun);
      preview.gun.traverse((o) => (o as THREE.Mesh).geometry?.dispose());
    }
    const id = [0, 2, 3, 4].includes(settings.primary) ? settings.primary : 0;
    const model = buildModel(id, sharedGunMats());
    applyCamo(model.root, sharedGunMats(), settings.camo);
    // Silahı ortala ve yana çevir (namlu sola bakar)
    const box = new THREE.Box3().setFromObject(model.root);
    const size = box.getSize(new THREE.Vector3()), center = box.getCenter(new THREE.Vector3());
    const holder = new THREE.Group();
    model.root.position.sub(center);
    holder.add(model.root);
    holder.scale.setScalar(1 / Math.max(size.x, size.y, size.z));
    preview.scene.add(holder);
    preview.gun = holder;
  }

  function renderMissions(): void {
    const box = $("pf-missions");
    box.textContent = "";
    for (const m of progress.missions) {
      const def = MISSIONS.find((d) => d.id === m.id);
      if (!def) continue;
      const row = document.createElement("div");
      row.className = `mission${m.done ? " done" : ""}`;
      const name = document.createElement("span");
      name.textContent = `${t(`mission_${m.id}` as I18nKey, { n: def.goal })} (${m.n}/${def.goal})`;
      const xp = document.createElement("em");
      xp.textContent = `+${def.xp} XP`;
      const bar = document.createElement("div");
      bar.className = "bar";
      const fill = document.createElement("i");
      fill.style.width = `${(m.n / def.goal) * 100}%`;
      bar.appendChild(fill);
      row.append(name, xp, bar);
      box.appendChild(row);
    }
  }

  function renderStats(): void {
    const s = progress.stats;
    const kd = s.deaths ? (s.kills / s.deaths).toFixed(2) : String(s.kills);
    const items: Array<[I18nKey, string | number]> = [
      ["st_kills", s.kills], ["st_deaths", s.deaths], ["st_kd", kd], ["st_hs", s.headshots],
      ["st_matches", s.matches], ["st_wins", s.wins], ["st_streak", s.bestStreak], ["st_missions", progress.missionsDone],
    ];
    const box = $("pf-stats");
    box.textContent = "";
    for (const [k, v] of items) {
      const d = document.createElement("div");
      d.className = "stat";
      const b = document.createElement("b");
      b.textContent = String(v);
      const sp = document.createElement("span");
      sp.textContent = t(k);
      d.append(b, sp);
      box.appendChild(d);
    }
  }

  function renderCamos(): void {
    const lv = currentLevel().level;
    const box = $("pf-camos");
    box.textContent = "";
    CAMOS.forEach((c, i) => {
      const open = camoUnlocked(i, lv, progress.missionsDone);
      const b = document.createElement("button");
      b.type = "button";
      b.className = `camo${open ? "" : " locked"}${settings.camo === i ? " on" : ""}`;
      const sw = document.createElement("i");
      if (!swatchCache.has(i)) swatchCache.set(i, camoSwatch(i));
      sw.style.background = swatchCache.get(i)!;
      sw.style.backgroundSize = "cover";
      const name = document.createElement("span");
      name.textContent = t(`camo_${c.key}` as I18nKey);
      b.append(sw, name);
      if (!open) {
        const req = document.createElement("small");
        req.textContent = c.missions ? t("reqMissions", { n: c.missions }) : t("reqLevel", { n: c.level });
        b.appendChild(req);
      }
      b.addEventListener("click", () => {
        if (!open) return;
        settings.camo = i;
        saveSettings();
        renderCamos();
        rebuildGun();
      });
      box.appendChild(b);
    });
  }

  function renderAll(): void {
    refreshDay();
    const lv = currentLevel();
    $("pf-level").textContent = String(lv.level);
    $("pf-xp-text").textContent = lv.need ? `${t("levelN", { n: lv.level })} · ${t("xpOf", { a: lv.into, b: lv.need })}` : t("maxLevel");
    $("pf-bar").style.width = `${lv.need ? (lv.into / lv.need) * 100 : 100}%`;
    renderMissions();
    renderStats();
    renderCamos();
  }

  function open(): void {
    renderAll();
    if (preview) return;
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    const scene = new THREE.Scene();
    scene.add(new THREE.HemisphereLight(0xdfe8ff, 0x3a3328, 1.5));
    const key = new THREE.DirectionalLight(0xffffff, 2.6);
    key.position.set(1, 2, 2);
    scene.add(key);
    const camera = new THREE.PerspectiveCamera(30, 1, 0.05, 10);
    camera.position.set(0, 0.03, 1.3);
    preview = { renderer, scene, camera, gun: null, raf: 0 };
    rebuildGun();
    let last = performance.now(), time = 0;
    const frame = (now: number) => {
      if (!preview) return;
      time += Math.min(0.05, (now - last) / 1000);
      last = now;
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (canvas.width !== Math.round(w * renderer.getPixelRatio()) || canvas.height !== Math.round(h * renderer.getPixelRatio())) {
        renderer.setSize(w, h, false);
        camera.aspect = w / Math.max(1, h);
        camera.updateProjectionMatrix();
      }
      // Yandan görünüş etrafında hafifçe salınır
      if (preview.gun) preview.gun.rotation.set(0.15, Math.PI / 2 + Math.sin(time * 0.7) * 0.5, 0);
      renderer.render(scene, camera);
      preview.raf = requestAnimationFrame(frame);
    };
    preview.raf = requestAnimationFrame(frame);
  }

  function close(): void {
    if (!preview) return;
    cancelAnimationFrame(preview.raf);
    preview.gun?.traverse((o) => (o as THREE.Mesh).geometry?.dispose());
    preview.renderer.dispose();
    preview = null;
  }

  return { open, close };
}
