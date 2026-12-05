/**
 * OYUN (istemci tarafı ana döngü)
 *
 * Her karede:
 *  1. Bakış girdisi (dokunmatik/fare) kameraya hemen uygulanır.
 *  2. `predict.tick()` kaç sabit adım (1/30 sn) geldiğini söyler; o kadar girdi
 *     sunucuya gönderilir. Her gönderim, sunucuyla AYNI `stepPlayer` ile yerelde
 *     hemen simüle edilir (tahmin) → hareket gecikmesiz hissedilir.
 *  3. Sunucunun yetkili durumu gelince Colyseus uzlaştırıcısı (reconciler)
 *     farkı sessizce düzeltir.
 *  4. Diğer oyuncular 100 ms geriden yumuşatılarak (interpolasyon) çizilir;
 *     sunucu da atışları tam bu "görülen ana" geri sararak değerlendirir.
 */
import * as THREE from "three";
import { Callbacks, Client, Predict, type InputHandle, type Reconciler, type Room } from "@colyseus/sdk";
import { MatchState, PlayerInput, PREDICTED_FIELDS, type Player } from "@siper/shared/schema";
import { CollisionWorld, HitPart, newRayHit, rayPlayer, type PlayerHit } from "@siper/shared/physics";
import {
  EV_DRY, EV_FIRE, EV_JUMP, EV_LAND, EV_RELOAD, EV_SWITCH, EV_THROW, THROW_GRENADE, THROW_KNIFE, THROW_SMOKE, THROW_FLASH, BOMB_KINDS, curAmmo, curReserve,
  currentSpread, eyeHeight, forwardFromAngles, newStepOut, stepPlayer, type StepOut,
} from "@siper/shared/sim";
import { getMap, mapVariant, PropKind, Surface, surfaceOf, type Mat, type MapDef } from "@siper/shared/maps/index";
import { GRENADE_ID, KNIFE_ID, recoilOffset, slotWeapon, THROWN_KNIFE_ID, weaponById, weaponName } from "@siper/shared/weapons";
import { KICK_CODE, MSG, type Blast, type HitConfirm, type Hurt, type KillFeed, type ProjEnd, type ShotFx, type ThrowFx } from "@siper/shared/messages";
import { AXIS_MAX, INTERP_DELAY_MS, PITCH_LIMIT } from "@siper/shared/constants";
import { createMaterials, type MaterialSet } from "./materials.ts";
import { buildWorld, mapMaterials, type WorldView } from "./world.ts";
import { Avatar, avatarHooks } from "./players.ts";
import { worldGun } from "./guns/world.ts";
import { camoMaterial } from "./guns/camo.ts";
import { CAMO_COUNT } from "@siper/shared/look";
import { activeCamo, record } from "../progress.ts";
import { screenHz } from "../refresh.ts";
import { CAMOS, MISSIONS, type ProgressEvent } from "@siper/shared/progress";
import { DEATH_BLAST, DEATH_HEAD, DEATH_MELEE, DEATH_NORMAL, DroppedGuns, freeFallDir, knockOf, type DeathInfo } from "./deaths.ts";
import { preloadCharacter } from "./character.ts";
import { ViewModel } from "./viewmodel.ts";
import { Effects } from "./effects.ts";
import { WeatherView } from "./weather.ts";
import { prewarmScene } from "./prewarm.ts";
import { SmokeView } from "./smoke.ts";
import { BombView } from "./bombView.ts";
import {
  ACT_NONE, BOMB_CARRIED, BOMB_DROPPED, BOMB_PLANTED, DEFUSE_RANGE, ROUNDS_TO_WIN, RP_LIVE, siteAt,
} from "@siper/shared/bomb";
import type { BombEvent } from "@siper/shared/messages";
import { flashDuration, smokeBlocks } from "@siper/shared/tactical";
import { PickupView, ProjectileView } from "./projectiles.ts";
import { mountWeaponPick, shortWeaponName } from "../ui/weaponPick.ts";
import { GameAudio } from "./audio.ts";
import { VoiceChat } from "./voice.ts";
import { ChatUI } from "../ui/chat.ts";
import { modeRules, TEAM_BLUE, teamShirt } from "@siper/shared/modes";
import { Controls, isTouchDevice } from "../input/controls.ts";
import { Hud, type MinimapDot, type ScoreRow } from "../ui/hud.ts";
import { getLang, t, type I18nKey } from "../ui/i18n.ts";
import { settings, type Quality } from "../settings.ts";
import type { RoomSettings } from "@siper/shared/servers";
import type { Medal } from "@siper/shared/medals";

/** Normal (nişansız) dikey görüş açısı (derece). */
const BASE_FOV = 62;

interface QualityLevel {
  pixelRatio: number;
  shadows: boolean;
  shadowSize: number;
}

const QUALITY: Record<Exclude<Quality, "auto">, QualityLevel> = {
  low: { pixelRatio: 0.75, shadows: false, shadowSize: 512 },
  medium: { pixelRatio: 1.25, shadows: true, shadowSize: 1024 },
  high: { pixelRatio: 2, shadows: true, shadowSize: 2048 },
};

function wrapAngle(a: number): number {
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return a;
}

/** Hangi odaya girilecek. */
export type JoinTarget =
  | { kind: "public"; serverId: number }
  | { kind: "create"; settings: RoomSettings }
  | { kind: "room"; roomId: string; password?: string };

export interface RoomInfo {
  serverId: number;
  serverName: string;
  code: string;
  /** Arena kimliği ("depo" | "sehir" | "col"). */
  map: string;
  mode: string;
}

export interface GameEvents {
  /** Oyundan çıkıldı (bağlantı koptu vb.); sebep metni ekranda gösterilir. */
  onExit(reason: string): void;
  /** Bağlantı durumu (yeniden bağlanıyor…). */
  onStatus(text: string): void;
}

/** Nişan yardımı: rakip nişangahtayken bakış hızı çarpanı (sürtünme). */
const ASSIST_FRICTION = 0.6;
/** Nişan yardımı: yardımın devreye girdiği açı (radyan, ~4°). */
const ASSIST_CONE = 0.07;
/** Nişan yardımı: çekim hızı (saniyede hatanın bu oranı; hafif). */
const ASSIST_PULL = 2.2;

/** Maç sonu kazanan: takım maçında "team:N", yoksa oyuncu adı. */
/** Görevin adı, hedef sayısıyla (ör. "8 kafadan vuruş"). */
export function missionText(id: string): string {
  const def = MISSIONS.find((m) => m.id === id);
  return t(`mission_${id}` as I18nKey, { n: def?.goal ?? 0 });
}

function winnerText(w: string): string {
  if (w === "team:0") return t("draw");
  if (w.startsWith("team:")) return t("teamWins", { team: t(w === "team:1" ? "teamBlue" : "teamRed") });
  return t("winner", { name: w });
}

export class Game {
  readonly renderer: THREE.WebGLRenderer;
  readonly audio = new GameAudio();
  readonly controls: Controls;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(BASE_FOV, 1, 0.05, 600);
  private vm = new ViewModel();
  private hud = new Hud();
  /** Hazır mesajlar ve bas-konuş arayüzü. */
  private chat: ChatUI;
  /** Sesli konuşma (maç boyunca; mod "kapalı" ise null). */
  private voice: VoiceChat | null = null;
  /** Sunucudan gelen ICE (STUN/TURN) sunucuları. */
  private iceServers: RTCIceServer[] | null = null;
  private effects!: Effects;
  /** Yağmur / kum fırtınası parçacıkları (açık havada boş). */
  private weatherView: WeatherView | null = null;
  private projView!: ProjectileView;
  private pickView!: PickupView;
  private worldView: WorldView | null = null;
  private mats!: MaterialSet;
  private map: MapDef;
  private world: CollisionWorld;
  private loaded = false;

  // --- ağ ---
  private room: Room<any, MatchState> | null = null;
  private predict: Predict | null = null;
  private me: Reconciler<Player, any> | null = null;
  private input: InputHandle<PlayerInput> | null = null;
  private myPlayer: Player | null = null;
  private mySid = "";
  private leaving = false;
  private unsubs: Array<() => void> = [];

  // --- oyuncular ---
  private avatars = new Map<string, Avatar>();
  private stepDist = new Map<string, number>();
  private lastSeenShot = new Map<string, number>();
  private losCheck = 0;

  // --- yerel durum ---
  private lookYaw = 0;
  private lookPitch = 0;
  private jumpBuffer = 0;
  private reloadBuffer = 0;
  private switchReq = 0;
  private throwReq = 0;
  /** Seçili bomba türü (BOMB_KINDS içindeki sıra: 0 el bombası, 1 sis, 2 flaş). */
  private bombSel = 0;
  private smokeView!: SmokeView;
  private drops!: DroppedGuns;
  private bombView!: BombView;
  /** Bomba modu: şu an yapılabilecek iş (0 yok, 1 kur, 2 imha), izlenen arkadaş, önceki ateş durumu. */
  private canAct = 0;
  private specSid = "";
  private specFirePrev = false;
  /** Kurma/imha çubuğunun yumuşatılmış ilerlemesi. */
  private actShown = 0;
  /** Son patlamanın yeri/zamanı (patlamayla ölenler patlamadan uzağa savrulsun). */
  private lastBlast = { x: 0, y: 0, z: 0, t: -99 };
  /** Kendi ölümümüz: öldüren, düşüş bilgisi, ölümden beri geçen süre, ölüm anındaki göz yüksekliği. */
  private killerSid = "";
  private myDeath: DeathInfo | null = null;
  private myDeadAge = 0;
  private myDeathEye = 1.6;
  private throwBuffer = 0;
  private lastArmor = 0;
  private radarWasOn = false;
  private stepOut: StepOut = newStepOut();
  private deathBy = "";
  private myStepDist = 0;
  private shakeT = 0;
  private fovNow = BASE_FOV;
  /** Nişangah görünen bir rakibin üstünde ve silah menzilinde mi? (otomatik ateş için, önceki kareden) */
  private aimOnEnemy = false;
  /** Ekran dışı karakter testi için. */
  private frustum = new THREE.Frustum();
  private projScreen = new THREE.Matrix4();
  private cullSphere = new THREE.Sphere(new THREE.Vector3(), 1.6);
  /** Nişan yardımı: nişangaha yakın rakibin yönü (yoksa null). */
  private assist: { yaw: number; pitch: number; on: boolean } | null = null;
  /** Silah Oyunu: son görülen silah (değişince duyuru). */
  private lastModeWeapon = -1;
  /** İlerleme: bu maçta kazanılan XP, maçın başladığı an ve maç sonunun işlenip işlenmediği. */
  private matchXp = 0;
  private matchStartT = -1;
  private matchEndT = -1;
  private matchRecorded = false;
  /** Son uygulanan eşya durum dizgesi (MatchState.props). */
  private propsSeen = "";

