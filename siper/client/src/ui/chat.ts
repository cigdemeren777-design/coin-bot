/**
 * SOHBET ARAYÜZÜ: hazır mesaj menüsü, mesaj akışı, bas-konuş düğmesi ve
 * "kim konuşuyor" göstergesi.
 *
 * - Sohbet düğmesi (üstte, balon) 8 hazır mesajlık bir menü açar; masaüstünde T
 *   tuşu açar, menü açıkken 1–8 tuşları mesaj gönderir.
 * - Mikrofon düğmesi: bas-konuş modunda basılı tutulunca konuşulur (masaüstünde
 *   V tuşu); açık mikrofonda dokunuş susturur/açar.
 * Ağ ve ses işi burada değildir; olaylar Game'e geri çağrılarla bildirilir.
 */
import { QUICK_CHAT } from "@siper/shared/chat";
import { getLang } from "./i18n.ts";

const $ = (id: string) => document.getElementById(id)!;

export interface ChatHandlers {
  /** Hazır mesaj seçildi (sıra numarası). */
  send(i: number): void;
  /** Bas-konuş: basıldı/bırakıldı. */
  talk(on: boolean): void;
  /** Açık mikrofon: sustur/aç. Yeni durum (mikrofon açık mı) döner. */
  toggleMute(): boolean;
}

export class ChatUI {
  private open = false;
  private talkers = new Map<string, string>();
  private mode: "off" | "ptt" | "open" = "ptt";
  private keyTalk = false;

  constructor(private h: ChatHandlers) {
    // Menü düğmeleri (dil değişince yeniden yazılır: fillPanel)
    this.fillPanel();
    const btn = $("btn-chat");
    btn.addEventListener("click", (e) => { e.stopPropagation(); this.toggle(); });
    // Menünün dışına dokununca kapanır
    document.addEventListener("pointerdown", (e) => {
      if (this.open && !$("chat-panel").contains(e.target as Node) && e.target !== btn && !btn.contains(e.target as Node)) this.toggle(false);
    }, true);

    // Mikrofon düğmesi: dokunmatik basılı tut / fare
    const mic = $("btn-talk");
    const down = (e: Event) => {
      e.preventDefault();
      if (this.mode === "open") { mic.classList.toggle("muted", !this.h.toggleMute()); return; }
      mic.classList.add("on");
      this.h.talk(true);
    };
    const up = () => {
      if (this.mode !== "ptt") return;
      mic.classList.remove("on");
      this.h.talk(false);
    };
    mic.addEventListener("touchstart", down, { passive: false });
    mic.addEventListener("touchend", up);
    mic.addEventListener("touchcancel", up);
    mic.addEventListener("mousedown", down);
    window.addEventListener("mouseup", up);

    // Klavye: T menü, 1–8 mesaj (menü açıkken), V bas-konuş
    window.addEventListener("keydown", (e) => {
      if ((e.target as HTMLElement)?.tagName === "INPUT" || !this.visible()) return;
      if (e.code === "KeyT" && !e.repeat) this.toggle();
      else if (this.open && /^Digit[1-8]$/.test(e.code)) {
        e.stopImmediatePropagation();
        this.pick(Number(e.code.slice(5)) - 1);
      } else if (e.code === "KeyV" && !e.repeat && this.mode === "ptt") {
        this.keyTalk = true;
        mic.classList.add("on");
        this.h.talk(true);
      }
    }, true);
    window.addEventListener("keyup", (e) => {
      if (e.code === "KeyV" && this.keyTalk) { this.keyTalk = false; mic.classList.remove("on"); this.h.talk(false); }
    });
  }

  /** Oyun ekranı açık mı (menüde tuşlar çalışmasın). */
  private visible(): boolean {
    return !$("hud").classList.contains("hidden");
  }

  /** Sesli konuşma modu: düğmenin görünümü buna göre. */
  setMode(mode: "off" | "ptt" | "open"): void {
    this.mode = mode;
    const mic = $("btn-talk");
    mic.classList.toggle("hidden", mode === "off");
    mic.classList.toggle("open-mic", mode === "open");
    mic.classList.remove("on", "muted");
  }

  /** Mikrofon izni alınamadı: düğme üstü çizili görünür. */
  setDenied(denied: boolean): void {
    $("btn-talk").classList.toggle("denied", denied);
  }

  fillPanel(): void {
    const panel = $("chat-panel");
    panel.textContent = "";
    const lang = getLang();
    QUICK_CHAT.forEach((m, i) => {
      const b = document.createElement("button");
      b.className = "qc";
      b.innerHTML = `<small>${i + 1}</small>`;
      b.append(lang === "en" ? m.en : m.tr);
      b.addEventListener("click", (e) => { e.stopPropagation(); this.pick(i); });
      panel.append(b);
    });
  }

  toggle(on = !this.open): void {
    this.open = on;
    $("chat-panel").classList.toggle("hidden", !on);
    $("btn-chat").classList.toggle("on", on);
  }

  private pick(i: number): void {
    this.h.send(i);
    this.toggle(false);
  }

  /** Gelen mesajı akışa yaz (gönderen adı + mesaj, okuyanın dilinde). */
  message(name: string, i: number, mine: boolean): void {
    const m = QUICK_CHAT[i];
    if (!m) return;
    const box = $("chatfeed");
    const row = document.createElement("div");
    row.className = "cf";
    const n = document.createElement("b");
    n.textContent = `${name}:`;
    if (mine) n.className = "me";
    row.append(n, ` ${getLang() === "en" ? m.en : m.tr}`);
    box.append(row);
    while (box.children.length > 4) box.firstElementChild?.remove();
    setTimeout(() => row.remove(), 7000);
  }

  /** Konuşan oyuncular göstergesi. */
  setTalking(sid: string, name: string, on: boolean): void {
    if (on) this.talkers.set(sid, name); else this.talkers.delete(sid);
    const box = $("talkers");
    box.textContent = "";
    for (const n of this.talkers.values()) {
      const row = document.createElement("div");
      row.className = "tk";
      row.textContent = n;
      box.append(row);
    }
  }

  /** Maç bitince/çıkınca temizle. */
  reset(): void {
    this.toggle(false);
    this.talkers.clear();
    $("talkers").textContent = "";
    $("chatfeed").textContent = "";
    $("btn-talk").classList.remove("on");
  }
}

