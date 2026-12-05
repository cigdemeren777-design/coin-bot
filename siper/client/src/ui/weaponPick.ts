/**
 * Ana silah seçici: menüde ve ölüm ekranında aynı düğme grubu.
 * Seçim ayarlara kaydedilir; oyundayken sunucuya da bildirilir.
 */
import { PRIMARY_IDS, weaponById } from "@siper/shared/weapons";
import { getLang } from "./i18n.ts";
import { saveSettings, settings } from "../settings.ts";

/** Düğmelerde kısa adlar (dar ekran). */
const SHORT: Record<number, { tr: string; en: string }> = {
  0: { tr: "Tüfek", en: "Rifle" },
  2: { tr: "Makineli", en: "SMG" },
  3: { tr: "Pompalı", en: "Shotgun" },
  4: { tr: "Nişancı", en: "Sniper" },
};

export function shortWeaponName(id: number): string {
  return SHORT[id]?.[getLang()] ?? weaponById(id).name[getLang()];
}

const pickers: Array<{ el: HTMLElement; onPick?: (id: number) => void }> = [];

/** Kapsayıcıya düğmeleri koyar. `onPick`: seçim değişince (ayar zaten kaydedilir). */
export function mountWeaponPick(el: HTMLElement, onPick?: (id: number) => void): void {
  pickers.push({ el, onPick });
  renderAll();
}

/** Dil değişince veya seçim değişince tüm seçicileri yeniden çizer. */
export function renderAll(): void {
  for (const { el, onPick } of pickers) {
    el.textContent = "";
    for (const id of PRIMARY_IDS) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = shortWeaponName(id);
      b.classList.toggle("on", settings.primary === id);
      b.addEventListener("click", () => {
        settings.primary = id;
        saveSettings();
        renderAll();
        onPick?.(id);
      });
      el.appendChild(b);
    }
  }
}