  // --- döngü ---
  private running = false;
  private lastFrame = 0;
  private time = 0;
  /** Bu karenin süresi (sn). */
  private frameDt = 0;
  private fpsAcc = 0;
  private fpsFrames = 0;
  private fps = 60;
  /** FPS sınırı için sıradaki karenin en erken zamanı (ms). */
  private nextFrameAt = 0;
  private quality: QualityLevel;
  private pixelRatio = 1;
  private prBlockUntil = 0;
  private goodSeconds = 0;

  // --- geçici nesneler (her kare yeni nesne oluşturmamak için) ---
  private tmpV = new THREE.Vector3();
  private tmpV2 = new THREE.Vector3();
  private fwd = { x: 0, y: 0, z: 0 };
  private recoil = { pitch: 0, yaw: 0 };
  private ray = newRayHit();
  private pHit: PlayerHit = { t: 0, part: HitPart.None };

  constructor(private canvas: HTMLCanvasElement, private events: GameEvents) {
    this.chat = new ChatUI({
      send: (i) => this.room?.send(MSG.chat, { i }),
      talk: (on) => { void this.voice?.setTalking(on).then(() => this.noteMicDenied()); },
      toggleMute: () => {
        const on = this.voice?.toggleMute() ?? false;
        setTimeout(() => this.noteMicDenied(), 1500);
        return on;
      },
    });
    this.renderer = new THREE.WebGLRenderer({
      canvas,
      antialias: !isTouchDevice,
      powerPreference: "high-performance",
      stencil: false,
    });
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.0;
    this.renderer.shadowMap.type = isTouchDevice ? THREE.PCFShadowMap : THREE.PCFSoftShadowMap;
    this.renderer.autoClear = false;

    this.quality = this.resolveQuality();
    this.map = getMap("depo");
    this.world = new CollisionWorld(this.map);
    this.controls = new Controls(canvas);

    window.addEventListener("resize", () => this.resize());
    this.resize();

    // Ölüm ekranındaki silah seçimi: sunucuya bir sonraki doğuş için bildir
    mountWeaponPick(document.querySelector<HTMLElement>("#loadout .lo-pick")!, (id) => {
      this.room?.send(MSG.loadout, { p: id });
    });
    // Maç sonu "Rövanş" düğmesi (yalnız özel odanın sahibine görünür)
    document.getElementById("rematch-btn")!.addEventListener("click", () => this.rematch());
  }

  /** Ayardaki kaliteyi (veya otomatik seçimi) çözer. */
  private resolveQuality(): QualityLevel {
    const q = settings.quality;
    if (q !== "auto") return { ...QUALITY[q] };
    // Otomatik: telefonda orta, bilgisayarda yüksek; sonra FPS'e göre çözünürlük ayarlanır
    return { ...(isTouchDevice ? QUALITY.medium : QUALITY.high) };
  }

  /** Ayarlar değişince (kalite) uygula. */
  applySettings(): void {
    this.quality = this.resolveQuality();
    this.pixelRatio = this.basePixelRatio();
    this.resize();
    this.worldView?.setShadows(this.quality.shadows, this.quality.shadowSize);
    if (this.effects) this.effects.blood = settings.blood;
    this.audio.setVolumes(settings.sfxVol, settings.musicVol);
  }

  /**
   * Çizim çözünürlüğü (CSS pikseli başına gerçek piksel).
   * Keskinlik ayarı elle seçildiyse: telefonun çözünürlüğünün yüzdesi.
   * Otomatikse: kalite profilinin üst sınırı (sonra FPS'e göre ayarlanır).
   */
  private basePixelRatio(): number {
    const dpr = window.devicePixelRatio || 1;
    if (settings.sharp >= 50) return Math.max(0.5, dpr * settings.sharp / 100);
    return Math.min(dpr, this.quality.pixelRatio);
  }

  private resize(): void {
    const w = window.innerWidth, h = window.innerHeight;
    if (!this.pixelRatio) this.pixelRatio = this.basePixelRatio();
    this.renderer.setPixelRatio(this.pixelRatio);
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.vm.resize(w / h);
    this.effects?.setScale(h * this.pixelRatio, this.camera.fov);
  }

  /**
   * Hazırlık (bir kez): malzeme kütüphanesi ve efektler. Dokular `setMap` ile,
   * yalnız oynanacak haritanınkiler yüklenir. `preloadMap`: menüdeyken
   * en olası haritanın dokularını önceden indirmek için.
   */
  async load(onProgress: (k: number) => void, preloadMap = "depo"): Promise<void> {
    if (!this.loaded) {
      this.mats = createMaterials(this.renderer, settings.quality === "low");
      this.effects = new Effects(this.scene, this.world);
      this.effects.blood = settings.blood;
      this.vm.scene.environment = this.scene.environment;
      this.projView = new ProjectileView(this.scene, this.world, {
        bounce: (x, y, z) => this.audio.clink({ x, y, z }, this.camera.position),
        stuck: (x, y, z) => { this.audio.clink({ x, y, z }, this.camera.position, true); this.effects.spark(x, y, z); },
      });
      this.pickView = new PickupView(this.scene);
      this.smokeView = new SmokeView(this.scene, settings.quality === "low");
      this.drops = new DroppedGuns(this.scene, this.world);
      this.bombView = new BombView(this.scene);
      this.bombView.onBeep = (x, y, z, urgent) => this.audio.bombBeep({ x, y, z }, this.camera.position, urgent);
      avatarHooks.gunDrop = (g, dx, dz, kind) => this.drops.add(g, dx, dz, kind);
      this.loaded = true;
    }
    // Dokular ve karakter modeli birlikte iner (model inemezse basit karakter çizilir)
    await Promise.all([this.mats.ensure(mapMaterials(getMap(preloadMap)), onProgress), preloadCharacter()]);
  }

  /** Şu an kurulu harita. */
  get mapId(): string {
    return this.worldView ? this.map.id : "";
  }

  /** Haritayı kurar (dokular yüklenir, eski harita kaldırılır). Aynı haritaysa bir şey yapmaz. */
  async setMap(id: string, onProgress?: (k: number) => void, night = false, weather = 0): Promise<void> {
    // Gece: aynı harita, karanlık gökyüzü ve ay ışığı
    // Hava: gökyüzü/sis teması + parçacıklar + ortam sesi
    const map = mapVariant(id, night, weather);
    if (this.worldView && this.map === map) { onProgress?.(1); return; }
    await this.mats.ensure(mapMaterials(map), onProgress);
    this.worldView?.dispose();
    this.weatherView?.dispose();
    this.weatherView = new WeatherView(this.scene, weather, settings.quality === "low", map);
    this.weatherView.setScale(window.innerHeight * this.pixelRatio, this.fovNow);
    this.map = map;
    this.world = new CollisionWorld(map);
    this.propsSeen = "";
    const low = settings.quality === "low";
    this.worldView = buildWorld(this.scene, this.renderer, map, this.mats, {
      shadows: this.quality.shadows,
      shadowSize: this.quality.shadowSize,
      backdrop: !low,
    });
    this.vm.scene.environment = this.scene.environment;
    this.effects.setWorld(this.world);
    this.projView.setWorld(this.world);
    this.pickView.setPoints(map.pickups);
    this.smokeView.clear();
    this.drops.setWorld(this.world);
    this.smokeView.setLook(night, low);
    this.hud.buildMinimap(map);
    this.resize();
    // Gölge haritası, shader'lar ve dokular şimdi hazırlansın (oyun sırasında takılmasın)
    await this.prewarm();
  }

  /**
   * Ön ısıtma: haritada henüz görünmeyen her şey (efektler, bomba/bıçak, karakter,
   * tüm silah modelleri) bir kez derlenir. Görüntüye etkisi yok; ilk kez görülen
   * şeylerdeki kısa donmaları (kasma) önler.
   */
  private async prewarm(): Promise<void> {
    const extra = new THREE.Group();
    extra.add(...this.projView.samples());
    const doll = new Avatar("", 0);
    extra.add(doll.root);
    // Diğer oyuncuların silahları: modeller şimdi kurulsun, malzemeleri derlensin
    for (let id = 0; id <= 5; id++) for (const m of worldGun(id).meshes) extra.add(m.clone());
    // Kaplama malzemeleri (başka oyuncunun kaplamalı silahı ilk görüldüğünde takılmasın)
    const chip = new THREE.BoxGeometry(0.01, 0.01, 0.01);
    for (let c = 1; c < CAMO_COUNT; c++) extra.add(new THREE.Mesh(chip, camoMaterial(c)!));
    // Kendi silahım: seçili kaplamayla kurulsun
    this.vm.setCamo(activeCamo());
    extra.position.copy(this.camera.position);
    this.scene.add(extra);
    const unstage = this.vm.stageAllForPrewarm();
    try {
      await Promise.all([
        prewarmScene(this.renderer, this.scene, this.camera),
        prewarmScene(this.renderer, this.vm.scene, this.vm.camera),
      ]);
    } catch (e) {
      console.warn("ön ısıtma yapılamadı", e);
    } finally {
      unstage();
      this.scene.remove(extra);
      doll.dispose();
    }
  }

  /**
   * Test/geliştirme: sunucuya bağlanmadan haritayı verilen kamera açısından çizer
   * (adres çubuğunda ?cam=x,y,z,yaw,pitch).
   */
  debugView(x: number, y: number, z: number, yaw: number, pitch: number): void {
    this.updateDolls();
    this.camera.position.set(x, y, z);
    this.camera.rotation.order = "YXZ";
    this.camera.rotation.set(pitch, yaw, 0);
    this.weatherView?.update(1 / 60, this.camera.position);
    this.worldView?.props.update(1 / 60);
    this.effects.update(0);
    this.render(false);
  }

  /** Test: eşya durumlarını sunucusuz uygula (kamera modu, ?props=...). */
  debugProps(states: string): void {
    for (let i = 0; i < states.length; i++) {
      const c = states.charCodeAt(i) - 48;
      this.world.setProp(i, c);
      this.worldView?.props.setState(i, c, true);
    }
  }

