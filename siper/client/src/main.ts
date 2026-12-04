/**
 * GİRİŞ NOKTASI: menüler, ayarlar, yükleme ekranı ve oyunun başlatılması.
 */
import "./styles.css";
import { Game } from "./game/Game.ts";
import { wakeServer } from "./net/connection.ts";
import { isTouchDevice } from "./input/controls.ts";
import { applyI18n, getLang, setLang, t } from "./ui/i18n.ts";
import { saveSettings, settings, type Quality } from "./settings.ts";

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;

const menu = $("menu");
const settingsEl = $("settings");
const loading = $("loading");
const touch = $("touch");
const rotate = $("rotate");
const status = $("menu-status");
const nameInput = $<HTMLInputElement>("name-input");

let game: Game | null = null;
let inGame = false;
let loadAbort: AbortController | null = null;

// ---------------------------------------------------------------------------
// Başlangıç
// ---------------------------------------------------------------------------

if (!isTouchDevice) document.body.classList.add("desktop");
applyI18n();
$("lang-btn").textContent = getLang() === "tr" ? "English" : "Türkçe";
nameInput.value = settings.name || `Asker${Math.floor(Math.random() * 900 + 100)}`;

try {
  game = new Game($<HTMLCanvasElement>("game"), {
    onExit(reason) { exitToMenu(reason); },
    onStatus(text) { status.textContent = text; showToast(text); },
  });
} catch (e) {
  console.error(e);
  status.textContent = "WebGL desteklenmiyor / WebGL not supported";
  $<HTMLButtonElement>("play-btn").disabled = true;
}

// Serbest kamera test modu: ?cam=x,y,z,yaw,pitch (sunucusuz harita görüntüsü)
const camParam = new URLSearchParams(location.search).get("cam");
if (game && camParam) {
  const [x, y, z, yaw, pitch] = camParam.split(",").map(Number);
  menu.classList.add("hidden");
  void game.load(() => {}).then(() => {
    const draw = () => { game!.debugView(x, y, z, yaw || 0, pitch || 0); requestAnimationFrame(draw); };
    draw();
    document.body.dataset.ready = "1";
  });
}

// Test ve hata ayıklama için (tarayıcı konsolundan erişim)
(window as unknown as { __siper: unknown }).__siper = { get game() { return game; } };

// ---------------------------------------------------------------------------
// Menü
// ---------------------------------------------------------------------------

$("lang-btn").addEventListener("click", () => {
  setLang(getLang() === "tr" ? "en" : "tr");
  $("lang-btn").textContent = getLang() === "tr" ? "English" : "Türkçe";
});

$("play-btn").addEventListener("click", () => void play());
nameInput.addEventListener("keydown", (e) => { if (e.key === "Enter") void play(); });

async function play(): Promise<void> {
  if (!game || inGame) return;
  const name = nameInput.value.trim().slice(0, 16);
  settings.name = name;
  saveSettings();
  status.textContent = "";
  game.audio.unlock();
  enterFullscreen();

  loadAbort = new AbortController();
  const signal = loadAbort.signal;
  showLoading(t("loadingAssets"), 0, "");
  try {
    // Dokular ve sunucu uyandırma aynı anda başlar (bekleme süresi kısalır)
    const texturesP = game.load((k) => setProgress(k * 0.5));
    let serverUrl = "";
    const serverP = wakeServer((sec) => {
      if (sec >= 2) {
        $("loading-title").textContent = t("wakingServer");
        $("loading-detail").textContent = `${t("wakingDetail")} (${sec} sn)`;
        setProgress(0.5 + Math.min(0.4, sec / 75));
      }
    }, signal).then((u) => { serverUrl = u; });
    await Promise.all([texturesP, serverP]);
    if (signal.aborted) throw new Error("aborted");
    $("loading-title").textContent = t("connecting");
    $("loading-detail").textContent = "";
    setProgress(0.95);
    await game.join(serverUrl, name);
    setProgress(1);
    startGame();
  } catch (e) {
    const msg = (e as Error)?.message ?? String(e);
    console.warn("Başlatılamadı:", e);
    hideLoading();
    if (msg !== "aborted") status.textContent = msg === "timeout" ? t("serverDown") : `${t("joinFailed")}: ${msg}`;
  }
}

$("loading-cancel").addEventListener("click", () => {
  loadAbort?.abort();
  hideLoading();
});

function startGame(): void {
  hideLoading();
  menu.classList.add("hidden");
  touch.classList.toggle("hidden", !isTouchDevice);
  inGame = true;
  game!.start();
  checkOrientation();
}

