/**
 * KARAKTER EKRANI: forma ve ten rengi seçimi + dönen 3B önizleme.
 *
 * Önizleme için ekran açıkken küçük, ayrı bir çizici (renderer) çalışır;
 * ekran kapanınca bırakılır (telefonun belleği boşa harcanmasın).
 */
import * as THREE from "three";
import { packLook, SHIRT_COUNT, SKIN_COUNT } from "@siper/shared/look";
import { preloadCharacter, SHIRT_COLORS, SKIN_COLORS } from "../game/character.ts";
import { Avatar } from "../game/players.ts";
import { saveSettings, settings } from "../settings.ts";

interface Preview {
  renderer: THREE.WebGLRenderer;
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  avatar: Avatar;
  raf: number;
}

let preview: Preview | null = null;

const hex = (c: number) => `#${c.toString(16).padStart(6, "0")}`;

/** Renk düğmeleri: seçilen `on`. */
function swatches(box: HTMLElement, colors: readonly number[], get: () => number, set: (i: number) => void): () => void {
  box.textContent = "";
  const btns = colors.map((c, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "swatch";
    b.style.background = hex(c);
    b.setAttribute("aria-label", `${i + 1}`);
    b.addEventListener("click", () => { set(i); show(); });
    box.appendChild(b);
    return b;
  });
  const show = () => btns.forEach((b, i) => b.classList.toggle("on", i === get()));
  show();
  return show;
}

/** Ekranı kurar; `open()` ile önizleme başlar, `close()` ile durur. */
export function mountLookPick(screen: HTMLElement, canvas: HTMLCanvasElement): { open(): Promise<void>; close(): void } {
  const refresh = () => preview?.avatar.setColor(packLook({ shirt: settings.shirt, skin: settings.skin }));
  swatches(screen.querySelector<HTMLElement>(".shirt-pick")!, SHIRT_COLORS.slice(0, SHIRT_COUNT), () => settings.shirt, (i) => {
    settings.shirt = i; saveSettings(); refresh();
  });
  swatches(screen.querySelector<HTMLElement>(".skin-pick")!, SKIN_COLORS.slice(0, SKIN_COUNT), () => settings.skin, (i) => {
    settings.skin = i; saveSettings(); refresh();
  });

  async function open(): Promise<void> {
    if (preview) return;
    await preloadCharacter();
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    renderer.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    const scene = new THREE.Scene();
    scene.add(new THREE.HemisphereLight(0xdfe8ff, 0x3a3328, 1.6));
    const sun = new THREE.DirectionalLight(0xffffff, 2.2);
    sun.position.set(2, 4, 3);
    scene.add(sun);
    const camera = new THREE.PerspectiveCamera(32, 1, 0.1, 20);
    camera.position.set(0, 1.15, 3.6);
    camera.lookAt(0, 0.95, 0);
    const avatar = new Avatar("", packLook({ shirt: settings.shirt, skin: settings.skin }));
    avatar.showName(false);
    avatar.setWeapon(settings.primary);
    scene.add(avatar.root);
    preview = { renderer, scene, camera, avatar, raf: 0 };
    let last = performance.now(), t = 0;
    const frame = (now: number) => {
      if (!preview) return;
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      t += dt;
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (canvas.width !== Math.round(w * renderer.getPixelRatio()) || canvas.height !== Math.round(h * renderer.getPixelRatio())) {
        renderer.setSize(w, h, false);
        camera.aspect = w / Math.max(1, h);
        camera.updateProjectionMatrix();
      }
      // Yavaşça döner (her yönden görünsün)
      avatar.update(dt, 0, 0, 0, Math.PI + Math.sin(t * 0.6) * 1.2, 0, 0, true, false, t);
      avatar.showName(false);
      renderer.render(scene, camera);
      preview.raf = requestAnimationFrame(frame);
    };
    preview.raf = requestAnimationFrame(frame);
  }

  function close(): void {
    if (!preview) return;
    cancelAnimationFrame(preview.raf);
    preview.avatar.dispose();
    preview.renderer.dispose();
    preview = null;
  }

  return { open, close };
}
