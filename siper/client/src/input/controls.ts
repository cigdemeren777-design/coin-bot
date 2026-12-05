/**
 * KONTROLLER: dokunmatik (telefon) + klavye/fare (bilgisayar).
 *
 * İkisi de aynı `InputState`i doldurur; oyun döngüsü sadece bunu okur.
 *
 * Telefon düzeni (yatay):
 * - Sol yarı: dokunduğun yerde beliren joystick (hareket).
 * - Sağ yarı: sürükleyerek bakış.
 * - Ateş butonu basılıyken de sürükleyerek nişan düzeltilebilir.
 * - Sol üstte ikinci ateş butonu (sol başparmakla ateş).
 * - Nişan (ADS), zıpla, eğil, şarjör butonları.
 */
import { settings } from "../settings.ts";

export interface InputState {
  /** İleri (+) / geri (-), -1..1. */
  moveF: number;
  /** Sağ (+) / sol (-), -1..1. */
  moveR: number;
  /** Bu kareden beri biriken bakış değişimi (rad). Oyun okuyunca sıfırlar. */
  lookDX: number;
  lookDY: number;
  fire: boolean;
  ads: boolean;
  crouch: boolean;
  /** Tek seferlik basışlar: oyun tüketince false yapar. */
  jumpTap: boolean;
  reloadTap: boolean;
  /** Silah seçimi: 0 = yok, 1 = sıradaki, 2..4 = yuva (masaüstü 1/2/3 tuşları). */
  switchTap: number;
  /** Fırlatma: 0 = yok, 1 = el bombası, 2 = bıçak. */
  throwTap: number;
  /** Bomba türü değiştir (el bombası → sis → flaş). */
  gtypeTap: boolean;
  /** Kullan (basılı tutulur): bomba modunda kurma / imha. */
  use: boolean;
  scoreboard: boolean;
}

export function newInputState(): InputState {
  return { moveF: 0, moveR: 0, lookDX: 0, lookDY: 0, fire: false, ads: false, crouch: false, jumpTap: false, reloadTap: false, switchTap: 0, throwTap: 0, gtypeTap: false, use: false, scoreboard: false };
}

/** Dokunmatik ekran mı? (Bazı dizüstüler ikisini de destekler; dokunuş gelince geçilir.) */
export const isTouchDevice = matchMedia("(pointer: coarse)").matches || navigator.maxTouchPoints > 0 && !matchMedia("(pointer: fine)").matches;

/** Bakış hassasiyeti: piksel → radyan. */
const TOUCH_RAD_PER_PX = 0.0052;
const MOUSE_RAD_PER_PX = 0.0022;

export class Controls {
  readonly state = newInputState();
  /** Nişan alınca bakış yavaşlar (FOV oranı); oyun ayarlar. */
  lookScale = 1;
  /** Oyun aktif değilken (menü/ölü) girdiler yok sayılır. */
  enabled = false;
  /** Bıçak elde mi? Öyleyse nişan düğmesi/sağ tık bıçak fırlatır. Oyun ayarlar. */
  knifeMode = false;
  /** Menü butonuna basılınca. */
  onMenu: () => void = () => {};
  /** Titreşim (Android). iPhone desteklemez. */
  vibrate(ms: number): void {
    if (settings.vibrate && "vibrate" in navigator) navigator.vibrate(ms);
  }

  private stick = { id: -1, ox: 0, oy: 0 };
  private look = { id: -1, x: 0, y: 0 };
  /** Ateş butonları da bakış sürükler: parmak kimliği → son konum. */
  private fireLook = new Map<number, { x: number; y: number }>();
  private fireTouches = new Set<number>();
  private keys = new Set<string>();
  private mouseFire = false;
  private mouseAds = false;

  constructor(private canvas: HTMLCanvasElement) {
    this.setupTouch();
    this.setupKeyboardMouse();
  }

  // -------------------------------------------------------------------------
  // Dokunmatik
  // -------------------------------------------------------------------------