  /**
   * Test: kameranın önüne farklı duruşlarda karakterler koyar (?dolls=1).
   * Ayakta, yürüyen, eğilmiş, yukarı bakan, tabancalı, bıçaklı ve ölü.
   */
  private dolls: Array<{ a: Avatar; f: (t: number) => [number, number, number, number, number, number, boolean] }> = [];
  private dollT = 0;
  debugDolls(x: number, z: number, yaw: number, only = -1): void {
    const fx = -Math.sin(yaw), fz = -Math.cos(yaw), rx = Math.cos(yaw), rz = -Math.sin(yaw);
    const at = (side: number, dist: number) => [x + fx * dist + rx * side, z + fz * dist + rz * side] as const;
    const face = yaw + Math.PI; // kameraya dönük
    const poses: Array<[number, number, number, (t: number, px: number, pz: number) => [number, number, number, number, number, number, boolean]]> = [
      [0, -2.4, 5, (_t, px, pz) => [px, pz, face, 0, 0, 0, true]],
      [2, -1.2, 5, (t, px, pz) => [px + Math.sin(t * 0.9) * 1.5, pz, face + 0.4, 0, 0, 0, true]],
      [3, 0, 5, (_t, px, pz) => [px, pz, face, -0.3, 1, 0, true]],
      [0, 1.2, 5, (_t, px, pz) => [px, pz, face - 0.5, 0.6, 0, 0, true]],
      [1, 2.4, 5, (t, px, pz) => [px, pz + Math.sin(t * 2.4) * 2.5, face, 0, 0, 0, true]],
      [5, -1.8, 7.5, (_t, px, pz) => [px, pz, face + 0.8, 0, 0, 0, true]],
      [4, 0.6, 8, (_t, px, pz) => [px, pz, face, 0, 0, 0, true]],
      [0, 2.4, 8, (_t, px, pz) => [px, pz, face, 0, 0, 0, false]],
    ];
    poses.forEach(([weapon, side, dist, f], i) => {
      if (only >= 0 && i !== only) return;
      const a = new Avatar(`Asker ${i + 1}`, (i % 8) | ((i % 3) << 3));
      a.setWeapon(weapon);
      this.scene.add(a.root);
      const [px, pz] = at(side, dist);
      this.dolls.push({ a, f: (t) => f(t, px, pz) });
    });
  }
  private updateDolls(): void {
    if (!this.dolls.length) return;
    const dt = 1 / 60;
    this.dollT += dt;
    for (const d of this.dolls) {
      const [x, z, yaw, pitch, crouch, , alive] = d.f(this.dollT);
      d.a.update(dt, x, 0, z, yaw, pitch, crouch, alive, false, this.dollT);
    }
  }

  // -------------------------------------------------------------------------
  // Bağlantı
  // -------------------------------------------------------------------------

  /** Sunucudaki odaya katılır: açık sunucu, yeni özel oda veya kodla bulunan oda. */
  async join(serverUrl: string, name: string, target: JoinTarget): Promise<void> {
    const client = new Client(serverUrl);
    const primary = settings.primary;
    const look = { shirt: settings.shirt, skin: settings.skin, camo: activeCamo() };
    this.vm.setCamo(look.camo);
    const room = target.kind === "public"
      ? await client.joinOrCreate("match", { serverId: target.serverId, name, primary, look }, MatchState)
      : target.kind === "create"
        ? await client.create("private", { name, primary, look, ...target.settings }, MatchState)
        : await client.joinById(target.roomId, { name, primary, look, password: target.password ?? "" }, MatchState);
    this.room = room;
    this.mySid = room.sessionId;
    this.matchStartT = -1;
    this.matchRecorded = false;
    this.leaving = false;

    const predict = Predict.get(room, { mode: "lerp", delay: INTERP_DELAY_MS });
    this.predict = predict;
    // Diğer oyuncular: konum doğrusal, açılar en kısa yoldan yumuşatılır.
    // snap: 4 m'den büyük sıçrama = yeniden doğma; kaydırmadan ışınlanır.
    predict.attachAll("players", { mode: "lerp", fields: ["x", "y", "z", "crouch"], snap: 4 });
    predict.attachAll("players", { mode: "lerp", fields: ["yaw", "pitch"], angle: true });

    this.input = room.input({ type: PlayerInput, mode: "reliable" });
    const cb = Callbacks.get(room);

    this.unsubs.push(cb.onAdd("players", (p: unknown, key: unknown) => {
      const sid = key as string;
      if (sid === this.mySid) this.setupLocalPlayer(p as Player);
      else this.addAvatar(sid, p as Player);
    }));
    this.unsubs.push(cb.onRemove("players", (_p: unknown, key: unknown) => {
      const sid = key as string;
      this.avatars.get(sid)?.dispose();
      this.avatars.delete(sid);
      this.stepDist.delete(sid);
    }));

    room.onMessage(MSG.shot, (m: ShotFx) => this.onRemoteShot(m));
    room.onMessage(MSG.hit, (m: HitConfirm) => {
      this.hud.hitMarker(m.h, m.k);
      this.vm.knifeHit();
      this.audio.hit(m.h, m.k);
      this.controls.vibrate(m.k ? 45 : 12);
    });
    room.onMessage(MSG.hurt, (m: Hurt) => this.onHurt(m));
    room.onMessage(MSG.kill, (m: KillFeed) => this.onKill(m));
    room.onMessage(MSG.throw, (m: ThrowFx) => {
      this.projView.spawn(m.i, m.s, m.k, m.o[0], m.o[1], m.o[2], m.v[0], m.v[1], m.v[2]);
      this.lastSeenShot.set(m.s, this.time);
    });
    room.onMessage(MSG.projEnd, (m: ProjEnd) => this.onProjEnd(m));
    room.onMessage(MSG.bomb, (m: BombEvent) => this.onBombEvent(m));
    // Varil patlaması: el bombası gibi efekt + daha büyük ateş
    room.onMessage(MSG.blast, (m: Blast) => {
      this.lastBlast = { x: m.x, y: m.y, z: m.z, t: this.time };
      this.effects.explosion(m.x, m.y, m.z, true);
      this.audio.explosion({ x: m.x, y: m.y, z: m.z }, this.camera.position);
      this.blastShake(m.x, m.y, m.z);
    });
    // Hazır mesajlar ve sesli konuşma
    room.onMessage(MSG.chat, (m: { s: string; i: number }) => {
      const name = m.s === this.mySid ? t("you") : room.state.players.get(m.s)?.name ?? "?";
      this.chat.message(name, m.i, m.s === this.mySid);
      this.audio.chatPing();
    });
    room.onMessage(MSG.iceCfg, (m: { servers: RTCIceServer[] }) => {
      this.iceServers = m.servers;
      this.voice?.setIce(m.servers);
    });
    // Katılınca diğerleri + ICE sunucuları (iceCfg, oyun dinlemeye başlamadan gelmiş olabilir)
    room.onMessage(MSG.voiceList, (m: { list: string[]; ice?: RTCIceServer[] }) => {
      if (m.ice) { this.iceServers = m.ice; this.voice?.setIce(m.ice); }
      this.voice?.onList(m.list);
    });
    room.onMessage(MSG.voice, (m: { s: string; on: boolean }) => {
      this.voice?.onVoice(m.s, m.on);
      if (!m.on) this.chat.setTalking(m.s, "", false);
    });
    room.onMessage(MSG.rtc, (m: { from: string; d: never }) => { void this.voice?.onRtc(m.from, m.d); });
    room.onMessage(MSG.talk, (m: { s: string; on: boolean }) => {
      this.chat.setTalking(m.s, room.state.players.get(m.s)?.name ?? "?", m.on);
    });
    this.chat.reset();
    this.chat.fillPanel();
    this.applyVoiceMode();

    room.onDrop(() => this.events.onStatus(t("reconnecting")));
    room.onReconnect(() => this.events.onStatus(""));
    room.onLeave((code) => {
      // Oda sahibi attıysa açık mesaj; değilse bağlantı koptu
      if (!this.leaving) this.events.onExit(code === KICK_CODE ? t("kicked") : `${t("disconnected")} (${code})`);
      this.cleanupRoom();
    });

    // Odanın arenası ilk durumla gelir; harita kurulmadan oyun başlamaz
    const t0 = performance.now();
    while (!room.state.mapId && performance.now() - t0 < 5000) await new Promise((r) => setTimeout(r, 30));
    await this.setMap(room.state.mapId || "depo", undefined, room.state.night, room.state.weather);
    this.audio.ambient(room.state.weather);
    // Mod: kilitli silahlı modlarda silah değiştirme/seçme ve bomba düğmeleri gizlenir (CSS)
    document.body.dataset.mode = room.state.mode || "ffa";
    this.bombView.setMap(this.map, modeRules(room.state.mode).rounds === true);
  }

  /** Bu odanın sahibi miyiz? (yalnız özel odalarda anlamlı) */
  isHost(): boolean {
    const st = this.room?.state;
    return !!st && !!st.code && st.host === this.mySid;
  }

  /** Odadaki diğer oyuncular (oda sahibinin "at" listesi için). */
  otherPlayers(): { sid: string; name: string }[] {
    const out: { sid: string; name: string }[] = [];
    this.room?.state.players.forEach((p: Player, sid: string) => { if (sid !== this.mySid) out.push({ sid, name: p.name }); });
    return out;
  }

  /** Oda sahibi: oyuncuyu odadan atar. */
  kick(sid: string): void {
    this.room?.send(MSG.kick, { s: sid });
  }

  /** Oda sahibi: maç bitince rövanşı hemen başlatır. */
  rematch(): void {
    this.room?.send(MSG.rematch);
  }

  /** Bulunulan odanın bilgisi (ilk durum geldikten sonra dolu). */
  roomInfo(): RoomInfo | null {
    const st = this.room?.state;
    if (!st) return null;
    return { serverId: st.serverId, serverName: st.serverName, code: st.code, mode: st.mode, map: st.mapId };
  }

  /** Oda bilgisi sunucudan gelene kadar bekler (özel oda kodu için). */
  async waitRoomInfo(timeoutMs = 3000): Promise<RoomInfo | null> {
    const t0 = performance.now();
    while (performance.now() - t0 < timeoutMs) {
      const info = this.roomInfo();
      if (info && (info.serverId > 0 || info.code)) return info;
      await new Promise((r) => setTimeout(r, 50));
    }
    return this.roomInfo();
  }

