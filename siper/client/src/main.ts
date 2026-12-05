/**
 * GİRİŞ NOKTASI: menüler, ayarlar, yükleme ekranı ve oyunun başlatılması.
 */
import "./styles.css";
import { Game } from "./game/Game.ts";
import { noteHealth, serverProtocol, wakeServer } from "./net/connection.ts";
import { PROTOCOL } from "@siper/shared/version";
import { fetchServers, lookupPrivate, measurePing, pickQuickServer } from "./net/lobby.ts";
import type { JoinTarget, RoomInfo } from "./game/Game.ts";
import { MODE_IDS } from "@siper/shared/modes";
import { cleanRoomSettings, MAX_PLAYERS, MODES, normalizeCode, PUBLIC_SERVERS, ROOM_KILLS, ROOM_SIZES, ROOM_TIMES, type RoomSettings, type ServerListEntry } from "@siper/shared/servers";
import { getMap, MAP_IDS } from "@siper/shared/maps/index";
import { validWeather } from "@siper/shared/weather";
import { isTouchDevice } from "./input/controls.ts";
import { applyI18n, getLang, setLang, t } from "./ui/i18n.ts";
import { mountProfile, updateLevelChip } from "./ui/profile.ts";
import { measureScreenHz, screenHz } from "./refresh.ts";
import { mountWeaponPick, renderAll as renderWeaponPicks } from "./ui/weaponPick.ts";
import { mountLookPick } from "./ui/lookPick.ts";
import { applyLayout, openLayoutEditor } from "./input/layout.ts";
import { saveSettings, settings, type Quality, type VoiceMode } from "./settings.ts";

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
// Ad kalıcı: ilk açılışta rastgele bir ad verilir ve hemen kaydedilir; sonra
// oyuncu her değiştirdiğinde (harf harf) kaydedilir. Bir dahaki açılışta aynı ad gelir.
if (!settings.name) { settings.name = `Asker${Math.floor(Math.random() * 900 + 100)}`; saveSettings(); }
nameInput.value = settings.name;
/** Ad kutularından biri değişince kaydet (boş bırakılırsa eski ad korunur). */
function saveName(raw: string): void {
  const v = raw.trim().slice(0, 16);
  if (v && v !== settings.name) { settings.name = v; saveSettings(); }
}
nameInput.addEventListener("input", () => saveName(nameInput.value));
nameInput.addEventListener("blur", () => { if (!nameInput.value.trim()) nameInput.value = settings.name; });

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
  const camMap = new URLSearchParams(location.search).get("map") ?? "depo";
  const camNight = new URLSearchParams(location.search).get("night") === "1";
  // ?weather=1 yağmur, 2 kum fırtınası
  const camWeather = Number(new URLSearchParams(location.search).get("weather") ?? 0);
  void game.load(() => {}, camMap).then(() => game!.setMap(camMap, undefined, camNight, camWeather)).then(() => {
    const qp = new URLSearchParams(location.search);
    if (qp.get("dolls") === "1") game!.debugDolls(x, z, yaw || 0, Number(qp.get("only") ?? -1));
    // ?props=0110...: eşya durumları (kapı açık, cam kırık...) görüntü testi için
    if (qp.get("props")) game!.debugProps(qp.get("props")!);
    // ?view=x,y,z,yaw,pitch: karakterler yerinde kalır, kamera başka yerden bakar (yakın çekim)
    const [vx, vy, vz, vyaw, vpitch] = (qp.get("view") ?? camParam).split(",").map(Number);
    const draw = () => { game!.debugView(vx, vy, vz, vyaw || 0, vpitch || 0); requestAnimationFrame(draw); };
    draw();
    document.body.dataset.ready = "1";
  });
}

// Menü müziği: tarayıcı sesi ancak ilk dokunuştan sonra açar
if (game && !camParam) {
  const first = () => {
    game!.audio.unlock();
    if (!inGame) game!.audio.music(true);
  };
  document.addEventListener("pointerdown", first, { once: true });
}

// Test ve hata ayıklama için (tarayıcı konsolundan erişim)
(window as unknown as { __siper: unknown }).__siper = { get game() { return game; } };

// ---------------------------------------------------------------------------
// Menü
// ---------------------------------------------------------------------------

