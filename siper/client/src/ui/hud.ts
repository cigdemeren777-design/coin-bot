/**
 * HUD: ekrandaki göstergeler (can, mermi, süre, skor, öldürme akışı,
 * nişangah, isabet işareti, hasar yönü, ölüm ekranı, skor tablosu, mini harita).
 *
 * DOM'a sadece değer değişince yazılır (her kare yazmak telefonda pahalı).
 */
import type { MapDef } from "@siper/shared/maps/index";
import { t, type I18nKey } from "./i18n.ts";
import type { Medal } from "@siper/shared/medals";

const $ = <T extends HTMLElement = HTMLElement>(id: string) => document.getElementById(id) as T;

export interface ScoreRow {
  name: string;
  kills: number;
  deaths: number;
  /** Takım (0 = takımsız, 1 mavi, 2 kırmızı). */
  team?: number;
  me: boolean;
}

export interface MinimapDot {
  x: number;
  z: number;
  /** "me" | "enemy" (ateş eden) | "radar" (seri ödülüyle görünen) */
  kind: "me" | "enemy" | "radar" | "mate" | "siteA" | "siteB" | "bomb";
}

/** Bomba modu göstergeleri (Game her kare verir). */
export interface BombHud {
  /** Mod etkin mi (değilse hepsi gizlenir). */
  on: boolean;
  /** Üstteki raunt yazısı. */
  label: string;
  /** Kur/İmha düğmesi: 0 gizli, 1 kur, 2 imha. */
  can: number;
  /** Kendi yaptığım iş ve ilerlemesi. */
  act: number;
  actT: number;
  carry: boolean;
  planted: boolean;
  /** İzlenen arkadaşın adı ("" = izlemiyor). */
  spectating: string;
}

export class Hud {
  private root = $("hud");
  private cache = new Map<string, string>();
  private hitTimer = 0;
  private vignette = 0;
  private announceTimer = 0;
  /** XP göstergesi: kısa arayla gelen kazançlar toplanır. */
  private xpTimer = 0;
  private xpSum = 0;
  private mapCanvas: HTMLCanvasElement;
  private mapCtx: CanvasRenderingContext2D;
  /** Haritanın üstten görünüşü (bir kez çizilir). */
  private mapImage: HTMLCanvasElement | null = null;
  private mapScale = 1;
  private mapCenter = { x: 0, z: 0 };

  constructor() {
    this.mapCanvas = $("minimap") as HTMLCanvasElement;
    this.mapCtx = this.mapCanvas.getContext("2d")!;
  }

  show(v: boolean): void {
    this.root.classList.toggle("hidden", !v);
  }

  /** Değişmişse metni yazar. */
  private text(id: string, value: string): void {
    if (this.cache.get(id) === value) return;
    this.cache.set(id, value);
    $(id).textContent = value;
  }

  private toggle(id: string, cls: string, on: boolean): void {
    const key = `${id}.${cls}`;
    const v = on ? "1" : "0";
    if (this.cache.get(key) === v) return;
    this.cache.set(key, v);
    $(id).classList.toggle(cls, on);
  }

  setHealth(hp: number): void {
    this.text("health-num", String(hp));
    const w = `${Math.max(0, Math.min(100, hp))}%`;
    if (this.cache.get("hpw") !== w) { this.cache.set("hpw", w); $("health-fill").style.width = w; }
    this.toggle("health", "low", hp <= 30);
  }

  /** Zırh çubuğu (0 ise gizli). */
  setArmor(armor: number): void {
    this.toggle("armor", "hidden", armor <= 0);
    if (armor <= 0) return;
    this.text("armor-num", String(armor));
    const w = `${Math.min(100, armor * 2)}%`;
    if (this.cache.get("arw") !== w) { this.cache.set("arw", w); $("armor-fill").style.width = w; }
  }