  /** Kendi oyuncumuz: tahmin (reconciler) kurulumu. */
  private setupLocalPlayer(p: Player): void {
    this.myPlayer = p;
    this.lastModeWeapon = -1;
    // Maça girerken modun kısa açıklaması (takım maçında hangi takımda olduğun)
    const mode = this.room!.state.mode;
    const intro = modeRules(mode).teams ? t(p.team === TEAM_BLUE ? "youBlue" : "youRed") : mode === "gungame" ? t("ggIntro") : mode === "knife" ? t("knifeIntro") : "";
    if (intro) setTimeout(() => this.hud.announce(intro), 1500);
    this.lookYaw = p.yaw;
    this.lookPitch = 0;
    this.me = this.predict!.reconciler(p, {
      input: this.input!,
      fields: [...PREDICTED_FIELDS],
      // Ani büyük düzeltme (ışınlanma/yeniden doğma) kaydırılmadan atlanır
      snap: 3,
      step: (ctx, s, cmd) => {
        stepPlayer(s, cmd, ctx.dt, this.world, this.stepOut);
        // Efektler sadece ilk (canlı) adımda; geri sarıp yeniden oynatmada tekrar çalmaz
        if (!ctx.isReplay && this.stepOut.events) this.onLocalEvents(this.stepOut, s);
      },
    });
    const cb = Callbacks.get(this.room!);
    this.unsubs.push(cb.listen(p, "alive", (alive: boolean, prev: boolean) => {
      if (alive && prev === false) {
        // Yeniden doğdu: doğuş noktasının yönüne bak
        this.lookYaw = p.yaw;
        this.lookPitch = 0;
        this.controls.resetToggles();
        this.deathBy = "";
        this.myDeath = null;
        this.killerSid = "";
      }
      if (!alive) this.controls.resetToggles();
    }));
  }

  private addAvatar(sid: string, p: Player): void {
    const a = new Avatar(p.name, p.color);
    this.scene.add(a.root);
    this.avatars.set(sid, a);
    this.stepDist.set(sid, 0);
  }

  /** Maçtan çık. */
  async leave(): Promise<void> {
    this.leaving = true;
    const r = this.room;
    this.cleanupRoom();
    try { await r?.leave(true); } catch { /* zaten kopmuş */ }
  }

  /** Sesli konuşma modunu uygula (maça girince ve ayar değişince). */
  applyVoiceMode(): void {
    const mode = settings.voiceMode;
    this.voice?.stop();
    this.voice = null;
    this.chat.setMode(mode);
    this.chat.setDenied(false);
    const room = this.room;
    if (!room || mode === "off" || typeof RTCPeerConnection === "undefined") {
      if (mode !== "off" && typeof RTCPeerConnection === "undefined") this.chat.setMode("off");
      return;
    }
    const v = new VoiceChat((type, msg) => this.room?.send(type, msg), this.mySid, () => this.audio.voiceOutput(), mode);
    if (this.iceServers) v.setIce(this.iceServers);
    v.onTalk = (_sid, on) => this.chat.setTalking(this.mySid, t("you"), on);
    this.voice = v;
    v.start();
    if (mode === "open") setTimeout(() => this.noteMicDenied(), 2500);
  }

  /** Mikrofon izni alınamadıysa düğmede ve bir kez duyuruyla göster. */
  private micWarned = false;
  private noteMicDenied(): void {
    if (!this.voice?.micDenied) return;
    this.chat.setDenied(true);
    if (!this.micWarned) { this.micWarned = true; this.hud.announce(t("micDenied")); }
  }

  /** Test/teşhis: sesli konuşma bağlantı durumları. */
  debugVoice(): { active: boolean; peers: Record<string, string>; mic: boolean } {
    return { active: !!this.voice?.isActive, peers: this.voice?.states() ?? {}, mic: !!this.voice?.micOn };
  }

  private cleanupRoom(): void {
    delete document.body.dataset.mode;
    this.voice?.stop();
    this.voice = null;
    this.iceServers = null;
    this.chat.reset();
    document.body.classList.remove("match-ended");
    this.propsSeen = "";
    this.audio.ambient(0);
    this.hud.setRematch(false);
    for (const u of this.unsubs) u();
    this.unsubs = [];
    for (const a of this.avatars.values()) a.dispose();
    this.avatars.clear();
    this.me?.dispose();
    this.predict?.dispose();
    this.me = null;
    this.predict = null;
    this.projView?.clear();
    this.input = null;
    this.myPlayer = null;
    this.room = null;
    this.stop();
  }

  // -------------------------------------------------------------------------
  // Olaylar
  // -------------------------------------------------------------------------

  /** Kendi adımımızın olayları: atış, zıplama, iniş, şarjör. */
  private onLocalEvents(out: StepOut, s: Player): void {
    const ev = out.events;
    if (ev & EV_FIRE) {
      const w = weaponById(out.weapon);
      this.vm.fire(w.kick);
      this.audio.gunshot(null, undefined, w.id);
      this.shakeT = Math.min(0.12, this.shakeT + 0.04 * w.kick);
      const cam = this.camera.position;
      forwardFromAngles(this.lookYaw, this.lookPitch, this.fwd);
      if (!w.melee) {
        this.effects.muzzleLight(cam.x + this.fwd.x * 0.9, cam.y + this.fwd.y * 0.9 - 0.1, cam.z + this.fwd.z * 0.9);
        // Kovan: kameranın sağından
        const rx = Math.cos(this.lookYaw), rz = -Math.sin(this.lookYaw);
        this.effects.shell(cam.x + rx * 0.18 + this.fwd.x * 0.35, cam.y - 0.12, cam.z + rz * 0.18 + this.fwd.z * 0.35, rx, rz, this.fwd.x, this.fwd.z);
      }
      // Görsel isabet: harita + diğer oyuncuların ekrandaki konumu (hasarı sunucu belirler)
      this.vm.muzzleWorld(this.tmpV2);
      const mx = cam.x + this.tmpV2.x, my = cam.y + this.tmpV2.y, mz = cam.z + this.tmpV2.z;
      for (let i = 0; i < out.pellets; i++) {
        const dx = out.dirs[i * 3], dy = out.dirs[i * 3 + 1], dz = out.dirs[i * 3 + 2];
        let tMax = w.range;
        let surface = -1, nAxis = 0;
        if (this.world.raycast(out.ox, out.oy, out.oz, dx, dy, dz, w.range, this.ray)) {
          tMax = this.ray.t;
          surface = this.surfaceAt(this.ray.box);
          nAxis = this.ray.nx !== 0 ? (this.ray.nx > 0 ? 1 : 2) : this.ray.ny !== 0 ? (this.ray.ny > 0 ? 3 : 4) : (this.ray.nz > 0 ? 5 : 6);
        }
        const victim = this.rayRemotePlayers(out.ox, out.oy, out.oz, dx, dy, dz, tMax);
        if (victim >= 0) { tMax = victim; surface = Surface.Flesh; nAxis = 0; }
        const ex = out.ox + dx * tMax, ey = out.oy + dy * tMax, ez = out.oz + dz * tMax;
        if (!w.melee && (i === 0 || out.pellets <= 3)) this.effects.tracer(mx, my, mz, ex, ey, ez);
        if (surface >= 0) {
          this.effects.impact(ex, ey, ez, surface, nAxis);
          if (i === 0) this.audio.impact({ x: ex, y: ey, z: ez }, surface, cam);
        }
      }
    }
    if (ev & EV_THROW) {
      this.projView.spawn(`${this.mySid}:${out.throwId}`, this.mySid, out.throwKind, out.tx, out.ty, out.tz, out.tvx, out.tvy, out.tvz);
      this.vm.throwAnim(out.throwKind === THROW_KNIFE);
      this.audio.throwSound();
    }
    if (ev & EV_SWITCH) this.audio.draw();
    if (ev & EV_JUMP) this.audio.jump();
    if (ev & EV_LAND) { this.audio.land(); this.vm.land(); }
    if (ev & EV_RELOAD) this.audio.reload(weaponById(s.weapon).reloadTime);
    if (ev & EV_DRY) this.audio.dryFire();
  }

  /** Çarpışma kutusunun yüzey türü (eşya kutuları dahil: harita kutularından sonra gelir). */
  private surfaceAt(box: number): number {
    return box >= 0 && box < this.world.mats.length ? surfaceOf(this.world.mats[box] as Mat) : Surface.Concrete;
  }

  /**
   * Eşya durumlarını sunucudan gelen dizgeyle eşitle (her kare; değişmediyse hemen döner).
   * İlk eşitlemede (harita yeni kuruldu / yeniden bağlanıldı) animasyon ve ses yok.
   */
  private syncProps(): void {
    const s = this.room?.state.props;
    const wv = this.worldView;
    if (!s || !wv || s === this.propsSeen) return;
    const first = this.propsSeen.length !== s.length;
    for (let i = 0; i < s.length; i++) {
      const c = s.charCodeAt(i) - 48;
      if (!first && this.propsSeen.charCodeAt(i) - 48 === c) continue;
      this.world.setProp(i, c);
      wv.props.setState(i, c, first);
      if (!first) this.propFx(i, c);
    }
    this.propsSeen = s;
  }

  /** Eşya durum değişiminin efekti/sesi. (Varil patlaması ayrı mesajla gelir.) */
  private propFx(i: number, state: number): void {
    const wv = this.worldView!;
    const c = wv.props.center(i);
    if (!c) return;
    const cam = this.camera.position;
    const kind = wv.props.kind(i);
    if (kind === PropKind.Glass && state === 1) {
      this.effects.glass(c.x, c.y, c.z);
      this.audio.glass(c, cam);
    } else if (kind === PropKind.Door) {
      this.audio.door(c, cam, state === 1);
    }
  }

  /** Patlama sonrası kamera sarsıntısı + titreşim (yakınlığa göre). */
  private blastShake(x: number, y: number, z: number): void {
    const cam = this.camera.position;
    const d = Math.hypot(x - cam.x, y - cam.y, z - cam.z);
    if (d < 18) {
      this.shakeT = Math.min(0.5, this.shakeT + (18 - d) / 30);
      this.controls.vibrate(d < 8 ? 120 : 50);
    }
  }

  /** Diğer oyuncuların ekranda çizildiği konumlara ışın; en yakın isabet mesafesi (-1 = yok). */
  private rayRemotePlayers(ox: number, oy: number, oz: number, dx: number, dy: number, dz: number, maxT: number): number {
    const st = this.room?.state;
    const pr = this.predict;
    if (!st || !pr) return -1;
    let best = -1, bestT = maxT;
    st.players.forEach((p: Player, sid: string) => {
      if (sid === this.mySid || !p.alive || this.isMate(p)) return;
      const x = pr.value(p, "x"), y = pr.value(p, "y"), z = pr.value(p, "z"), c = pr.value(p, "crouch");
      if (rayPlayer(ox, oy, oz, dx, dy, dz, x, y, z, c, bestT, this.pHit)) { bestT = this.pHit.t; best = bestT; }
    });
    return best;
  }