$("lang-btn").addEventListener("click", () => {
  setLang(getLang() === "tr" ? "en" : "tr");
  $("lang-btn").textContent = getLang() === "tr" ? "English" : "Türkçe";
  showPickedMap();
  for (const show of roomPickers) show();
  renderWeaponPicks();
  updateLevelChip();
});

// Karakter ekranı: forma ve ten rengi (dönen önizlemeyle)
const lookEl = $("look");
const lookPick = mountLookPick(lookEl, $<HTMLCanvasElement>("look-canvas"));
$("look-btn").addEventListener("click", () => { showScreen(lookEl); void lookPick.open(); });
$("look-back").addEventListener("click", () => showScreen(menu));

// Profil: seviye, günlük görevler, istatistikler, silah kaplaması
const profileEl = $("profile");
const profile = mountProfile($<HTMLCanvasElement>("pf-canvas"));
const openProfile = () => { showScreen(profileEl); profile.open(); };
$("profile-btn").addEventListener("click", openProfile);
$("level-chip").addEventListener("click", openProfile);
$("profile-back").addEventListener("click", () => showScreen(menu));
updateLevelChip();

// Ana silah seçimi (menüde; ölüm ekranında da değiştirilebilir)
mountWeaponPick($("menu-weapon"));

$("play-btn").addEventListener("click", () => void enter({ kind: "quick" }, status));
nameInput.addEventListener("keydown", (e) => { if (e.key === "Enter") void enter({ kind: "quick" }, status); });

/** Menüden seçilen hedef: oyun içi hedeflere ek olarak "hızlı oyun" ve "koda katıl". */
type MenuTarget = JoinTarget | { kind: "quick" } | { kind: "code"; code: string; password: string };

/** Uyanmış ve cevap veren sunucu adresi (bir kez bulunur, sonra tekrar kullanılır). */
let serverUrl = "";

/** Sunucuyu uyandırır (gerekirse); yükleme çubuğunun `from..to` aralığını kullanır. */
async function ensureServer(signal: AbortSignal, from: number, to: number): Promise<string> {
  if (serverUrl) {
    // Hâlâ ayakta mı? (Uzun süre menüde kalınırsa ücretsiz sunucu uyumuş olabilir)
    try {
      const r = await fetch(`${serverUrl}/health`, { cache: "no-store", signal: AbortSignal.timeout(4000) });
      if (r.ok) { noteHealth(await r.json()); return serverUrl; }
    } catch { /* yeniden uyandır */ }
  }
  serverUrl = await wakeServer((sec) => {
    if (sec >= 2) {
      $("loading-title").textContent = t("wakingServer");
      $("loading-detail").textContent = `${t("wakingDetail")} (${sec} sn)`;
      setProgress(from + (to - from) * Math.min(1, sec / 75));
    }
  }, signal);
  return serverUrl;
}

/** Hata metnini kullanıcıya uygun mesaja çevirir. */
function errorText(e: unknown): string {
  const msg = (e as Error)?.message ?? String(e);
  if (msg === "timeout") return t("serverDown");
  if (msg === "password") return t("wrongPassword");
  if (/dolu|full|locked/i.test(msg)) return t("serverFull");
  return `${t("joinFailed")}: ${msg}`;
}