  /**
   * Silah düğmeleri: sıradaki silahın adı, el bombası sayısı,
   * bıçaktayken nişan düğmesinin fırlatmaya dönüşmesi (bekleme süresinde soluk).
   */
  setWeaponButtons(nextName: string, bombs: readonly number[], sel: number, selName: string, knife: boolean, knifeReady: boolean): void {
    this.text("switch-name", nextName);
    this.text("gren-count", String(bombs[sel]));
    this.text("gren-name", selName);
    const btn = document.getElementById("btn-grenade");
    if (btn && btn.dataset.g !== String(sel)) btn.dataset.g = String(sel);
    this.toggle("btn-grenade", "empty", bombs[sel] <= 0);
    // Tür seçici yalnız birden fazla türde bomba varken görünür
    this.toggle("btn-gtype", "hidden", bombs.filter((n) => n > 0).length < 2 && !(bombs[sel] <= 0 && bombs.some((n) => n > 0)));
    this.toggle("btn-ads", "throw", knife);
    this.toggle("btn-ads", "cooldown", knife && !knifeReady);
  }

  /** Keskin nişancı dürbünü. */
  setScope(on: boolean): void {
    this.toggle("scope", "hidden", !on);
  }

  /** Radar (seri ödülü) kalan süresi; 0 = kapalı. */
  setRadar(secondsLeft: number): void {
    const on = secondsLeft > 0;
    this.toggle("radar", "hidden", !on);
    if (on) this.text("radar", t("radarLeft", { s: Math.ceil(secondsLeft) }));
  }

  /** Mermi göstergesi. `melee`: bıçakta mermi yok, sayı yerine çizgi. */
  setAmmo(mag: number, reserve: number, weaponName: string, reloading: boolean, melee = false): void {
    this.text("ammo-mag", melee ? "—" : String(mag));
    this.text("ammo-res", melee ? "" : `/ ${reserve}`);
    this.text("ammo-name", weaponName);
    this.toggle("ammo", "empty", mag === 0 && !melee);
    this.toggle("reloading", "hidden", !reloading);
  }

  setTimer(ms: number): void {
    const s = Math.max(0, Math.ceil(ms / 1000));
    this.text("timer", `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`);
  }

  /** Takım maçı: üstte kendi takımımın skoru, altında iki takımın durumu (renkli). */
  setTeamScore(mine: number, theirs: number, myTeam: number, limit: number): void {
    this.text("score-me", String(mine));
    this.text("score-limit", `/ ${limit}`);
    const blue = myTeam === 1 ? mine : theirs, red = myTeam === 1 ? theirs : mine;
    const key = `${blue}|${red}|${myTeam}`;
    if (this.cache.get("team") === key) return;
    this.cache.set("team", key);
    const el = $("leader");
    el.innerHTML = `<span class="t1">${t("teamBlue")} ${blue}</span> – <span class="t2">${red} ${t("teamRed")}</span>`;
    $("score").className = myTeam === 1 ? "t1" : "t2";
  }

  setScore(mine: number, limit: number, leaderName: string, leaderKills: number, iLead: boolean): void {
    if (this.cache.has("team")) { this.cache.delete("team"); $("score").className = ""; }
    this.text("score-me", String(mine));
    this.text("score-limit", `/ ${limit}`);
    this.text("leader", iLead ? (mine > 0 ? t("youLead") : "") : t("leader", { name: leaderName, k: leaderKills }));
  }

  setNet(ping: number, fps: number): void {
    this.text("ping", `${Math.round(ping)} ms`);
    this.text("fps", `${Math.round(fps)} fps`);
  }

  /** Nişangah açıklığı (px) ve ADS'de gizleme. */
  setCrosshair(gapPx: number, ads: boolean, onEnemy: boolean): void {
    const g = `${Math.round(Math.max(4, Math.min(80, gapPx)))}px`;
    if (this.cache.get("xgap") !== g) { this.cache.set("xgap", g); $("crosshair").style.setProperty("--gap", g); }
    this.toggle("crosshair", "ads", ads);
    this.toggle("crosshair", "on-enemy", onEnemy);
  }

  setProtected(on: boolean): void {
    this.toggle("protect", "hidden", !on);
  }

  /** İsabet işareti. */
  hitMarker(head: boolean, kill: boolean): void {
    const el = $("hitmarker");
    el.classList.toggle("head", head);
    el.classList.toggle("kill", kill);
    el.style.opacity = "1";
    this.hitTimer = kill ? 0.45 : 0.22;
  }