function exitToMenu(reason = ""): void {
  inGame = false;
  touch.classList.add("hidden");
  settingsEl.classList.add("hidden");
  rotate.classList.add("hidden");
  menu.classList.remove("hidden");
  status.textContent = reason;
  if (document.pointerLockElement) document.exitPointerLock();
}

function showLoading(title: string, k: number, detail: string): void {
  loading.classList.remove("hidden");
  $("loading-title").textContent = title;
  $("loading-detail").textContent = detail;
  setProgress(k);
}
function hideLoading(): void {
  loading.classList.add("hidden");
}
function setProgress(k: number): void {
  $("loading-bar").style.width = `${Math.round(Math.max(0, Math.min(1, k)) * 100)}%`;
}

let toastTimer = 0;
function showToast(text: string): void {
  const el = $("announce");
  if (!text) { el.classList.remove("show"); return; }
  el.textContent = text;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => el.classList.remove("show"), 4000);
}

/** Telefonda tam ekran + yatay kilit (Android Chrome destekler; iPhone Safari desteklemez). */
function enterFullscreen(): void {
  if (!isTouchDevice) return;
  const el = document.documentElement as HTMLElement & { webkitRequestFullscreen?: () => void };
  const req = el.requestFullscreen?.bind(el) ?? el.webkitRequestFullscreen?.bind(el);
  if (!req || document.fullscreenElement) return;
  Promise.resolve(req({ navigationUI: "hide" } as FullscreenOptions))
    .then(() => (screen.orientation as ScreenOrientation & { lock?: (o: string) => Promise<void> }).lock?.("landscape"))
    .catch(() => { /* desteklenmiyor: sorun değil */ });
}

/** Oyundayken telefon dik tutulursa "yan çevir" uyarısı. */
function checkOrientation(): void {
  const portrait = isTouchDevice && window.innerHeight > window.innerWidth;
  rotate.classList.toggle("hidden", !(inGame && portrait));
}
window.addEventListener("resize", checkOrientation);
screen.orientation?.addEventListener?.("change", checkOrientation);

// ---------------------------------------------------------------------------
// Ayarlar
// ---------------------------------------------------------------------------

const sens = $<HTMLInputElement>("set-sens");
const sensVal = $<HTMLOutputElement>("set-sens-val");
const quality = $<HTMLSelectElement>("set-quality");
const vibrate = $<HTMLInputElement>("set-vibrate");
const blood = $<HTMLInputElement>("set-blood");
const adsHold = $<HTMLInputElement>("set-adshold");

function fillSettings(): void {
  sens.value = String(settings.sens);
  sensVal.textContent = settings.sens.toFixed(2);
  quality.value = settings.quality;
  vibrate.checked = settings.vibrate;
  blood.checked = settings.blood;
  adsHold.checked = settings.adsHold;
}

function openSettings(): void {
  fillSettings();
  $("leave-btn").classList.toggle("hidden", !inGame);
  settingsEl.classList.remove("hidden");
  if (inGame) game?.setPaused(true);
  if (document.pointerLockElement) document.exitPointerLock();
}

function closeSettings(): void {
  settingsEl.classList.add("hidden");
  if (inGame) game?.setPaused(false);
}

sens.addEventListener("input", () => {
  settings.sens = Number(sens.value);
  sensVal.textContent = settings.sens.toFixed(2);
  saveSettings();
});
quality.addEventListener("change", () => {
  settings.quality = quality.value as Quality;
  saveSettings();
  game?.applySettings();
});
for (const [el, key] of [[vibrate, "vibrate"], [blood, "blood"], [adsHold, "adsHold"]] as const) {
  el.addEventListener("change", () => {
    settings[key] = el.checked;
    saveSettings();
    game?.applySettings();
  });
}

$("settings-btn").addEventListener("click", openSettings);
$("settings-close").addEventListener("click", closeSettings);
$("leave-btn").addEventListener("click", () => {
  void game?.leave();
  exitToMenu();
});
if (game) {
  game.controls.onMenu = () => {
    if (!inGame) return;
    if (settingsEl.classList.contains("hidden")) openSettings();
    else closeSettings();
  };
}

// ---------------------------------------------------------------------------
// Uygulama gibi çalışma (PWA): çevrimdışı önbellek
// ---------------------------------------------------------------------------

if (import.meta.env.PROD && "serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("./sw.js").catch(() => { /* önemli değil */ });
  });
}