/** Odaya gir: dokular + sunucu uyandırma paralel, sonra katılım. */
async function enter(target: MenuTarget, statusEl: HTMLElement): Promise<void> {
  if (!game || inGame) return;
  saveName(nameInput.value);
  const name = settings.name;
  statusEl.textContent = "";
  game.audio.unlock();
  enterFullscreen();

  loadAbort = new AbortController();
  const signal = loadAbort.signal;
  showLoading(t("loadingAssets"), 0, "");
  try {
    // Hangi arenaya girileceği biliniyorsa onun dokularını şimdiden indir
    const guessMap = target.kind === "public" ? (PUBLIC_SERVERS.find((s) => s.id === target.serverId)?.map ?? "depo")
      : target.kind === "create" ? target.settings.map : "depo";
    const [, url] = await Promise.all([
      game.load((k) => setProgress(k * 0.5), guessMap),
      ensureServer(signal, 0.5, 0.9),
    ]);
    if (signal.aborted) throw new Error("aborted");
    // Sunucu ile sayfa farklı sürümdeyse bozuk ekran yerine açık uyarı
    if (serverProtocol !== PROTOCOL) {
      hideLoading();
      statusEl.textContent = serverProtocol < PROTOCOL ? t("serverOld") : t("clientOld");
      statusEl.scrollIntoView({ block: "nearest" });
      return;
    }
    $("loading-title").textContent = t("connecting");
    $("loading-detail").textContent = "";
    setProgress(0.95);

    // Menü hedefini gerçek oda hedefine çevir
    let jt: JoinTarget;
    if (target.kind === "quick") {
      const id = pickQuickServer(await fetchServers(url));
      if (id < 0) throw new Error("full");
      jt = { kind: "public", serverId: id };
    } else if (target.kind === "code") {
      const r = await lookupPrivate(url, target.code);
      if (!r.ok) {
        hideLoading();
        statusEl.textContent = r.reason === "full" ? t("roomFull") : r.reason === "network" ? t("serverDown") : r.reason === "bad_code" ? t("codeInvalid") : t("codeNotFound");
        return;
      }
      // Şifreli oda: şifre yazılmadıysa önce kutuyu göster
      if (r.locked && !target.password) {
        hideLoading();
        joinPassword.classList.remove("hidden");
        joinPassword.focus();
        statusEl.textContent = t("needPassword");
        statusEl.scrollIntoView({ block: "nearest" });
        return;
      }
      jt = { kind: "room", roomId: r.roomId, password: target.password };
    } else {
      jt = target;
    }

    await game.join(url, name, jt);
    setProgress(1);
    startGame();
    const info = await game.waitRoomInfo();
    showRoomInfo(info);
    if (target.kind === "create" && info?.code) showToast(t("roomCreated", { code: info.code }));
  } catch (e) {
    console.warn("Başlatılamadı:", e);
    hideLoading();
    if ((e as Error)?.message !== "aborted") statusEl.textContent = errorText(e);
  }
}

// ---------------------------------------------------------------------------
// Sunucu listesi
// ---------------------------------------------------------------------------

const serversEl = $("servers");
const serverListEl = $("server-list");
const serversStatus = $("servers-status");
let serversTimer = 0;
let lastPing = -1;

function showScreen(el: HTMLElement): void {
  for (const s of [menu, serversEl, privateEl, lookEl, profileEl]) s.classList.toggle("hidden", s !== el);
  if (el !== lookEl) lookPick.close();
  if (el !== profileEl) profile.close();
  // Maçtan dönünce seviye rozeti güncel olsun
  if (el === menu) updateLevelChip();
}

/** Listeyi çizer (veri yoksa 10 boş satır). */
function renderServers(list: ServerListEntry[] | null): void {
  const lang = getLang();
  const rows = list ?? PUBLIC_SERVERS.map((s) => ({ ...s, players: -1, max: MAX_PLAYERS }));
  serverListEl.textContent = "";
  for (const s of rows) {
    const b = document.createElement("button");
    b.className = "srv-row";
    const full = s.players >= s.max;
    b.disabled = full || s.players < 0;
    const mapName = getMap(s.map).name[lang];
    const pingCls = lastPing < 0 ? "" : lastPing < 80 ? "ping-good" : lastPing < 150 ? "ping-mid" : "ping-bad";
    b.innerHTML = `<span><b></b></span><span class="mm"></span>` +
      `<span class="pl ${full ? "full" : s.players > 0 ? "some" : ""}"></span><span class="${pingCls}"></span>`;
    (b.querySelector("b") as HTMLElement).textContent = s.name[lang];
    // Yağmurlu/kum fırtınalı sunucularda havası da yazar
    const wx = s.weather === 1 ? ` · ${t("wRain")}` : s.weather === 2 ? ` · ${t("wSandLong")}` : "";
    (b.querySelector(".mm") as HTMLElement).textContent = `${mapName} · ${MODES[s.mode][lang]}${wx}`;
    (b.querySelector(".pl") as HTMLElement).textContent = s.players < 0 ? "–" : full ? `${t("full")} ${s.players}/${s.max}` : `${s.players}/${s.max}`;
    (b.children[3] as HTMLElement).textContent = lastPing < 0 ? "–" : `${lastPing} ms`;
    b.addEventListener("click", () => void enter({ kind: "public", serverId: s.id }, serversStatus));
    serverListEl.appendChild(b);
  }
}