  /** Vurulma: kırmızı kenar + saldırı yönü oku. `angle` ekrana göre (0 = önden). */
  hurt(amount: number, angle: number): void {
    this.vignette = Math.min(1, this.vignette + 0.25 + amount / 80);
    const el = document.createElement("div");
    el.className = "ddir";
    el.style.transform = `rotate(${angle}rad)`;
    $("damage-dirs").appendChild(el);
    requestAnimationFrame(() => {
      setTimeout(() => { el.style.opacity = "0"; }, 600);
      setTimeout(() => el.remove(), 1500);
    });
  }

  /** Öldürme akışına satır ekler. */
  killFeed(killer: string, victim: string, weapon: string, head: boolean, meKiller: boolean, meVictim: boolean): void {
    const box = $("killfeed");
    const row = document.createElement("div");
    row.className = "kf";
    const k = document.createElement("span");
    k.textContent = killer;
    if (meKiller) k.className = "me";
    const w = document.createElement("span");
    w.className = "w";
    w.textContent = weapon;
    const v = document.createElement("span");
    v.textContent = victim;
    if (meVictim) v.className = "me";
    if (killer) row.append(k, w, v); else row.append(w, v);
    if (head) {
      const h = document.createElement("span");
      h.className = "hs";
      h.textContent = "✛";
      row.append(h);
    }
    box.prepend(row);
    while (box.children.length > 5) box.lastElementChild?.remove();
    setTimeout(() => row.remove(), 6000);
  }

  /** Ekranın ortasında büyük duyuru (çifte vuruş vb.). */
  announce(text: string): void {
    const el = $("announce");
    el.textContent = text;
    el.classList.add("show");
    this.announceTimer = 1.8;
  }

  /** Kazanılan XP'yi gösterir (`label`: neden kazanıldı, ör. "Kafadan vuruş"). */
  xp(amount: number, label: string): void {
    if (amount <= 0) return;
    this.xpSum = this.xpTimer > 0 ? this.xpSum + amount : amount;
    this.xpTimer = 1.6;
    const el = $("xp-pop");
    el.querySelector("b")!.textContent = `+${this.xpSum} XP`;
    el.querySelector("span")!.textContent = label;
    el.classList.add("show");
  }

  /** Ölüm ekranı (ve sonraki doğuş için silah seçimi). */
  setDeath(visible: boolean, by = "", secondsLeft = 0, note = ""): void {
    this.toggle("death", "hidden", !visible);
    this.toggle("loadout", "hidden", !visible);
    if (visible) {
      this.text("death-by", by);
      this.text("death-timer", note || t("respawnIn", { s: Math.max(0, Math.ceil(secondsLeft)) }));
    }
  }

  /** Bomba modu: raunt yazısı, kur/imha düğmesi, ilerleme çubuğu, bomba sende, izleme. */
  setBomb(b: BombHud): void {
    this.toggle("round-label", "hidden", !b.on);
    this.toggle("btn-use", "hidden", !b.on || b.can === 0);
    this.toggle("bomb-carry", "hidden", !b.on || !b.carry);
    this.toggle("act-bar", "hidden", !b.on || b.act === 0);
    this.toggle("spectate", "hidden", !b.on || !b.spectating);
    this.toggle("timer", "planted", b.on && b.planted);
    if (!b.on) return;
    this.text("round-label", b.label);
    if (b.can) this.text("use-label", t(b.can === 1 ? "bombPlant" : "bombDefuse"));
    if (b.act) {
      this.text("act-label", t(b.act === 1 ? "planting" : "defusing"));
      const w = `${Math.round(b.actT * 100)}%`;
      const fill = $("act-fill");
      if (fill.style.width !== w) fill.style.width = w;
    }
    if (b.spectating) {
      const key = `spec|${b.spectating}`;
      if (this.cache.get("spec") !== key) {
        this.cache.set("spec", key);
        const el = $("spectate");
        el.textContent = t("spectating", { name: b.spectating });
        const small = document.createElement("small");
        small.textContent = t("spectateHint");
        el.appendChild(small);
      }
    }
  }