  private setupTouch(): void {
    const zone = document.getElementById("stick-zone")!;
    const stickEl = document.getElementById("stick")!;
    const knob = document.getElementById("stick-knob")!;
    const touchLayer = document.getElementById("touch")!;
    const R = 55; // joystick yarıçapı (px)

    const restStick = () => {
      stickEl.classList.remove("active");
      stickEl.style.left = "";
      stickEl.style.top = "";
      knob.style.transform = "";
      this.state.moveF = 0;
      this.state.moveR = 0;
    };

    zone.addEventListener("touchstart", (e) => {
      e.preventDefault();
      if (this.stick.id !== -1) return;
      const t = e.changedTouches[0];
      this.stick.id = t.identifier;
      this.stick.ox = t.clientX;
      this.stick.oy = t.clientY;
      stickEl.classList.add("active");
      stickEl.style.left = `${t.clientX}px`;
      stickEl.style.top = `${t.clientY}px`;
    }, { passive: false });

    // Sağ taraf (butonların dışı): bakış
    const lookStart = (e: TouchEvent) => {
      if (e.target !== touchLayer && e.target !== this.canvas) return;
      e.preventDefault();
      for (const t of Array.from(e.changedTouches)) {
        if (this.look.id !== -1) break;
        // Sol taraftaki dokunuşlar joystick alanına düşer; burası sağ taraf
        // (sol el modunda tersi: joystick sağda, bakış solda)
        if (settings.leftHand ? t.clientX > window.innerWidth * 0.58 : t.clientX < window.innerWidth * 0.42) continue;
        this.look.id = t.identifier;
        this.look.x = t.clientX;
        this.look.y = t.clientY;
      }
    };
    touchLayer.addEventListener("touchstart", lookStart, { passive: false });
    this.canvas.addEventListener("touchstart", lookStart, { passive: false });

    const move = (e: TouchEvent) => {
      // Menü/ayar ekranlarında parmakla kaydırma serbest kalsın (yalnız oyun alanında engelle)
      const onScreen = (e.target as Element | null)?.closest?.(".screen");
      if (!onScreen) e.preventDefault();
      const sens = settings.sens * TOUCH_RAD_PER_PX * this.lookScale;
      for (const t of Array.from(e.changedTouches)) {
        if (t.identifier === this.stick.id) {
          let dx = t.clientX - this.stick.ox;
          let dy = t.clientY - this.stick.oy;
          const len = Math.hypot(dx, dy);
          if (len > R) { dx = (dx / len) * R; dy = (dy / len) * R; }
          knob.style.transform = `translate(${dx}px, ${dy}px)`;
          // Küçük ölü bölge; tam itince koşar
          const k = (v: number) => (Math.abs(v) < 0.12 ? 0 : v);
          this.state.moveR = k(dx / R);
          this.state.moveF = k(-dy / R);
        } else if (t.identifier === this.look.id) {
          this.addLook((t.clientX - this.look.x) * sens, (t.clientY - this.look.y) * sens);
          this.look.x = t.clientX;
          this.look.y = t.clientY;
        } else {
          const fl = this.fireLook.get(t.identifier);
          if (fl) {
            this.addLook((t.clientX - fl.x) * sens, (t.clientY - fl.y) * sens);
            fl.x = t.clientX;
            fl.y = t.clientY;
          }
        }
      }
    };
    const end = (e: TouchEvent) => {
      for (const t of Array.from(e.changedTouches)) {
        if (t.identifier === this.stick.id) { this.stick.id = -1; restStick(); }
        if (t.identifier === this.look.id) this.look.id = -1;
        this.fireLook.delete(t.identifier);
        if (this.fireTouches.delete(t.identifier) && this.fireTouches.size === 0) {
          this.state.fire = false;
          document.getElementById("btn-fire")!.classList.remove("on");
          document.getElementById("btn-fire2")!.classList.remove("on");
        }
      }
    };
    window.addEventListener("touchmove", move, { passive: false });
    window.addEventListener("touchend", end);
    window.addEventListener("touchcancel", end);

    // Ateş butonları: basılı tut = ateş, sürükle = nişan düzelt
    for (const id of ["btn-fire", "btn-fire2"]) {
      const el = document.getElementById(id)!;
      el.addEventListener("touchstart", (e) => {
        e.preventDefault();
        const t = e.changedTouches[0];
        this.fireTouches.add(t.identifier);
        this.fireLook.set(t.identifier, { x: t.clientX, y: t.clientY });
        this.state.fire = true;
        el.classList.add("on");
      }, { passive: false });
    }

    // Anlık butonlar
    const tap = (id: string, fn: () => void) => {
      const el = document.getElementById(id)!;
      el.addEventListener("touchstart", (e) => {
        e.preventDefault();
        fn();
        el.classList.add("on");
      }, { passive: false });
      el.addEventListener("touchend", () => { if (id !== "btn-ads" && id !== "btn-crouch") el.classList.remove("on"); });
    };
    tap("btn-jump", () => { this.state.jumpTap = true; });
    tap("btn-reload", () => { this.state.reloadTap = true; });
    tap("btn-switch", () => { this.state.switchTap = 1; });
    tap("btn-grenade", () => { this.state.throwTap = 1; });
    tap("btn-gtype", () => { this.state.gtypeTap = true; });
    // Kur/İmha: basılı tutuldukça
    const useBtn = document.getElementById("btn-use")!;
    useBtn.addEventListener("touchstart", (e) => { e.preventDefault(); this.state.use = true; useBtn.classList.add("on"); }, { passive: false });
    const useOff = () => { this.state.use = false; useBtn.classList.remove("on"); };
    useBtn.addEventListener("touchend", useOff);
    useBtn.addEventListener("touchcancel", useOff);
    tap("btn-crouch", () => {
      this.state.crouch = !this.state.crouch;
      document.getElementById("btn-crouch")!.classList.toggle("on", this.state.crouch);
    });
    const adsBtn = document.getElementById("btn-ads")!;
    adsBtn.addEventListener("touchstart", (e) => {
      e.preventDefault();
      // Bıçaktayken nişan yok: düğme bıçağı fırlatır
      if (this.knifeMode) { this.state.throwTap = 2; this.state.ads = false; return; }
      this.state.ads = settings.adsHold ? true : !this.state.ads;
      adsBtn.classList.toggle("on", this.state.ads);
    }, { passive: false });
    adsBtn.addEventListener("touchend", () => {
      if (settings.adsHold) { this.state.ads = false; adsBtn.classList.remove("on"); }
    });
    const sb = document.getElementById("btn-score")!;
    sb.addEventListener("touchstart", (e) => { e.preventDefault(); this.state.scoreboard = true; }, { passive: false });
    sb.addEventListener("touchend", () => { this.state.scoreboard = false; });
    document.getElementById("btn-menu")!.addEventListener("click", () => this.onMenu());
  }

