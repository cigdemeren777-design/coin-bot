/**
 * OYUNCUNUN İLERLEMESİ (telefonda saklanır)
 *
 * Kurallar `@siper/shared/progress` içinde; burası yalnızca kaydı okur/yazar ve
 * değişiklikleri dinleyenlere (menü, oyun ekranı) haber verir. Hesap yok: veri bu
 * tarayıcıya aittir. Tarayıcı verisi silinirse ilerleme de sıfırlanır.
 */
import {
  applyEvent, camoUnlocked, dayKey, levelOf, rollDay, sanitize,
  type ApplyResult, type Progress, type ProgressEvent,
} from "@siper/shared/progress";
import { settings } from "./settings.ts";

const KEY = "siper.progress";

function load(): Progress {
  let raw: unknown = null;
  try { raw = JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { /* bozuk kayıt: sıfırdan */ }
  return sanitize(raw, dayKey(new Date()));
}

export const progress: Progress = load();

function save(): void {
  try { localStorage.setItem(KEY, JSON.stringify(progress)); } catch { /* özel mod: kaydedilemez */ }
}

/** Gün değiştiyse günlük görevleri yeniler (menü açılırken ve olaylarda çağrılır). */
export function refreshDay(): void {
  const before = progress.day;
  rollDay(progress, dayKey(new Date()));
  if (progress.day !== before) save();
}

/** Olayı işler ve kaydeder. */
export function record(e: ProgressEvent): ApplyResult {
  refreshDay();
  const r = applyEvent(progress, e);
  save();
  return r;
}

export function currentLevel(): ReturnType<typeof levelOf> {
  return levelOf(progress.xp);
}

/** Oyunda kullanılacak kaplama: seçili ama açılmamışsa standart. */
export function activeCamo(): number {
  const lv = currentLevel().level;
  return camoUnlocked(settings.camo, lv, progress.missionsDone) ? settings.camo : 0;
}