async function refreshServers(): Promise<void> {
  if (!serverUrl) return;
  try {
    const [list, ping] = await Promise.all([fetchServers(serverUrl), measurePing(serverUrl)]);
    lastPing = ping;
    if (!serversEl.classList.contains("hidden")) renderServers(list);
    serversStatus.textContent = "";
  } catch {
    serversStatus.textContent = t("serverDown");
  }
}

async function openServers(): Promise<void> {
  showScreen(serversEl);
  renderServers(null);
  serversStatus.textContent = t("refreshing");
  if (!serverUrl) {
    // Önce sunucuyu uyandır (iptal edilebilir yükleme ekranıyla)
    loadAbort = new AbortController();
    showLoading(t("wakingServer"), 0, "");
    try {
      await ensureServer(loadAbort.signal, 0, 1);
    } catch (e) {
      hideLoading();
      serversStatus.textContent = (e as Error)?.message === "aborted" ? "" : t("serverDown");
      return;
    } finally {
      hideLoading();
    }
  }
  await refreshServers();
  clearInterval(serversTimer);
  serversTimer = window.setInterval(() => {
    if (serversEl.classList.contains("hidden") || inGame) { clearInterval(serversTimer); return; }
    void refreshServers();
  }, 4000);
}

$("servers-btn").addEventListener("click", () => void openServers());
$("servers-refresh").addEventListener("click", () => { serversStatus.textContent = t("refreshing"); void refreshServers(); });
$("servers-back").addEventListener("click", () => { clearInterval(serversTimer); showScreen(menu); });

// ---------------------------------------------------------------------------
// Özel oda
// ---------------------------------------------------------------------------

const privateEl = $("private");
const privateStatus = $("private-status");
const codeInput = $<HTMLInputElement>("code-input");
// Davet linkiyle gelen arkadaş ana menüyü görmeden adını buradan yazabilsin
const privateName = $<HTMLInputElement>("private-name");
privateName.addEventListener("input", () => { nameInput.value = privateName.value; saveName(privateName.value); });
nameInput.addEventListener("input", () => { privateName.value = nameInput.value; });
privateName.value = nameInput.value;

$("private-btn").addEventListener("click", () => { privateStatus.textContent = ""; showScreen(privateEl); });
$("private-back").addEventListener("click", () => showScreen(menu));
// --- Oda ayarları: seçimler hatırlanır, oda kurulurken sunucuya gönderilir ---
/** Kayıtlı oda ayarları (şifre kaydedilmez). */
function loadRoomSettings(): RoomSettings {
  let saved: Partial<RoomSettings> = {};
  try { saved = JSON.parse(localStorage.getItem("siper.room") ?? "{}") as Partial<RoomSettings>; } catch { /* yok say */ }
  // Eski sürümde yalnız arena saklanıyordu
  saved.map ??= localStorage.getItem("siper.map") ?? undefined;
  return cleanRoomSettings(saved, MAP_IDS);
}
const roomCfg = loadRoomSettings();
function saveRoomSettings(): void {
  const { password: _pw, ...rest } = roomCfg;
  localStorage.setItem("siper.room", JSON.stringify(rest));
}

const mapButtons = Array.from(document.querySelectorAll<HTMLButtonElement>("#map-pick button"));
function showPickedMap(): void {
  for (const btn of mapButtons) {
    btn.classList.toggle("on", btn.dataset.map === roomCfg.map);
    btn.querySelector("span")!.textContent = getMap(btn.dataset.map!).name[getLang()];
  }
}
for (const btn of mapButtons) btn.addEventListener("click", () => {
  roomCfg.map = btn.dataset.map!;
  saveRoomSettings();
  showPickedMap();
});
showPickedMap();

/**
 * Seçenek düğme grubu (ör. 5/10/15 dk). `values` boşsa HTML'deki düğmeler
 * kullanılır (data-v). Seçilen değer `on` sınıfıyla işaretlenir.
 */