  /** Başka oyuncunun atışı: ses, namlu ateşi, iz mermisi, isabet efekti. */
  private onRemoteShot(m: ShotFx): void {
    const cam = this.camera.position;
    const av = this.avatars.get(m.s);
    let sx = m.o[0], sy = m.o[1] - 0.2, sz = m.o[2];
    if (av) {
      av.muzzle.getWorldPosition(this.tmpV);
      sx = this.tmpV.x; sy = this.tmpV.y; sz = this.tmpV.z;
    }
    const melee = m.w === KNIFE_ID;
    if (melee) av?.melee();
    if (!melee) this.lastSeenShot.set(m.s, this.time);
    this.audio.gunshot({ x: sx, y: sy, z: sz }, cam, m.w);
    if (!melee) this.effects.muzzleLight(sx, sy, sz);
    const n = m.e.length / 5;
    for (let i = 0; i < n; i++) {
      const ex = m.e[i * 5], ey = m.e[i * 5 + 1], ez = m.e[i * 5 + 2], surf = m.e[i * 5 + 3], ax = m.e[i * 5 + 4];
      // Bıçak ıskaladıysa (menzil sonu) hiçbir şey çizme
      if (melee && surf < 0) continue;
      if (!melee && (i === 0 || n <= 3)) this.effects.tracer(sx, sy, sz, ex, ey, ez);
      if (surf >= 0) {
        this.effects.impact(ex, ey, ez, surf, ax);
        if (i === 0) this.audio.impact({ x: ex, y: ey, z: ez }, surf, cam);
      }
    }
  }

  private onHurt(m: Hurt): void {
    const me = this.myPlayer;
    if (!me) return;
    const dx = m.x - me.x, dz = m.z - me.z;
    const yawTo = Math.atan2(-dx, -dz);
    const rel = wrapAngle(yawTo - this.lookYaw);
    this.hud.hurt(m.d, -rel);
    this.audio.hurt();
    this.controls.vibrate(25);
    this.shakeT = Math.min(0.2, this.shakeT + 0.08);
  }

  private onKill(m: KillFeed): void {
    const st = this.room?.state;
    if (!st) return;
    const kName = m.k ? (m.k === this.mySid ? t("you") : st.players.get(m.k)?.name ?? "?") : "";
    const vName = m.v === this.mySid ? t("you") : st.players.get(m.v)?.name ?? "?";
    const wName = m.k ? weaponName(m.w, getLang()) + (m.b ? " ↩" : "") : t("fell");
    this.hud.killFeed(kName, vName, wName, m.h, m.k === this.mySid, m.v === this.mySid);
    const info = this.deathInfo(m);
    if (info) {
      if (m.v === this.mySid) { this.myDeath = info; this.killerSid = m.k !== this.mySid ? m.k : ""; }
      else this.avatars.get(m.v)?.die(info);
    }
    if (m.v === this.mySid) {
      this.deathBy = m.k && m.k !== this.mySid ? t("killedBy", { name: st.players.get(m.k)?.name ?? "?" }) : t("fell");
      this.controls.vibrate(80);
    }
    if (m.v === this.mySid) this.gainXp({ t: "death" });
    else if (m.k === this.mySid) this.gainXp({ t: "kill", w: m.w, head: m.h, back: !!m.b, streak: m.st });
    if (m.k === this.mySid && m.v !== this.mySid) {
      const ann = m.st >= 10 ? t("streak10") : m.st >= 5 ? t("streak5") : m.st === 3 ? t("tripleKill") : m.st === 2 ? t("doubleKill")
        : m.b ? t("backstab") : m.w === GRENADE_ID ? t("grenadeKill") : m.w === THROWN_KNIFE_ID ? t("knifeKill") : m.h ? t("headshot") : "";
      if (ann) this.hud.announce(ann);
    }
  }

  /**
   * Ölen nasıl düşecek: öldürenden (patlamada patlamadan) uzağa, duvar varsa boş yana;
   * kafadan vuruşta yığılır, patlamada savrulur, ağır silahlar daha çok iter.
   */
  private deathInfo(m: KillFeed): DeathInfo | null {
    const st = this.room?.state, pr = this.predict;
    const v = st?.players.get(m.v);
    if (!st || !pr || !v) return null;
    const isMe = m.v === this.mySid;
    const vx = isMe ? this.camera.position.x : pr.value(v, "x"), vz = isMe ? this.camera.position.z : pr.value(v, "z");
    const vy = pr.value(v, "y");
    const blast = m.w === GRENADE_ID && this.time - this.lastBlast.t < 0.6;
    const kind = blast ? DEATH_BLAST : m.h ? DEATH_HEAD : m.w === KNIFE_ID || m.w === THROWN_KNIFE_ID ? DEATH_MELEE : DEATH_NORMAL;
    let sx = NaN, sz = NaN;
    if (blast) { sx = this.lastBlast.x; sz = this.lastBlast.z; }
    else {
      const k = m.k && m.k !== m.v ? st.players.get(m.k) : undefined;
      if (k) {
        sx = m.k === this.mySid ? this.camera.position.x : pr.value(k, "x");
        sz = m.k === this.mySid ? this.camera.position.z : pr.value(k, "z");
      }
    }
    let dx: number, dz: number;
    if (Number.isFinite(sx) && Math.hypot(vx - sx, vz - sz) > 0.05) { dx = vx - sx; dz = vz - sz; }
    else {
      // Kaynağı bilinmiyor (düşme vb.): baktığı yöne yığılır
      const yaw = isMe ? this.lookYaw : pr.value(v, "yaw");
      dx = -Math.sin(yaw); dz = -Math.cos(yaw);
    }
    const [fx, fz] = freeFallDir(this.world, this.ray, vx, vy, vz, dx, dz);
    return { dirX: fx, dirZ: fz, kind, knock: knockOf(kind, m.w === 3 || m.w === 4) };
  }

  /**
   * Flaş patladı: bize etkisi (göz kamaşması) bakış yönümüze, uzaklığa ve aradaki
   * duvara göre burada hesaplanır. Ölüyken etkilemez.
   */
  private onFlash(x: number, y: number, z: number): void {
    const me = this.room?.state.players.get(this.mySid);
    if (!me?.alive) return;
    const c = this.camera.position;
    forwardFromAngles(this.lookYaw, this.lookPitch, this.fwd);
    const dur = flashDuration(this.world, this.ray, c.x, c.y, c.z, this.fwd.x, this.fwd.y, this.fwd.z, x, y, z);
    if (dur <= 0) return;
    this.smokeView.flash(dur);
    this.audio.deafen(dur);
    this.controls.vibrate(60);
    if (dur > 1.5) this.hud.announce(t("flashed"));
  }

  /**
   * Ölüm kamerası: göz, yerçekimiyle hızlanarak yere düşer, darbe yönüne savrulur,
   * baş yana yatar; sonra yavaşça öldürene doğru döner (kimin vurduğu görülsün).
   */
  private deathCamera(dt: number, mp: Player): void {
    this.myDeadAge += dt;
    const t = this.myDeadAge;
    const d = this.myDeath;
    const fall = Math.min(1, t / 0.55);
    const h = this.myDeathEye + (0.32 - this.myDeathEye) * fall * fall;
    const knock = d ? 1 - (1 - Math.min(1, t / 0.45)) ** 2 : 0;
    const kx = d ? d.dirX * d.knock * knock : 0, kz = d ? d.dirZ * d.knock * knock : 0;
    let x = mp.x + kx, z = mp.z + kz;
    // Kamera duvarın içine girmesin
    const kl = Math.hypot(kx, kz);
    if (kl > 0.01 && this.world.raycast(mp.x, mp.y + h, mp.z, kx / kl, 0, kz / kl, kl + 0.25, this.ray)) {
      const s = Math.max(0, this.ray.t - 0.25) / kl;
      x = mp.x + kx * s; z = mp.z + kz * s;
    }
    this.camera.position.set(x, mp.y + h, z);
    // Öldüreni izle (yarım saniye sonra başlar, yumuşakça)
    const k = this.killerSid ? this.room?.state.players.get(this.killerSid) : undefined;
    if (k && t > 0.5 && this.predict) {
      const tx = this.predict.value(k, "x") - x, tz = this.predict.value(k, "z") - z;
      const ty = this.predict.value(k, "y") + 1.3 - (mp.y + h);
      const yaw = Math.atan2(-tx, -tz), pitch = Math.atan2(ty, Math.hypot(tx, tz));
      const r = Math.min(1, dt * 2.2);
      this.lookYaw = wrapAngle(this.lookYaw + wrapAngle(yaw - this.lookYaw) * r);
      this.lookPitch += (Math.max(-0.6, Math.min(0.6, pitch)) - this.lookPitch) * r;
    } else if (t < 0.55) {
      // Düşerken baş öne/yana sallanır
      this.lookPitch += (-0.25 - this.lookPitch) * Math.min(1, dt * 4);
    }
  }

  /** Ölüyken başın yana yatışı (düşerken artar). */
  private deathRoll(): number {
    if (this.specSid) return 0;
    return 0.38 * Math.min(1, this.myDeadAge / 0.5);
  }

  /**
   * Bomba modunda ölünce (2,5 sn sonra) canlı bir takım arkadaşının gözünden izlenir.
   * Ateşe dokununca sıradaki arkadaşa geçer. İzlenecek kimse yoksa false.
   */
  private spectate(mp: Player, fire: boolean): boolean {
    const st = this.room?.state, pr = this.predict;
    const tap = fire && !this.specFirePrev;
    this.specFirePrev = fire;
    if (!st || !pr || !modeRules(st.mode).rounds || this.myDeadAge < 2.5) { this.specSid = ""; return false; }
    const mates: string[] = [];
    st.players.forEach((p: Player, sid: string) => { if (sid !== this.mySid && p.alive && p.team === mp.team) mates.push(sid); });
    if (!mates.length) { this.specSid = ""; return false; }
    let i = mates.indexOf(this.specSid);
    if (i < 0) i = 0;
    else if (tap) i = (i + 1) % mates.length;
    this.specSid = mates[i];
    const p = st.players.get(this.specSid)!;
    this.camera.position.set(pr.value(p, "x"), pr.value(p, "y") + eyeHeight(pr.value(p, "crouch")), pr.value(p, "z"));
    this.lookYaw = pr.value(p, "yaw");
    this.lookPitch = pr.value(p, "pitch");
    return true;
  }