  /** Skor tablosu (basılı tutunca veya maç sonunda). */
  setScoreboard(visible: boolean, rows: ScoreRow[], title: string, footer: string): void {
    this.toggle("scoreboard", "hidden", !visible);
    if (!visible) return;
    this.text("sb-title", title);
    this.text("sb-footer", footer);
    const key = rows.map((r) => `${r.name}|${r.kills}|${r.deaths}|${r.me}|${r.team}`).join(";");
    if (this.cache.get("sb") === key) return;
    this.cache.set("sb", key);
    const body = $("sb-body");
    body.textContent = "";
    rows.forEach((r, i) => {
      const tr = document.createElement("tr");
      tr.className = `${r.me ? "me" : ""} ${r.team ? `t${r.team}` : ""}`.trim();
      for (const v of [String(i + 1), r.name, String(r.kills), String(r.deaths)]) {
        const td = document.createElement("td");
        td.textContent = v;
        tr.appendChild(td);
      }
      body.appendChild(tr);
    });
  }

  /**
   * Maç sonu madalyaları (skor tablosunun yanında). Boş liste = gizle.
   * Her madalya: renkli rozet + adı + kazanan oyuncu + değer.
   */
  setMedals(medals: Medal[]): void {
    const key = medals.map((m) => `${m.id}|${m.name}|${m.value}`).join(";");
    if (this.cache.get("medals") === key) return;
    this.cache.set("medals", key);
    const box = $("sb-medals");
    box.textContent = "";
    box.classList.toggle("hidden", medals.length === 0);
    for (const m of medals) {
      const row = document.createElement("div");
      row.className = `medal medal-${m.id}`;
      row.innerHTML = MEDAL_SVG;
      const txt = document.createElement("div");
      const title = document.createElement("b");
      title.textContent = t(`medal_${m.id}` as I18nKey);
      const who = document.createElement("span");
      who.textContent = `${m.name} · ${t(`medalVal_${m.id}` as I18nKey, { n: Math.round(m.value) })}`;
      txt.append(title, who);
      row.appendChild(txt);
      box.appendChild(row);
    }
  }

  /** Özel odada maç bitince: oda sahibine "Rövanş" düğmesi. */
  setRematch(visible: boolean): void {
    this.toggle("rematch", "hidden", !visible);
  }

  /** Mini harita için haritanın üstten görünüşünü bir kez çizer. */
  buildMinimap(map: MapDef): void {
    const [minX, minZ, maxX, maxZ] = map.bounds;
    const S = 6; // piksel / metre (yüksek çözünürlüklü taban görüntü)
    const w = Math.ceil((maxX - minX) * S), h = Math.ceil((maxZ - minZ) * S);
    const c = document.createElement("canvas");
    c.width = w; c.height = h;
    const g = c.getContext("2d")!;
    g.fillStyle = "rgba(40,44,50,0.9)";
    g.fillRect(0, 0, w, h);
    // Yükseklik sırasına göre (alçaklar önce)
    const boxes = [...map.boxes].filter((b) => b.max[1] > 0.3 && !b.noCollide).sort((a, b) => a.max[1] - b.max[1]);
    for (const b of boxes) {
      const hgt = b.max[1];
      // Çatı şeritlerini atla (üstten bakınca depoyu kapatmasın)
      if (b.min[1] > 5) continue;
      const shade = Math.min(230, 110 + hgt * 22);
      g.fillStyle = `rgb(${shade},${shade},${shade - 6})`;
      g.fillRect((b.min[0] - minX) * S, (b.min[2] - minZ) * S, (b.max[0] - b.min[0]) * S, (b.max[2] - b.min[2]) * S);
    }
    this.mapImage = c;
    this.mapScale = S;
    this.mapCenter = { x: minX, z: minZ };
  }