function segPicker(id: string, values: readonly number[], label: (v: number) => string, get: () => number, set: (v: number) => void): () => void {
  const box = $(id);
  if (values.length) {
    box.textContent = "";
    for (const v of values) {
      const b = document.createElement("button");
      b.dataset.v = String(v);
      box.appendChild(b);
    }
  }
  const btns = Array.from(box.querySelectorAll<HTMLButtonElement>("button"));
  const show = () => {
    for (const b of btns) {
      const v = Number(b.dataset.v);
      b.classList.toggle("on", v === get());
      if (values.length) b.textContent = label(v);
    }
  };
  for (const b of btns) b.addEventListener("click", () => { set(Number(b.dataset.v)); saveRoomSettings(); show(); });
  show();
  return show;
}
/** Mod düğmeleri: kısa adlar (sıra MODE_IDS). Silah Oyunu'nda hedef sabit (6 silah): hedef seçimi soluklaşır. */
const MODE_SHORT = ["mFfa", "mTdm", "mGg", "mKnife", "mBomb"] as const;
function showModeExtras(): void {
  // Silah Oyunu'nda hedef sabit; Bomba modunda 5 raunt alan kazanır (süre ve hedef geçersiz)
  $("kills-field").classList.toggle("dim", roomCfg.mode === "gungame" || roomCfg.mode === "bomb");
  $("pick-time").closest(".field")?.classList.toggle("dim", roomCfg.mode === "bomb");
}
const roomPickers = [
  segPicker("pick-mode", MODE_IDS.map((_, i) => i), (i) => t(MODE_SHORT[i]), () => MODE_IDS.indexOf(roomCfg.mode),
    (i) => { roomCfg.mode = MODE_IDS[i] ?? "ffa"; showModeExtras(); }),
  segPicker("pick-night", [], String, () => (roomCfg.night ? 1 : 0), (v) => { roomCfg.night = v === 1; }),
  segPicker("pick-weather", [], String, () => roomCfg.weather, (v) => { roomCfg.weather = validWeather(v); }),
  segPicker("pick-time", ROOM_TIMES, (v) => `${v} ${t("minutes")}`, () => roomCfg.time, (v) => { roomCfg.time = v; }),
  segPicker("pick-kills", ROOM_KILLS, String, () => roomCfg.kills, (v) => { roomCfg.kills = v; }),
  segPicker("pick-max", ROOM_SIZES, String, () => roomCfg.max, (v) => { roomCfg.max = v; }),
];
showModeExtras();
const roomPassword = $<HTMLInputElement>("room-password");

$("private-create").addEventListener("click", () => {
  void enter({ kind: "create", settings: { ...roomCfg, password: roomPassword.value.trim() } }, privateStatus);
});

// Şifreli odaya katılırken: şifre kutusu ancak gerekince görünür
const joinPassword = $<HTMLInputElement>("join-password");
const joinByCode = () => {
  const code = normalizeCode(codeInput.value);
  if (!code) { privateStatus.textContent = t("codeInvalid"); return; }
  codeInput.value = code;
  void enter({ kind: "code", code, password: joinPassword.value.trim() }, privateStatus);
};
joinPassword.addEventListener("keydown", (e) => { if (e.key === "Enter") joinByCode(); });
codeInput.addEventListener("input", () => joinPassword.classList.add("hidden"));
$("private-join").addEventListener("click", joinByCode);
codeInput.addEventListener("keydown", (e) => { if (e.key === "Enter") joinByCode(); });

/** Adres çubuğundaki ?oda= değerini ayarlar/siler (diğer parametreler korunur). */
function setRoomParam(code: string): void {
  const u = new URL(location.href);
  if (code) u.searchParams.set("oda", code); else u.searchParams.delete("oda");
  history.replaceState(null, "", u.toString());
}

function inviteLink(code: string): string {
  const u = new URL(location.href);
  u.search = "";
  u.hash = "";
  u.searchParams.set("oda", code);
  const srv = new URLSearchParams(location.search).get("server");
  if (srv) u.searchParams.set("server", srv);
  return u.toString();
}

/** Odaya girince: köşedeki etiket, menüdeki kod kutusu, adres çubuğu. */
function showRoomInfo(info: RoomInfo | null): void {
  const label = $("roomlabel");
  const box = $("room-box");
  if (!info) { label.textContent = ""; box.classList.add("hidden"); return; }
  if (info.code) {
    label.innerHTML = `${t("privateLabel")}: <b></b>`;
    (label.querySelector("b") as HTMLElement).textContent = info.code;
    $("room-code").textContent = info.code;
    box.classList.remove("hidden");
    setRoomParam(info.code);
  } else {
    const def = PUBLIC_SERVERS.find((s) => s.id === info.serverId);
    const mode = MODES[(info.mode as keyof typeof MODES)] ?? MODES.ffa;
    label.textContent = `${def ? def.name[getLang()] : info.serverName} · ${getMap(info.map).name[getLang()]}`;
    box.classList.add("hidden");
    setRoomParam("");
  }
}