  /** Bomba modu olayları: duyurular, sesler, patlama. */
  private onBombEvent(m: BombEvent): void {
    const st = this.room?.state, mp = this.myPlayer;
    if (!st || !mp) return;
    const atk = mp.team === st.atk;
    const site = (i?: number) => (i === 1 ? "B" : "A");
    switch (m.e) {
      case "round": {
        const myAtk = mp.team === m.a;
        this.smokeView.clear();
        this.drops.clear();
        this.specSid = "";
        this.hud.announce(`${t(myAtk ? "roundAtk" : "roundDef", { n: m.r ?? 1 })} · ${t(myAtk ? "atkHint" : "defHint")}`);
        break;
      }
      case "half": this.hud.announce(t("halfTime")); break;
      case "pick": if (m.s === this.mySid) { this.hud.announce(t("bombYours")); this.audio.pickup(); } break;
      case "drop": if (atk && m.s !== this.mySid) this.hud.announce(t("bombDropped")); break;
      case "plant": if (m.s === this.mySid) this.gainXp({ t: "plant" }); this.hud.announce(t("bombPlanted", { site: site(m.site) })); this.audio.bombSignal(true); break;
      case "defuse": if (m.s === this.mySid) this.gainXp({ t: "defuse" }); this.hud.announce(t("bombDefused")); this.audio.bombSignal(false); break;
      case "boom": {
        const x = m.x ?? 0, y = m.y ?? 0, z = m.z ?? 0;
        // Büyük patlama: birkaç ateş topu, güçlü sarsıntı
        this.effects.explosion(x, y, z, true);
        setTimeout(() => this.effects.explosion(x + 1.5, y + 0.5, z - 1, true), 90);
        setTimeout(() => this.effects.explosion(x - 1.2, y + 0.8, z + 1.3, true), 180);
        this.audio.explosion({ x, y, z }, this.camera.position);
        this.blastShake(x, y, z);
        this.shakeT = Math.max(this.shakeT, 1.2);
        break;
      }
      case "end": {
        const won = m.t === mp.team;
        this.hud.announce(`${t(won ? "roundWon" : "roundLost")} — ${t(`why${m.w ?? 1}` as "why1")}`);
        break;
      }
    }
  }

  /** Bomba türünü değiştir: sıradaki, elinde olan türe geçer. */
  private cycleBomb(s: { gren: number; smoke: number; flash: number } | null): void {
    const counts = s ? [s.gren, s.smoke, s.flash] : [1, 1, 1];
    for (let i = 1; i <= 3; i++) {
      const k = (this.bombSel + i) % 3;
      if (counts[k] > 0) { this.bombSel = k; break; }
    }
    this.audio.draw();
  }

  /** Cismin sonu: el bombası patlaması (efekt, ses, sarsıntı) veya bıçağın birine saplanması. */
  private onProjEnd(m: ProjEnd): void {
    this.projView.remove(m.i);
    const cam = this.camera.position;
    if (m.k === THROW_GRENADE) {
      this.lastBlast = { x: m.x, y: m.y, z: m.z, t: this.time };
      this.effects.explosion(m.x, m.y, m.z);
      this.audio.explosion({ x: m.x, y: m.y, z: m.z }, cam);
      this.blastShake(m.x, m.y, m.z);
    } else if (m.k === THROW_SMOKE) {
      this.smokeView.add(m.x, m.y, m.z, this.time);
      this.effects.smokePop(m.x, m.y, m.z);
      this.audio.smoke({ x: m.x, y: m.y, z: m.z }, cam);
    } else if (m.k === THROW_FLASH) {
      this.effects.flashbang(m.x, m.y, m.z);
      this.audio.flashbang({ x: m.x, y: m.y, z: m.z }, cam);
      this.onFlash(m.x, m.y + 0.15, m.z);
    } else {
      this.effects.impact(m.x, m.y, m.z, Surface.Flesh, 0);
    }
  }

  // -------------------------------------------------------------------------
  // Döngü
  // -------------------------------------------------------------------------

  start(): void {
    if (this.running) return;
    this.running = true;
    this.controls.enabled = true;
    this.hud.show(true);
    this.lastFrame = performance.now();
    this.nextFrameAt = 0;
    requestAnimationFrame(this.frame);
  }

  stop(): void {
    this.running = false;
    this.controls.enabled = false;
    this.hud.show(false);
  }

  /** Menü açıkken girdiyi durdur (oyun arkada çalışmaya devam eder). */
  setPaused(p: boolean): void {
    this.controls.enabled = !p;
    if (p) this.controls.resetToggles();
  }

  private frame = (now: number): void => {
    if (!this.running) return;
    requestAnimationFrame(this.frame);
    // FPS sınırı: ekran daha hızlıysa bazı kareler atlanır. "Sıradaki kare zamanı"
    // tutulur ki 120 Hz ekranda 90 FPS gibi tam bölünmeyen hızlar da ortalamada tutsun.
    const interval = 1000 / (settings.fps || 120);
    if (now < this.nextFrameAt - 1) return;
    this.nextFrameAt = Math.max(this.nextFrameAt + interval, now);
    const dt = Math.min(0.1, Math.max(0, (now - this.lastFrame) / 1000));
    this.frameDt = dt;
    this.lastFrame = now;
    this.time += dt;
    this.measureFps(dt, now);

    const room = this.room, predict = this.predict, input = this.input;
    if (!room || !predict || !input) { this.render(); return; }
    const st = room.state;
    const me = this.me;
    const mp = this.myPlayer;
    const cs = this.controls.state;
    const alive = !!mp?.alive;
    const playing = st.phase === 0;

    // 1) Bakış (her kare, gecikmesiz)
    if (this.controls.enabled && alive) {
      this.lookYaw = wrapAngle(this.lookYaw - cs.lookDX);
      this.lookPitch = Math.max(-PITCH_LIMIT, Math.min(PITCH_LIMIT, this.lookPitch - cs.lookDY));
      this.applyAimAssist(dt, cs.lookDX !== 0 || cs.lookDY !== 0 || cs.moveF !== 0 || cs.moveR !== 0);
    }
    const lookDX = cs.lookDX, lookDY = cs.lookDY;
    cs.lookDX = 0; cs.lookDY = 0;

    // 2) Sabit adımlı girdi gönderimi (gönderilen her girdi yerelde de simüle edilir)
    const knifeInHand = me?.state.weapon === KNIFE_ID;
    this.controls.knifeMode = knifeInHand;
    if (cs.jumpTap) { this.jumpBuffer = 5; cs.jumpTap = false; }
    if (cs.reloadTap) {
      // Bıçakta şarjör yok: düğme bıçağa özel gösteri animasyonunu oynatır
      if (knifeInHand) this.vm.inspect();
      else this.reloadBuffer = 2;
      cs.reloadTap = false;
    }
    if (cs.switchTap) { this.switchReq = cs.switchTap; cs.switchTap = 0; }
    if (cs.gtypeTap) { this.cycleBomb(me?.state ?? null); cs.gtypeTap = false; }
    // Bomba düğmesi seçili türü atar (bıçak fırlatma = 2 olduğu gibi gider)
    if (cs.throwTap) { this.throwReq = cs.throwTap === 1 ? BOMB_KINDS[this.bombSel] : cs.throwTap; this.throwBuffer = 5; cs.throwTap = 0; }
    const steps = predict.tick(now);
    const active = this.controls.enabled;
    for (let i = 0; i < steps; i++) {
      const d = input.data;
      d.mf = active ? Math.round(cs.moveF * AXIS_MAX) : 0;
      d.mr = active ? Math.round(cs.moveR * AXIS_MAX) : 0;
      d.yaw = this.lookYaw;
      d.pitch = this.lookPitch;
      // Otomatik ateş (ayar): nişangah rakibin üstündeyse düğmeye basılmasa da ateş (bıçakta değil)
      d.fire = active && playing && (cs.fire || (settings.autoFire && this.aimOnEnemy && !knifeInHand));
      d.ads = active && cs.ads && !knifeInHand;
      // Silah seçimi tek adımlık; fırlatma birkaç adım tekrar denenir (atış arasına denk gelirse)
      d.sel = active ? this.switchReq : 0;
      this.switchReq = 0;
      d.thr = active && playing && this.throwBuffer > 0 ? this.throwReq : 0;
      // Bomba modu: kurar/imha ederken durulur, ateş edilmez
      d.use = active && playing && cs.use && this.canAct !== 0;
      if (d.use) { d.mf = 0; d.mr = 0; d.fire = false; }
      if (this.throwBuffer > 0) this.throwBuffer--;
      d.crouch = active && cs.crouch;
      d.jump = active && this.jumpBuffer > 0;
      d.reload = active && this.reloadBuffer > 0;
      if (this.jumpBuffer > 0) this.jumpBuffer--;
      if (this.reloadBuffer > 0) this.reloadBuffer--;
      input.send();
    }

    // 3) Kamera: tahmin edilen konum + yerel bakış + geri tepme
    let speed = 0, grounded = true, crouch = 0, ads = false, reloadK = 0, spray = 0;
    const w = weaponById(me?.state.weapon ?? 0);
    this.vm.setWeapon(w.id);
    if (me && mp) {
      const px = predict.value(mp, "x"), py = predict.value(mp, "y"), pz = predict.value(mp, "z");
      crouch = predict.value(mp, "crouch");
      const s = me.state;
      speed = Math.hypot(s.vx, s.vz);
      grounded = s.grounded;
      ads = s.ads;
      spray = predict.value(mp, "spray");
      reloadK = s.reloadT > 0 ? 1 - s.reloadT / w.reloadTime : 0;
      if (alive) {
        this.camera.position.set(px, py + eyeHeight(crouch), pz);
        this.myDeadAge = 0;
        this.myDeathEye = eyeHeight(crouch);
      } else if (!this.spectate(mp, cs.fire)) {
        this.deathCamera(dt, mp);
      }
      // Yerel adım sesleri
      if (alive && grounded && speed > 1.5) {
        this.myStepDist += speed * dt;
        if (this.myStepDist > (crouch > 0.5 ? 1.6 : 2.1)) { this.myStepDist = 0; if (crouch < 0.5) this.audio.footstep(null); }
      }
    }
    recoilOffset(w, spray, this.recoil);
    this.shakeT = Math.max(0, this.shakeT - dt);
    const shake = this.shakeT * 0.06;
    this.camera.rotation.order = "YXZ";
    this.camera.rotation.set(
      this.lookPitch + this.recoil.pitch + (Math.random() - 0.5) * shake,
      this.lookYaw - this.recoil.yaw + (Math.random() - 0.5) * shake,
      alive ? 0 : this.deathRoll(),
    );
    // Nişan alınca görüş daralır (yakınlaştırma)
    const fovTarget = ads && alive ? w.adsFov : BASE_FOV;
    this.fovNow += (fovTarget - this.fovNow) * Math.min(1, dt * 14);
    if (Math.abs(this.camera.fov - this.fovNow) > 0.01) {
      this.camera.fov = this.fovNow;
      this.camera.updateProjectionMatrix();
      this.effects.setScale(window.innerHeight * this.pixelRatio, this.fovNow);
      this.weatherView?.setScale(window.innerHeight * this.pixelRatio, this.fovNow);
    }
    // Nişan alınca bakış FOV oranında yavaşlar; ayrıca oyuncunun "nişan hassasiyeti" çarpanı
    this.controls.lookScale = Math.tan((this.fovNow * Math.PI) / 360) / Math.tan((BASE_FOV * Math.PI) / 360) * (ads ? settings.adsSens : 1)
      * (this.assist?.on ? ASSIST_FRICTION : 1);

    // 4) Diğer oyuncular
    const serverNow = room.clock.serverNow();
    this.losCheck = (this.losCheck + 1) % 6;
    let idx = 0;
    // Ekran dışındaki karakterlerin animasyonu daha seyrek güncellenir (görünmedikleri için fark edilmez)
    this.camera.updateMatrixWorld();
    this.projScreen.multiplyMatrices(this.camera.projectionMatrix, this.camera.matrixWorldInverse);
    this.frustum.setFromProjectionMatrix(this.projScreen);
    st.players.forEach((p: Player, sid: string) => {
      if (sid === this.mySid) return;
      const av = this.avatars.get(sid);
      if (!av) return;
      const x = predict.value(p, "x"), y = predict.value(p, "y"), z = predict.value(p, "z");
      const c = predict.value(p, "crouch");
      const prevX = av.root.position.x, prevZ = av.root.position.z;
      // Takım maçında forma takım renginde; takım arkadaşlarının adı yeşil.
      // Takımsız özel odada davetle gelen herkes arkadaş: adı yeşil.
      const teams = modeRules(st.mode).teams;
      av.setColor(teams ? (p.color & ~7) | teamShirt(p.team) : p.color);
      av.setWeapon(p.weapon);
      av.setFriend(teams ? this.isMate(p) : !!st.code);
      this.cullSphere.center.set(x, y + 0.9, z);
      av.offscreen = !this.frustum.intersectsSphere(this.cullSphere);
      av.update(dt, x, y, z, predict.value(p, "yaw"), predict.value(p, "pitch"), c, p.alive, serverNow < p.protUntil, this.time);
      // Adım sesi
      if (p.alive && p.grounded) {
        const dd = (this.stepDist.get(sid) ?? 0) + Math.hypot(x - prevX, z - prevZ);
        if (dd > 2.2 && dd < 10) { this.audio.footstep({ x, y, z }, this.camera.position); this.stepDist.set(sid, 0); }
        else this.stepDist.set(sid, dd > 10 ? 0 : dd);
      }
      // İsim etiketi: sadece görüş hattındaysa (duvar arkasından görünmesin)
      if ((idx++ % 6) === this.losCheck) av.showName(p.alive && this.canSee(x, y + 1.6, z));
      if (sid === this.specSid && !alive) av.root.visible = false;
    });

    // 5) Silah görünümü, efektler, ses dinleyicisi
    this.vm.camera.quaternion.copy(this.camera.quaternion);
    this.vm.update(dt, lookDX, lookDY, speed, grounded, ads, reloadK, crouch);
    this.syncProps();
    this.worldView?.props.update(dt);
    this.weatherView?.update(dt, this.camera.position);
    this.effects.update(dt);
    this.projView.update(dt);
    this.smokeView.update(dt, this.time, this.camera.position);
    this.drops.update(dt);
    this.pickView.update(this.time, (i) => st.pickups[i]?.active ?? false);
    forwardFromAngles(this.lookYaw, this.lookPitch, this.fwd);
    this.audio.setListener(this.camera.position, this.fwd);

    // 6) HUD
    this.updateHud(st, mp, me, w, ads, serverNow, alive, cs.scoreboard);
    this.hud.update(dt);

    this.render(alive);
  };