  /** ADS/eğilme gibi aç-kapa durumlarını sıfırla (ölünce, yeniden doğunca). */
  resetToggles(): void {
    this.state.ads = false;
    this.state.crouch = false;
    this.state.fire = false;
    this.fireTouches.clear();
    this.fireLook.clear();
    for (const id of ["btn-ads", "btn-crouch", "btn-fire", "btn-fire2"]) document.getElementById(id)?.classList.remove("on");
  }

  private addLook(dx: number, dy: number): void {
    if (!this.enabled) return;
    this.state.lookDX += dx;
    this.state.lookDY += dy;
  }

  // -------------------------------------------------------------------------
  // Klavye + fare
  // -------------------------------------------------------------------------

  private setupKeyboardMouse(): void {
    const update = () => {
      const k = this.keys;
      this.state.moveF = (k.has("KeyW") || k.has("ArrowUp") ? 1 : 0) - (k.has("KeyS") || k.has("ArrowDown") ? 1 : 0);
      this.state.moveR = (k.has("KeyD") || k.has("ArrowRight") ? 1 : 0) - (k.has("KeyA") || k.has("ArrowLeft") ? 1 : 0);
      this.state.crouch = k.has("ControlLeft") || k.has("KeyC");
      this.state.scoreboard = k.has("Tab");
    };
    window.addEventListener("keydown", (e) => {
      if ((e.target as HTMLElement)?.tagName === "INPUT") return;
      if (e.code === "Tab") e.preventDefault();
      if (e.repeat) return;
      this.keys.add(e.code);
      if (e.code === "Space") this.state.jumpTap = true;
      if (e.code === "KeyR") this.state.reloadTap = true;
      if (e.code === "KeyQ") this.state.switchTap = 1;
      if (e.code === "Digit1" || e.code === "Digit2" || e.code === "Digit3") this.state.switchTap = 2 + Number(e.code.slice(5)) - 1;
      if (e.code === "KeyG") this.state.throwTap = 1;
      if (e.code === "KeyB") this.state.gtypeTap = true;
      if (e.code === "KeyE") this.state.use = true;
      if (e.code === "Escape") this.onMenu();
      update();
    });
    window.addEventListener("keyup", (e) => { this.keys.delete(e.code); if (e.code === "KeyE") this.state.use = false; update(); });
    window.addEventListener("blur", () => { this.keys.clear(); this.mouseFire = false; this.mouseAds = false; this.state.fire = false; update(); });

    this.canvas.addEventListener("mousedown", (e) => {
      if (!this.enabled) return;
      if (document.pointerLockElement !== this.canvas) {
        void this.canvas.requestPointerLock?.();
        return;
      }
      if (e.button === 0) { this.mouseFire = true; this.state.fire = true; }
      if (e.button === 2) {
        if (this.knifeMode) this.state.throwTap = 2;
        else { this.mouseAds = true; this.state.ads = true; }
      }
    });
    window.addEventListener("mouseup", (e) => {
      if (e.button === 0 && this.mouseFire) { this.mouseFire = false; this.state.fire = false; }
      if (e.button === 2 && this.mouseAds) { this.mouseAds = false; this.state.ads = false; }
    });
    this.canvas.addEventListener("contextmenu", (e) => e.preventDefault());
    window.addEventListener("mousemove", (e) => {
      if (document.pointerLockElement !== this.canvas) return;
      const s = settings.sens * MOUSE_RAD_PER_PX * this.lookScale;
      this.addLook(e.movementX * s, e.movementY * s);
    });
  }
}