/** Davet linkini paylaş (telefonun paylaş menüsü) ya da panoya kopyala. */
async function shareInvite(): Promise<void> {
  const code = game?.roomInfo()?.code;
  if (!code) return;
  const url = inviteLink(code);
  const text = t("shareText", { code });
  try {
    if (navigator.share) { await navigator.share({ title: "Siper", text, url }); return; }
  } catch { /* paylaşım iptal edildi: panoya kopyalamayı dene */ }
  try {
    await navigator.clipboard.writeText(`${text} ${url}`);
    showToast(t("linkCopied", { code }));
  } catch {
    showToast(url);
  }
}
$("share-btn").addEventListener("click", () => void shareInvite());

// Davet linkiyle gelindiyse: özel oda ekranı, kod hazır
{
  const invited = normalizeCode(new URLSearchParams(location.search).get("oda"));
  if (invited && !camParam) {
    codeInput.value = invited;
    showScreen(privateEl);
    privateStatus.textContent = t("invited", { code: invited });
  }
}

$("loading-cancel").addEventListener("click", () => {
  loadAbort?.abort();
  hideLoading();
});

function startGame(): void {
  hideLoading();
  menu.classList.add("hidden");
  serversEl.classList.add("hidden");
  privateEl.classList.add("hidden");
  touch.classList.toggle("hidden", !isTouchDevice);
  // Kayıtlı düğme düzeni / sol el modu (katman görünürken ölçülür)
  if (isTouchDevice) applyLayout();
  game!.audio.music(false);
  inGame = true;
  game!.start();
  checkOrientation();
}