  /** Kameradan bir noktaya görüş hattı var mı? */
  private canSee(x: number, y: number, z: number): boolean {
    const c = this.camera.position;
    const dx = x - c.x, dy = y - c.y, dz = z - c.z;
    const d = Math.hypot(dx, dy, dz);
    if (d > 70) return false;
    if (d < 0.01) return true;
    if (smokeBlocks(this.smokeView.list, this.time, c.x, c.y, c.z, x, y, z)) return false;
    return !this.world.raycast(c.x, c.y, c.z, dx / d, dy / d, dz / d, d, this.ray);
  }

  private updateHud(st: MatchState, mp: Player | null, me: Reconciler<Player, any> | null, w: ReturnType<typeof weaponById>, ads: boolean, serverNow: number, alive: boolean, holdScore: boolean): void {
    const hud = this.hud;
    hud.setNet(this.room?.clock.rtt() ?? 0, this.fps);
    hud.setTimer(st.phaseEndsAt - serverNow);
    if (!mp || !me) return;
    hud.setHealth(mp.hp);
    hud.lowHealthPulse(mp.hp, this.time);
    const s = me.state;
    hud.setAmmo(curAmmo(s), curReserve(s), w.name[getLang()], s.reloadT > 0, w.melee === true);
    hud.setArmor(mp.armor);
    if (mp.armor > this.lastArmor && alive) { this.audio.pickup(); this.hud.announce(t("armorUp")); }
    this.lastArmor = mp.armor;
    const nextSlot = (s.slot + 1) % 3;
    const nextW = slotWeapon(nextSlot, s.primary);
    // Seçili bomba bittiyse elde kalan diğer türe kendiliğinden geç
    const bombs = [s.gren, s.smoke, s.flash];
    if (bombs[this.bombSel] <= 0) {
      for (let i = 1; i < 3; i++) { const k = (this.bombSel + i) % 3; if (bombs[k] > 0) { this.bombSel = k; break; } }
    }
    hud.setWeaponButtons(nextSlot === 0 ? shortWeaponName(nextW) : weaponName(nextW, getLang()), bombs, this.bombSel, t(`bomb${this.bombSel}` as "bomb0"), w.melee === true, s.knifeCd <= 0);
    hud.setScope(alive && this.vm.hasScope && this.vm.adsAmount > 0.85);
    const radarLeft = (mp.radarUntil - serverNow) / 1000;
    hud.setRadar(alive ? radarLeft : 0);
    if (radarLeft > 0 && !this.radarWasOn) { this.audio.pickup(); }
    this.radarWasOn = radarLeft > 0;
    hud.setProtected(alive && serverNow < mp.protUntil);

    // Nişangah açıklığı: gerçek dağılım açısı → piksel
    const spread = currentSpread(s, w);
    const halfH = window.innerHeight / 2;
    const gap = (Math.tan(spread) / Math.tan((this.camera.fov * Math.PI) / 360)) * halfH + 5;
    forwardFromAngles(this.lookYaw - this.recoil.yaw, this.lookPitch + this.recoil.pitch, this.fwd);
    const c = this.camera.position;
    let onEnemy = false;
    if (alive) {
      const wallT = this.world.raycast(c.x, c.y, c.z, this.fwd.x, this.fwd.y, this.fwd.z, 120, this.ray) ? this.ray.t : 120;
      let enemyT = this.rayRemotePlayers(c.x, c.y, c.z, this.fwd.x, this.fwd.y, this.fwd.z, wallT);
      if (enemyT >= 0 && smokeBlocks(this.smokeView.list, this.time, c.x, c.y, c.z, c.x + this.fwd.x * enemyT, c.y + this.fwd.y * enemyT, c.z + this.fwd.z * enemyT)) enemyT = -1;
      onEnemy = enemyT >= 0;
      this.aimOnEnemy = onEnemy && enemyT <= w.range;
      this.findAssistTarget(w.melee ? 3 : Math.min(w.range, 60), onEnemy);
    } else {
      this.aimOnEnemy = false;
      this.assist = null;
    }
    hud.setCrosshair(gap, ads || !alive || w.melee === true, onEnemy);

    // Skor
    let leader: Player | null = null;
    const rows: ScoreRow[] = [];
    st.players.forEach((p: Player, sid: string) => {
      if (!leader || p.kills > leader.kills) leader = p;
      rows.push({ name: p.name, kills: p.kills, deaths: p.deaths, me: sid === this.mySid, team: p.team });
    });
    const ld = leader as Player | null;
    const rules = modeRules(st.mode);
    if (rules.teams) {
      const mine = mp.team === TEAM_BLUE ? st.score1 : st.score2, theirs = mp.team === TEAM_BLUE ? st.score2 : st.score1;
      hud.setTeamScore(mine, theirs, mp.team, rules.rounds ? ROUNDS_TO_WIN : st.killLimit);
      // Takımlar ayrı: önce benim takımım
      rows.sort((a, b) => (a.team === mp.team ? 0 : 1) - (b.team === mp.team ? 0 : 1) || b.kills - a.kills || a.deaths - b.deaths);
    } else {
      hud.setScore(mp.kills, st.killLimit, ld?.name ?? "", ld?.kills ?? 0, ld === mp || (ld?.kills ?? 0) === mp.kills);
      rows.sort((a, b) => b.kills - a.kills || a.deaths - b.deaths);
    }
    // Silah Oyunu: yeni silah gelince duyuru
    if (st.mode === "gungame" && alive && mp.weapon !== this.lastModeWeapon) {
      if (this.lastModeWeapon >= 0) { this.hud.announce(t("newWeapon", { w: weaponName(mp.weapon, getLang()) })); this.audio.pickup(); }
      this.lastModeWeapon = mp.weapon;
    }
    const ended = st.phase === 1;
    this.trackMatch(st, mp, ended);
    const sbTitle = ended ? `${t("matchOver")} — ${winnerText(st.winner)}` : t("scoreboard");
    const secs = Math.max(0, Math.ceil((st.phaseEndsAt - serverNow) / 1000));
    // Özel odada yeni maçı oda sahibi başlatır (süre dolarsa kendiliğinden başlar)
    const priv = !!st.code;
    const host = this.isHost();
    const sbFooter = !ended ? "" : !priv ? t("nextMatch", { s: secs }) : host ? t("rematchHint", { s: secs }) : t("waitHost", { s: secs });
    // Maç sonunda bu maçta kazanılan XP de yazılır
    const xpLine = ended && this.matchRecorded && this.matchXp > 0 ? `${t("matchXp", { n: this.matchXp })} · ` : "";
    hud.setScoreboard(ended || holdScore, rows, sbTitle, xpLine + sbFooter);
    hud.setMedals(ended ? this.parseMedals(st.medals) : []);
    hud.setRematch(ended && host);
    document.body.classList.toggle("match-ended", ended);

    // Ölüm ekranı (bomba modunda raunt sonunu bekler; arkadaşı izlerken gizli)
    hud.setDeath(!alive && !ended && !this.specSid, this.deathBy, (mp.respawnAt - serverNow) / 1000, rules.rounds ? t("waitRound") : "");
    this.updateBomb(st, mp, alive, rules.rounds === true, serverNow);

    // Mini harita: son 2 sn içinde ateş eden düşmanlar; radar açıksa herkes
    const dots: MinimapDot[] = [];
    const radar = alive && radarLeft > 0;
    st.players.forEach((p: Player, sid: string) => {
      if (sid === this.mySid || !p.alive) return;
      if (this.isMate(p)) { dots.push({ x: p.x, z: p.z, kind: "mate" }); return; }
      const shot = this.lastSeenShot.get(sid);
      if (shot !== undefined && this.time - shot < 2) dots.push({ x: p.x, z: p.z, kind: "enemy" });
      else if (radar) dots.push({ x: p.x, z: p.z, kind: "radar" });
    });
    if (rules.rounds) {
      // Bomba noktaları; bomba: saldıranlar hep görür, savunanlar kurulunca
      (this.map.bombSites ?? []).forEach((s, i) => dots.push({ x: s.x, z: s.z, kind: i === 0 ? "siteA" : "siteB" }));
      if (st.bomb === BOMB_PLANTED || (mp.team === st.atk && (st.bomb === BOMB_DROPPED || (st.bomb === BOMB_CARRIED && st.carrier !== this.mySid)))) {
        dots.push({ x: st.bx, z: st.bz, kind: "bomb" });
      }
    }
    hud.drawMinimap(c.x, c.z, this.lookYaw, dots);
  }