  /** Mini haritayı çizer: oyuncu ortada, harita bakış yönüne göre döner. */
  drawMinimap(meX: number, meZ: number, yaw: number, dots: MinimapDot[]): void {
    const g = this.mapCtx;
    const W = this.mapCanvas.width, H = this.mapCanvas.height;
    const viewMeters = 44; // mini harita çapı (m)
    const k = W / viewMeters; // piksel / metre
    g.clearRect(0, 0, W, H);
    g.save();
    g.beginPath();
    g.arc(W / 2, H / 2, W / 2, 0, Math.PI * 2);
    g.clip();
    g.translate(W / 2, H / 2);
    // Bakış yönü yukarıda olsun: yaw = 0 kuzey (-Z) → döndürme yaw
    g.rotate(yaw);
    if (this.mapImage) {
      const s = k / this.mapScale;
      g.drawImage(this.mapImage, (this.mapCenter.x - meX) * k, (this.mapCenter.z - meZ) * k, this.mapImage.width * s, this.mapImage.height * s);
    }
    for (const d of dots) {
      if (d.kind === "me" || d.kind === "siteA" || d.kind === "siteB") continue;
      if (d.kind === "bomb") {
        g.fillStyle = "#ffb347";
        g.fillRect((d.x - meX) * k - 4, (d.z - meZ) * k - 3, 8, 6);
        continue;
      }
      g.fillStyle = d.kind === "mate" ? "#4da3ff" : d.kind === "radar" ? "#ff8a3d" : "#ff4b4b";
      g.beginPath();
      g.arc((d.x - meX) * k, (d.z - meZ) * k, 4, 0, Math.PI * 2);
      g.fill();
    }
    g.restore();
    // Bomba noktaları: harf dönmesin diye konum elle döndürülür; uzaktaysa kenara yapışır
    for (const d of dots) {
      if (d.kind !== "siteA" && d.kind !== "siteB") continue;
      const rx = (d.x - meX) * k, rz = (d.z - meZ) * k;
      const c = Math.cos(yaw), s = Math.sin(yaw);
      let px = rx * c - rz * s, py = rx * s + rz * c;
      const len = Math.hypot(px, py), lim = W / 2 - 10;
      if (len > lim) { px *= lim / len; py *= lim / len; }
      g.font = "900 13px system-ui, sans-serif";
      g.textAlign = "center";
      g.textBaseline = "middle";
      g.lineWidth = 3;
      g.strokeStyle = "rgba(0,0,0,0.8)";
      g.strokeText(d.kind === "siteA" ? "A" : "B", W / 2 + px, H / 2 + py);
      g.fillStyle = "#ffb347";
      g.fillText(d.kind === "siteA" ? "A" : "B", W / 2 + px, H / 2 + py);
    }
    // Oyuncu oku (hep yukarı bakar)
    g.fillStyle = "#ffd166";
    g.beginPath();
    g.moveTo(W / 2, H / 2 - 8);
    g.lineTo(W / 2 + 6, H / 2 + 6);
    g.lineTo(W / 2, H / 2 + 3);
    g.lineTo(W / 2 - 6, H / 2 + 6);
    g.closePath();
    g.fill();
  }

  /** Zamanlı efektleri (isabet işareti, kırmızı kenar, duyuru) söndürür. */
  update(dt: number): void {
    if (this.hitTimer > 0) {
      this.hitTimer -= dt;
      if (this.hitTimer <= 0) $("hitmarker").style.opacity = "0";
    }
    if (this.vignette > 0) {
      this.vignette = Math.max(0, this.vignette - dt * 0.9);
      $("damage-vignette").style.opacity = this.vignette.toFixed(2);
    }
    if (this.xpTimer > 0) {
      this.xpTimer -= dt;
      if (this.xpTimer <= 0) $("xp-pop").classList.remove("show");
    }
    if (this.announceTimer > 0) {
      this.announceTimer -= dt;
      if (this.announceTimer <= 0) $("announce").classList.remove("show");
    }
  }

  /** Düşük canda kalıcı kırmızı kenar. */
  lowHealthPulse(hp: number, time: number): void {
    if (hp > 0 && hp <= 25 && this.vignette < 0.35) {
      $("damage-vignette").style.opacity = (0.25 + 0.1 * Math.sin(time * 4)).toFixed(2);
    }
  }
}

/** Madalya rozeti (rengi CSS'teki `--mc` ile verilir). */
const MEDAL_SVG = `<svg class="medal-ico" viewBox="0 0 24 24" aria-hidden="true">
<path d="M7 1h4l2 6H9zM13 1h4l-2 6h-4z" fill="var(--mc2)"/>
<circle cx="12" cy="15" r="7.5" fill="var(--mc)" stroke="rgba(0,0,0,.35)" stroke-width="1"/>
<path d="M12 10.5l1.4 2.9 3.1.4-2.3 2.2.6 3.1-2.8-1.5-2.8 1.5.6-3.1-2.3-2.2 3.1-.4z" fill="rgba(255,255,255,.85)"/></svg>`;