function exitToMenu(reason = ""): void {
  inGame = false;
  game?.audio.music(true);
  showRoomInfo(null);
  setRoomParam("");
  showScreen(menu);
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

/**
 * "Telefonu yan çevir" uyarısı kullanıcı isteğiyle kapalı: oyun dik tutulunca da
 * çalışır (yalnız ekran dar olur). Uyarı ekranı hiç gösterilmez.
 */
function checkOrientation(): void {
  rotate.classList.add("hidden");
}

// ---------------------------------------------------------------------------
// Ayarlar
// ---------------------------------------------------------------------------

const sens = $<HTMLInputElement>("set-sens");
const sensVal = $<HTMLOutputElement>("set-sens-val");
const quality = $<HTMLSelectElement>("set-quality");
const vibrate = $<HTMLInputElement>("set-vibrate");
const blood = $<HTMLInputElement>("set-blood");
const adsHold = $<HTMLInputElement>("set-adshold");
const sharp = $<HTMLInputElement>("set-sharp");
const sharpVal = $<HTMLOutputElement>("set-sharp-val");
const autoFire = $<HTMLInputElement>("set-autofire");
const leftHand = $<HTMLInputElement>("set-lefthand");
const aimAssist = $<HTMLInputElement>("set-aimassist");
/** Kaydırıcı + değer etiketi (yüzde veya ondalık) bağlar. */
function rangeSetting(id: string, key: "adsSens" | "sfxVol" | "musicVol" | "voiceVol", fmt: (v: number) => string): () => void {
  const input = $<HTMLInputElement>(id);
  const out = $<HTMLOutputElement>(`${id}-val`);
  const show = () => { input.value = String(settings[key]); out.textContent = fmt(settings[key]); };
  input.addEventListener("input", () => {
    settings[key] = Number(input.value);
    out.textContent = fmt(settings[key]);
    saveSettings();
    game?.applySettings();
  });
  return show;
}
const pct = (v: number) => `%${Math.round(v * 100)}`;
const rangeShows = [
  rangeSetting("set-adssens", "adsSens", (v) => v.toFixed(2)),
  rangeSetting("set-sfx", "sfxVol", pct),
  rangeSetting("set-music", "musicVol", pct),
  rangeSetting("set-voicevol", "voiceVol", pct),
];
const voiceSel = $<HTMLSelectElement>("set-voice");
/** Keskinlik kaydırıcısı: en sol (45) = otomatik, 50..100 = gerçek çözünürlüğün yüzdesi. */
function showSharp(): void {
  sharpVal.textContent = settings.sharp >= 50 ? `%${settings.sharp}` : t("qAuto");
}

function fillSettings(): void {
  sens.value = String(settings.sens);
  sensVal.textContent = settings.sens.toFixed(2);
  quality.value = settings.quality;
  showFps();
  if (!screenHz()) void measureScreenHz().then(showFps);
  vibrate.checked = settings.vibrate;
  blood.checked = settings.blood;
  adsHold.checked = settings.adsHold;
  autoFire.checked = settings.autoFire;
  leftHand.checked = settings.leftHand;
  aimAssist.checked = settings.aimAssist;
  voiceSel.value = settings.voiceMode;
  for (const f of rangeShows) f();
  sharp.value = String(settings.sharp >= 50 ? settings.sharp : 45);
  showSharp();
}

/** Oda sahibine: odadaki oyuncular ve "At" düğmeleri (ayarlar açılınca çizilir). */
function renderHostBox(): void {
  const box = $("host-box");
  const host = inGame && !!game?.isHost();
  box.classList.toggle("hidden", !host);
  if (!host || !game) return;
  const list = $("host-list");
  list.textContent = "";
  const others = game.otherPlayers();
  if (others.length === 0) {
    const p = document.createElement("div");
    p.className = "hint";
    p.textContent = t("noOthers");
    list.appendChild(p);
  }
  for (const o of others) {
    const row = document.createElement("div");
    row.className = "hb-row";
    const name = document.createElement("span");
    name.textContent = o.name;
    const btn = document.createElement("button");
    btn.className = "danger small";
    btn.textContent = t("kick");
    btn.addEventListener("click", () => {
      game?.kick(o.sid);
      row.remove();
    });
    row.append(name, btn);
    list.appendChild(row);
  }
}

function openSettings(): void {
  fillSettings();
  renderHostBox();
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
sharp.addEventListener("input", () => {
  const v = Number(sharp.value);
  settings.sharp = v >= 50 ? v : 0;
  showSharp();
  saveSettings();
  game?.applySettings();
});
// FPS sınırı: 60 / 90 / 120 (ekranın ölçülen hızı altında yazılır)
const fpsBtns = Array.from(document.querySelectorAll<HTMLButtonElement>("#set-fps button"));
function showFps(): void {
  for (const b of fpsBtns) b.classList.toggle("on", Number(b.dataset.v) === settings.fps);
  const hz = screenHz();
  $("set-fps-hz").textContent = hz ? t("screenHz", { n: hz }) : t("screenHzMeasuring");
}
for (const b of fpsBtns) b.addEventListener("click", () => { settings.fps = Number(b.dataset.v); saveSettings(); showFps(); });
void measureScreenHz().then(showFps);
showFps();
quality.addEventListener("change", () => {
  settings.quality = quality.value as Quality;
  saveSettings();
  game?.applySettings();
});
for (const [el, key] of [[vibrate, "vibrate"], [blood, "blood"], [adsHold, "adsHold"], [autoFire, "autoFire"], [leftHand, "leftHand"], [aimAssist, "aimAssist"]] as const) {
  el.addEventListener("change", () => {
    settings[key] = el.checked;
    saveSettings();
    game?.applySettings();
    if (key === "leftHand" && !touch.classList.contains("hidden")) applyLayout();
  });
}
voiceSel.addEventListener("change", () => {
  settings.voiceMode = voiceSel.value as VoiceMode;
  saveSettings();
  game?.applyVoiceMode();
});
// Düğme düzeni: ayarlar kapanır, düzenleyici açılır; bitince ayarlara dönülür
$("layout-btn").addEventListener("click", () => {
  settingsEl.classList.add("hidden");
  openLayoutEditor(() => settingsEl.classList.remove("hidden"));
});

$("settings-btn").addEventListener("click", openSettings);
$("settings-close").addEventListener("click", closeSettings);
$("settings-x").addEventListener("click", closeSettings);
// Sürüm etiketi: telefonda güncel sürümün açıldığını görmek için (Render'daki commit kodu)
for (const el of document.querySelectorAll<HTMLElement>(".build-tag")) el.textContent = `sürüm ${__BUILD__}`;
// Kartın dışındaki karanlık alana dokununca da kapansın
settingsEl.addEventListener("click", (e) => { if (e.target === settingsEl) closeSettings(); });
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