  /** Bomba modu: kur/imha yapılabilir mi, ilerleme çubuğu, bomba görünümü. */
  private updateBomb(st: MatchState, mp: Player, alive: boolean, on: boolean, serverNow: number): void {
    if (!on) {
      this.canAct = 0;
      this.hud.setBomb({ on: false, label: "", can: 0, act: 0, actT: 0, carry: false, planted: false, spectating: "" });
      this.bombView.update(0, 0, 0, 0, 0, 0);
      return;
    }
    const c = this.camera.position;
    const atk = mp.team === st.atk;
    const live = st.phase === 0 && alive;
    const carry = live && st.bomb === BOMB_CARRIED && st.carrier === this.mySid;
    let can = 0;
    // Kendi konumumuz: tahmin edilen (kamera) konum, sunucununki biraz geriden gelir
    if (carry && st.rphase === RP_LIVE && siteAt(this.map, c.x, mp.y, c.z) >= 0) can = 1;
    if (live && !atk && st.bomb === BOMB_PLANTED && Math.hypot(c.x - st.bx, c.z - st.bz) < DEFUSE_RANGE) can = 2;
    this.canAct = can;
    // Sunucunun ilerlemesi ağ sıklığında gelir: çubuk yumuşakça izler
    this.actShown = mp.act === ACT_NONE ? 0 : this.actShown + (mp.actT - this.actShown) * 0.35;
    const name = this.specSid ? this.room?.state.players.get(this.specSid)?.name ?? "" : "";
    this.hud.setBomb({
      on: true,
      label: t(atk ? "roundLabelAtk" : "roundLabelDef", { n: st.round }),
      can, act: mp.act, actT: this.actShown, carry, planted: st.bomb === BOMB_PLANTED, spectating: alive ? "" : name,
    });
    this.bombView.update(this.frameDt, st.bomb, st.bx, st.by, st.bz, st.phaseEndsAt - serverNow);
  }

  /** Takım maçında benim takım arkadaşım mı? */
  private isMate(p: Player): boolean {
    const st = this.room?.state, mp = this.myPlayer;
    return !!st && !!mp && p !== mp && modeRules(st.mode).teams && p.team !== 0 && p.team === mp.team;
  }

  /**
   * Nişan yardımı hedefi: nişangaha ASSIST_CONE açısından yakın, görünen en yakın rakip
   * (gövde ortası). Yalnız dokunmatikte ve ayar açıksa.
   */
  private findAssistTarget(range: number, onEnemy: boolean): void {
    this.assist = null;
    const st = this.room?.state, pr = this.predict;
    if (!settings.aimAssist || !isTouchDevice || !st || !pr) return;
    const c = this.camera.position;
    const aimYaw = this.lookYaw - this.recoil.yaw, aimPitch = this.lookPitch + this.recoil.pitch;
    let best = ASSIST_CONE;
    st.players.forEach((p: Player, sid: string) => {
      if (sid === this.mySid || !p.alive || this.isMate(p)) return;
      const dx = pr.value(p, "x") - c.x, dz = pr.value(p, "z") - c.z;
      const dy = pr.value(p, "y") + 1.15 - pr.value(p, "crouch") * 0.35 - c.y;
      const dist = Math.hypot(dx, dy, dz);
      if (dist > range || dist < 0.5) return;
      const yaw = Math.atan2(-dx, -dz), pitch = Math.asin(dy / dist);
      const err = Math.hypot(wrapAngle(yaw - aimYaw), pitch - aimPitch);
      if (err >= best) return;
      // Duvar arkasındaki rakibe yardım yok
      if (this.world.raycast(c.x, c.y, c.z, dx / dist, dy / dist, dz / dist, dist, this.ray)) return;
      // Duman arkasındaki rakibe de yardım yok
      if (smokeBlocks(this.smokeView.list, this.time, c.x, c.y, c.z, c.x + dx, c.y + dy, c.z + dz)) return;
      best = err;
      this.assist = { yaw, pitch, on: onEnemy };
    });
  }

  /** Nişan yardımı: oyuncu bakarken/yürürken nişangah rakibe doğru hafifçe çekilir. */
  private applyAimAssist(dt: number, active: boolean): void {
    const a = this.assist;
    if (!a || !active) return;
    const k = Math.min(1, ASSIST_PULL * dt);
    this.lookYaw = wrapAngle(this.lookYaw + wrapAngle(a.yaw + this.recoil.yaw - this.lookYaw) * k);
    this.lookPitch = Math.max(-PITCH_LIMIT, Math.min(PITCH_LIMIT, this.lookPitch + (a.pitch - this.recoil.pitch - this.lookPitch) * k));
  }

  /** Sunucunun JSON olarak gönderdiği madalya listesi (son çözüm önbellekte). */
  /**
   * İlerleme olayını kaydeder ve ekranda gösterir: XP, biten görev, seviye atlama,
   * açılan kaplama. Duyurular art arda gelirse birbirini ezmesin diye sıraya konur.
   */
  private gainXp(e: ProgressEvent): void {
    const r = record(e);
    this.matchXp += r.xp;
    if (r.xp > 0) {
      // Etiket: en dikkat çekici neden (kafadan > bıçak > ... > öldürme)
      const main = r.parts.find(([k]) => k !== "kill" && !k.startsWith("mission_"))?.[0] ?? r.parts[0][0];
      this.hud.xp(r.xp, t(`xp_${main}` as I18nKey));
    }
    const later: string[] = [];
    for (const id of r.missions) later.push(t("missionDone", { m: missionText(id) }));
    if (r.levelUp) later.push(t("levelUp", { n: r.levelUp }));
    for (const c of r.camos) later.push(t("camoUnlocked", { c: t(`camo_${CAMOS[c].key}` as I18nKey) }));
    later.forEach((text, i) => setTimeout(() => { this.hud.announce(text); this.audio.pickup(); }, 1900 * (i + 1)));
  }

  /**
   * Maç sonu: maçın en az bir dakikasını oynadıysam "maç oynandı" (+ kazandıysam, madalya
   * aldıysam) XP'si. Madalyalar aynı anda gelmeyebilir: bitişten 1 sn sonra işlenir.
   */
  private trackMatch(st: MatchState, mp: Player, ended: boolean): void {
    if (!ended) {
      if (this.matchStartT < 0 || this.matchRecorded) { this.matchStartT = this.time; this.matchXp = 0; }
      this.matchRecorded = false;
      this.matchEndT = -1;
      return;
    }
    if (this.matchRecorded) return;
    if (this.matchEndT < 0) this.matchEndT = this.time;
    if (this.time - this.matchEndT < 1) return;
    this.matchRecorded = true;
    if (this.matchStartT < 0 || this.matchEndT - this.matchStartT < 60) return;
    const won = modeRules(st.mode).teams ? st.winner === `team:${mp.team}` : st.winner === mp.name;
    const medals = this.parseMedals(st.medals).filter((md) => md.sid === this.mySid).length;
    this.gainXp({ t: "match", won, medals });
  }

  private medalCache: { raw: string; list: Medal[] } = { raw: "", list: [] };
  private parseMedals(raw: string): Medal[] {
    if (raw === this.medalCache.raw) return this.medalCache.list;
    let list: Medal[] = [];
    try { list = raw ? (JSON.parse(raw) as Medal[]) : []; } catch { /* bozuk veri: madalya gösterme */ }
    this.medalCache = { raw, list };
    return list;
  }

  private render(showViewModel = true): void {
    const r = this.renderer;
    r.clear();
    r.render(this.scene, this.camera);
    if (showViewModel && this.me) {
      r.clearDepth();
      r.render(this.vm.scene, this.vm.camera);
    }
  }

  /** FPS ölçümü + otomatik kalitede dinamik çözünürlük. */
  private measureFps(dt: number, now: number): void {
    this.fpsAcc += dt;
    this.fpsFrames++;
    if (this.fpsAcc < 1) return;
    this.fps = this.fpsFrames / this.fpsAcc;
    this.fpsAcc = 0;
    this.fpsFrames = 0;
    // Kalite veya keskinlik elle seçildiyse çözünürlüğe dokunma
    if (settings.quality !== "auto" || settings.sharp >= 50) return;
    const maxPR = Math.min(window.devicePixelRatio || 1, this.quality.pixelRatio);
    // Hedef: seçilen FPS ile ekranın hızından küçüğü (60 Hz ekranda 120 seçilse de hedef 60)
    const target = Math.min(settings.fps || 120, screenHz() || 60);
    if (this.fps < target * 0.75 && this.pixelRatio > 0.6) {
      this.pixelRatio = Math.max(0.6, this.pixelRatio - 0.15);
      this.prBlockUntil = now + 10000;
      this.goodSeconds = 0;
      this.resize();
    } else if (this.fps > target * 0.95 && this.pixelRatio < maxPR && now > this.prBlockUntil) {
      if (++this.goodSeconds >= 3) {
        this.pixelRatio = Math.min(maxPR, this.pixelRatio + 0.1);
        this.goodSeconds = 0;
        this.resize();
      }
    } else {
      this.goodSeconds = 0;
    }
  }
}
