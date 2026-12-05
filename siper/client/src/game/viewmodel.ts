/**
 * BİRİNCİ ŞAHIS SİLAH GÖRÜNÜMÜ (viewmodel)
 *
 * Silah ve kollar ayrı bir sahnede, ayrı kamerayla çizilir; böylece duvara
 * yaklaşınca silah duvarın içine girmez ve görüş açısı (FOV) değişse de
 * silah aynı boyutta kalır.
 *
 * Silahlar: taarruz tüfeği, tabanca, hafif makineli, pompalı, keskin nişancı,
 * bıçak. Modeller guns/ klasöründe kodla çizilir (orijinal tasarım, marka/model
 * kopyası değil); burada eldivenli eller ve kollarla birleştirilir.
 *
 * Hareketler (hepsi sadece görsel, oyun mantığını etkilemez):
 * - sway / bob / ADS / geri tepme / şarjör değiştirme
 * - çekme: silah değişince yeni silah aşağıdan gelir
 * - bıçak: savurma (ateş), gösteri animasyonu (şarjör düğmesi), fırlatma
 * - el bombası atma: sol kol öne savrulur
 */
import * as THREE from "three";
import { mergeStatic } from "./merge.ts";
import type { GunMats } from "./guns/kit.ts";
import { sharedGunMats } from "./guns/world.ts";
import { MODELS, buildModel } from "./guns/models.ts";
import { applyCamo } from "./guns/camo.ts";
import { forearm, gripHand, pistolSupport, supportHand } from "./guns/hands.ts";

/** Namlu ağzı ateşi dokusu (tuvalde üretilir: yıldız biçimli parlama). */
function flashTexture(): THREE.Texture {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d")!;
  const grd = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  grd.addColorStop(0, "rgba(255,250,220,1)");
  grd.addColorStop(0.2, "rgba(255,210,120,0.95)");
  grd.addColorStop(0.5, "rgba(255,140,40,0.4)");
  grd.addColorStop(1, "rgba(255,100,0,0)");
  g.fillStyle = grd;
  g.fillRect(0, 0, 128, 128);
  g.globalCompositeOperation = "lighter";
  g.translate(64, 64);
  for (let i = 0; i < 6; i++) {
    g.rotate(Math.PI / 3);
    const l = g.createLinearGradient(0, 0, 60, 0);
    l.addColorStop(0, "rgba(255,230,160,0.9)");
    l.addColorStop(1, "rgba(255,150,40,0)");
    g.fillStyle = l;
    g.beginPath();
    g.moveTo(0, -5); g.lineTo(62, 0); g.lineTo(0, 5);
    g.fill();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/** Bir silah modelinin görünüm bilgileri (model + eller + tutuş konumları). */
interface GunView {
  root: THREE.Group;
  /** Namlu ucu (ateş ve iz mermisi başlangıcı). Bıçakta bıçak ucu. */
  muzzle: THREE.Object3D;
  /** Şarjör (değiştirirken hareket eder). */
  mag: THREE.Group | null;
  /** Atışta geri giden parça (tabanca kızağı, pompa kolu, sürgü; bıçakta el + bıçak). */
  slide: THREE.Object3D | null;
  /** Kalçadan ve nişanlı tutuş konumu (kameraya göre). */
  hip: THREE.Vector3;
  ads: THREE.Vector3;
  kind: "long" | "pistol" | "knife";
  /** Nişan alınca dürbün görüntüsü (silah gizlenir). */
  scope: boolean;
  /** Atış sonrası pompa/sürgü hareketi (pompalı, keskin nişancı). */
  cycle: boolean;
  /** Kalçadan tutarken silahın yana dönüklüğü (sağ yüzü görünsün) ve yatıklığı (rad). */
  yaw: number;
  roll: number;
}

type AddFn = (geo: THREE.BufferGeometry, mat: THREE.Material, x: number, y: number, z: number, parent?: THREE.Object3D) => THREE.Mesh;

function adder(root: THREE.Object3D): AddFn {
  return (geo, mat, x, y, z, parent = root) => {
    const m = new THREE.Mesh(geo, mat);
    m.position.set(x, y, z);
    parent.add(m);
    return m;
  };
}

/**
 * Her silah için elin yeri: kabza (sağ el) ve destek (sol el).
 * grip: [kabza üstünün merkezi (x,y,z), kabzanın geriye eğimi (rad), genişlik, derinlik]
 * support: [el koruyucu merkezi, yarım genişlik] (null: tek el / tabancada iki el kabzada)
 * hip / adsZ: kameraya göre tutuş konumu.
 */
interface HandSetup {
  grip: [THREE.Vector3, number, number, number];
  support: [THREE.Vector3, number] | null;
  hip: THREE.Vector3;
  adsZ: number;
  kind: GunView["kind"];
  scope?: boolean;
  cycle?: boolean;
  yaw?: number;
  roll?: number;
}
const V = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
const SETUP: Record<number, HandSetup> = {
  0: { grip: [V(0, -0.036, 0.086), -0.31, 0.03, 0.036], support: [V(0, 0, -0.3), 0.023], hip: V(0.12, -0.105, -0.28), adsZ: -0.2, kind: "long" },
  2: { grip: [V(0, -0.036, 0.059), -0.25, 0.037, 0.032], support: [V(0, 0, -0.19), 0.021], hip: V(0.115, -0.1, -0.26), adsZ: -0.19, kind: "long" },
  3: { grip: [V(0, -0.04, 0.142), -0.38, 0.042, 0.044], support: [V(0, -0.006, 0), 0.026], hip: V(0.125, -0.1, -0.28), adsZ: -0.27, kind: "long", cycle: true },
  4: { grip: [V(0, -0.05, 0.132), -0.28, 0.05, 0.044], support: [V(0, -0.022, -0.3), 0.026], hip: V(0.13, -0.13, -0.48), adsZ: -0.2, kind: "long", scope: true, cycle: true },
  1: { grip: [V(0, -0.02, 0.024), -0.2, 0.03, 0.046], support: null, hip: V(0.07, -0.082, -0.26), adsZ: -0.3, kind: "pistol" },
  5: { grip: [V(0, 0, -0.03), 0, 0.025, 0.03], support: null, hip: V(0.12, -0.105, -0.26), adsZ: -0.32, kind: "knife" },
};

/** Elin bilek noktası (el modelinin yerel düzeninde) → kolun başladığı yer. */
const WRIST_GRIP = (gw: number, gd: number) => V(gw / 2 + 0.006, -0.078, gd / 2 + 0.018);

/** Modeli kurar, elleri ve kolları yerleştirir, hareketsiz parçaları birleştirir. */
function buildGun(id: number, m: GunMats, camo: number): GunView {
  const model = buildModel(id, m);
  // Kaplama elleri eklemeden önce: yalnız silahın boyalı parçalarına
  applyCamo(model.root, m, camo);
  const st = SETUP[id] ?? SETUP[0];
  const root = model.root;
  const [gp, tilt, gw, gd] = st.grip;
  // Sağ el: kabzada (bıçakta sap yatay olduğu için el yan yatırılır)
  const hand = gripHand(m, gw, gd, { trigger: st.kind !== "knife" });
  const handParent = st.kind === "knife" && model.slide ? model.slide : root;
  hand.position.copy(gp);
  if (st.kind === "knife") hand.rotation.set(-Math.PI / 2, 0, 0);
  else hand.rotation.set(tilt, 0, 0);
  handParent.add(hand);
  hand.updateMatrix();
  const wrist = WRIST_GRIP(gw, gd).applyMatrix4(hand.matrix);
  forearm(m, handParent, wrist, st.kind === "knife" ? V(0.07, -0.21, 0.4) : V(0.12, -0.27, 0.4));
  if (st.kind === "pistol") {
    // Tabanca: sol el sağ eli sarar, kol sol alttan gelir
    const sup = pistolSupport(m, gw, gd);
    sup.position.copy(gp);
    sup.rotation.set(tilt, 0, 0);
    root.add(sup);
    sup.updateMatrix();
    forearm(m, root, V(-gw / 2 - 0.022, -0.085, gd / 2 + 0.01).applyMatrix4(sup.matrix), V(-0.2, -0.26, 0.36));
  }
  if (st.support) {
    // Sol el: el koruyucuyu alttan tutar (pompalıda pompa koluyla birlikte kayar)
    const [sp, r] = st.support;
    const parent = id === 3 && model.slide ? model.slide : root;
    const sh = supportHand(m, r);
    sh.position.copy(sp);
    parent.add(sh);
    forearm(m, parent, V(sp.x - r * 0.4, sp.y - r - 0.024, sp.z + 0.05), V(sp.x - 0.24, sp.y - 0.26, sp.z + 0.34));
  }
  mergeStatic(root, new Set([model.mag, model.slide, model.muzzle].filter((o): o is THREE.Object3D => !!o)));
  return {
    root, muzzle: model.muzzle, mag: model.mag, slide: model.slide, kind: st.kind,
    scope: !!st.scope, cycle: !!st.cycle, yaw: st.yaw ?? 0.1, roll: st.roll ?? 0.03,
    hip: st.hip.clone(), ads: st.kind === "knife" ? st.hip.clone() : V(0, -model.sightY, st.adsZ),
  };
}

export class ViewModel {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(42, 1, 0.01, 10);
  /** Kamera önündeki taşıyıcı: tüm hareketler bunun üzerinde. */
  private rig = new THREE.Group();
  private mats = sharedGunMats();
  private models = new Map<number, GunView>();
  private gun!: GunView;
  private weaponId = -1;
  /** Silah kaplaması (0 = standart). */
  private camo = 0;
  private flash: THREE.Mesh;
  private flashLight: THREE.PointLight;
  /** El bombası atarken görünen sol el + bomba. */
  private throwHand = new THREE.Group();

  // Hareket durumları
  private swayX = 0;
  private swayY = 0;
  private bobT = 0;
  private bobAmt = 0;
  private adsK = 0;
  private kick = 0;
  private kickRot = 0;
  private kickSide = 0;
  private flashT = 0;
  private landK = 0;
  /** Çekme animasyonu (1 → 0). */
  private drawK = 0;
  /** Bıçak savurma (1 → 0) ve yönü. */
  private slashK = 0;
  private slashDir = 1;
  /**
   * Bıçak kombosu: art arda vuruşlarda sağdan sola kesik → soldan sağa kesik →
   * ileri saplama. Ara verilirse (KNIFE_COMBO_GAP) baştan başlar.
   */
  private comboStep = 0;
  private lastSlash = -10;
  private clock = 0;
  /** Bu savurmanın türü: 0 kesik, 1 saplama. */
  private slashKind = 0;
  /** Bıçak isabet sarsıntısı (1 → 0): rakibe değince el geri teper. */
  private knifeHitK = 0;
  /** Bıçak gösterisi (0 → 1, süre boyunca ilerler) ve türü (sırayla değişir). */
  private inspectK = -1;
  private inspectKind = 0;
  /** Bıçak fırlatma (1 → 0): bıçak omuz üstünden atılır, yenisi aşağıdan gelir. */
  private knifeThrowK = 0;
  /** Fırlatma (1 → 0). */
  private throwK = 0;
  /** Pompa/sürgü (1 → 0, atıştan biraz sonra başlar). */
  private cycleK = 0;
  private cycleDelay = 0;
  private slideK = 0;

  constructor() {
    this.scene.add(this.camera);
    this.camera.add(this.rig);

    const key = new THREE.DirectionalLight(0xfff0d8, 2.2);
    key.position.set(0.5, 1, 0.3);
    const fill = new THREE.HemisphereLight(0xcfe0ff, 0x4a4238, 1.1);
    this.scene.add(key, fill);

    // Namlu ağzı ateşi (namlu ucuna taşınır)
    const fmat = new THREE.MeshBasicMaterial({ map: flashTexture(), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide });
    this.flash = new THREE.Mesh(new THREE.PlaneGeometry(0.16, 0.16), fmat);
    this.flash.visible = false;
    const side = this.flash.clone();
    side.rotation.y = Math.PI / 2;
    side.scale.set(1.6, 0.6, 1);
    this.flash.add(side);
    this.flashLight = new THREE.PointLight(0xffb060, 0, 1.2, 2);

    // Atış eli: eldiven + yeşil bomba
    const m = this.mats;
    const add = adder(this.throwHand);
    const fist = gripHand(m, 0.03, 0.03, { trigger: false });
    fist.rotation.set(-0.4, 0, Math.PI);
    fist.position.set(0, 0.0, 0.0);
    this.throwHand.add(fist);
    add(new THREE.SphereGeometry(0.032, 12, 10), new THREE.MeshStandardMaterial({ color: 0x3d4a2c, roughness: 0.7 }), -0.012, 0.045, -0.02);
    forearm(m, this.throwHand, new THREE.Vector3(-0.005, -0.075, 0.02), new THREE.Vector3(-0.03, -0.32, 0.12));
    this.throwHand.visible = false;
    this.camera.add(this.throwHand);

    this.setWeapon(0, true);
  }

  /** Elde tutulan silahı değiştirir. `instant`: çekme animasyonu olmadan. */
  setWeapon(id: number, instant = false): void {
    if (id === this.weaponId) return;
    // Önbellek anahtarı: silah + kaplama
    const key = id * 8 + this.camo;
    let view = this.models.get(key);
    if (!view) {
      view = buildGun(id, this.mats, this.camo);
      this.models.set(key, view);
    }
    if (this.gun) this.rig.remove(this.gun.root);
    this.gun = view;
    this.rig.add(view.root);
    // Işık silahın içinde değil kamerada durur: dürbünde silah gizlenince ışık sayısı
    // değişmez (değişirse tüm shader'lar yeniden derlenir ve oyun takılır)
    view.muzzle.add(this.flash);
    if (!this.flashLight.parent) this.camera.add(this.flashLight);
    this.weaponId = id;
    this.drawK = instant ? 0 : 1;
    this.inspectK = -1;
    this.slashK = 0;
    this.knifeThrowK = 0;
    this.comboStep = 0;
    this.cycleK = 0;
  }

  /** Kaplamayı değiştirir (maça girerken bir kez); elindeki silah yeniden kurulur. */
  setCamo(camo: number): void {
    if (camo === this.camo) return;
    this.camo = camo;
    const id = this.weaponId;
    this.weaponId = -1;
    if (id >= 0) this.setWeapon(id, true);
  }

  /**
   * Tüm silah modellerini şimdiden kur ve derlemeye hazırla (ilk silah değiştirmede
   * takılma olmasın). Modeller geçici olarak sahneye eklenir; dönen fonksiyon geri alır.
   */
  stageAllForPrewarm(): () => void {
    const added: THREE.Object3D[] = [];
    for (const id of Object.keys(MODELS).map(Number)) {
      const key = id * 8 + this.camo;
      let view = this.models.get(key);
      if (!view) { view = buildGun(id, this.mats, this.camo); this.models.set(key, view); }
      if (view !== this.gun) { this.rig.add(view.root); added.push(view.root); }
    }
    const hand = this.throwHand.visible;
    this.throwHand.visible = true;
    return () => {
      for (const o of added) this.rig.remove(o);
      this.throwHand.visible = hand;
    };
  }

  /** Nişan alınca dürbün mü açılıyor (keskin nişancı)? */
  get hasScope(): boolean {
    return this.gun.scope;
  }

  /** Nişan geçişinin ne kadarı tamamlandı (0..1). */
  get adsAmount(): number {
    return this.adsK;
  }

  resize(aspect: number): void {
    this.camera.aspect = aspect;
    this.camera.updateProjectionMatrix();
  }

  /** Atış: geri tepme ve namlu ağzı ateşi; bıçakta savurma. */
  fire(kick: number): void {
    if (this.gun.kind === "knife") {
      // Kombo: hızlı art arda vuruşlarda üçüncü vuruş ileri saplama
      this.comboStep = this.clock - this.lastSlash < KNIFE_COMBO_GAP ? (this.comboStep + 1) % 3 : 0;
      this.lastSlash = this.clock;
      this.slashKind = this.comboStep === 2 ? 1 : 0;
      this.slashDir = this.comboStep === 1 ? -1 : 1;
      this.slashK = 1;
      this.inspectK = -1;
      return;
    }
    this.kick = Math.min(this.kick + 0.022 * kick, 0.05);
    this.kickRot = Math.min(this.kickRot + 0.06 * kick, 0.2);
    this.kickSide = (Math.random() - 0.5) * 0.03 * kick;
    this.flashT = 0.05;
    this.flash.rotation.z = Math.random() * Math.PI;
    const sc = 0.8 + Math.random() * 0.5;
    this.flash.scale.set(sc, sc, sc);
    if (this.gun.kind === "pistol") this.slideK = 1;
    if (this.gun.cycle) { this.cycleDelay = 0.18; }
  }

  /** Bıçak gösterisi (bıçaktayken şarjör düğmesi): bıçağı elde çevirir. */
  inspect(): void {
    if (this.gun.kind === "knife" && this.inspectK < 0 && this.drawK <= 0 && this.knifeThrowK <= 0) {
      this.inspectK = 0;
      this.inspectKind = (this.inspectKind + 1) % 3;
    }
  }

  /** Bıçak rakibe değdi: el kısa bir an geri teper (vuruş hissi). */
  knifeHit(): void {
    if (this.gun.kind === "knife") this.knifeHitK = 1;
  }

  /** Fırlatma animasyonu: el bombasında boş el, bıçakta elindeki bıçak atılır. */
  throwAnim(knife = false): void {
    this.inspectK = -1;
    if (knife && this.gun.kind === "knife") { this.knifeThrowK = 1; return; }
    this.throwK = 1;
  }

  land(): void {
    this.landK = 1;
  }

  /** Namlu ucunun viewmodel sahnesindeki konumu (iz mermisi başlangıcı için). */
  muzzleWorld(out: THREE.Vector3): THREE.Vector3 {
    return this.gun.muzzle.getWorldPosition(out);
  }

  /**
   * Her kare.
   * @param lookDX/lookDY bu karedeki bakış değişimi (rad) → sway
   * @param speed yatay hız (m/sn) → bob
   * @param ads nişan alıyor mu
   * @param reloadK şarjör değiştirme ilerlemesi (0 = yok, 0..1)
   */
  update(dt: number, lookDX: number, lookDY: number, speed: number, grounded: boolean, ads: boolean, reloadK: number, crouch: number): void {
    const g = this.gun;
    const k = Math.min(1, dt * 12);
    const swayScale = ads ? 0.15 : 1;
    this.swayX += (-lookDX * 0.9 * swayScale - this.swayX) * k;
    this.swayY += (lookDY * 0.9 * swayScale - this.swayY) * k;
    this.swayX = THREE.MathUtils.clamp(this.swayX, -0.05, 0.05);
    this.swayY = THREE.MathUtils.clamp(this.swayY, -0.05, 0.05);

    const target = grounded ? Math.min(1, speed / 5.6) : 0;
    this.bobAmt += (target - this.bobAmt) * Math.min(1, dt * 8);
    this.bobT += dt * (6 + speed * 0.9);
    const bobS = ads ? 0.18 : 1;
    const bx = Math.sin(this.bobT) * 0.012 * this.bobAmt * bobS;
    const by = -Math.abs(Math.cos(this.bobT)) * 0.012 * this.bobAmt * bobS;

    const adsTarget = ads && reloadK <= 0 && g.kind !== "knife" && this.drawK <= 0 ? 1 : 0;
    this.adsK += (adsTarget - this.adsK) * Math.min(1, dt * 14);
    const a = this.adsK;

    this.kick += (0 - this.kick) * Math.min(1, dt * 16);
    this.kickRot += (0 - this.kickRot) * Math.min(1, dt * 12);
    this.kickSide += (0 - this.kickSide) * Math.min(1, dt * 10);
    this.landK += (0 - this.landK) * Math.min(1, dt * 7);
    this.drawK = Math.max(0, this.drawK - dt / 0.4);
    this.clock += dt;
    this.slashK = Math.max(0, this.slashK - dt / (this.slashKind === 1 ? 0.42 : 0.34));
    this.knifeHitK = Math.max(0, this.knifeHitK - dt / 0.18);
    this.knifeThrowK = Math.max(0, this.knifeThrowK - dt / 0.85);
    this.throwK = Math.max(0, this.throwK - dt / 0.55);
    this.slideK = Math.max(0, this.slideK - dt / 0.08);
    if (this.cycleDelay > 0) {
      this.cycleDelay -= dt;
      if (this.cycleDelay <= 0) this.cycleK = 1;
    }
    this.cycleK = Math.max(0, this.cycleK - dt / 0.45);
    if (this.inspectK >= 0) {
      this.inspectK += dt / (this.inspectKind === 1 ? 1.5 : 1.4);
      if (this.inspectK >= 1) this.inspectK = -1;
    }

    // Şarjör değiştirme: silah aşağı ve yana yatar, şarjör çıkıp girer
    const r = reloadK > 0 ? Math.sin(Math.min(1, reloadK) * Math.PI) : 0;
    const magOut = reloadK > 0 ? Math.max(0, Math.sin(Math.min(1, reloadK * 1.15) * Math.PI)) : 0;
    // Çekme: aşağıdan dönerek gelir (yumuşak bitiş)
    const d = this.drawK * this.drawK;
    // Fırlatma: silah aşağı iner, el öne savrulur
    const th = Math.sin(this.throwK * Math.PI);

    const pos = this.rig.position;
    pos.lerpVectors(g.hip, g.ads, a);
    pos.x += bx + this.swayX * (1 - a * 0.8);
    pos.y += by + this.swayY * (1 - a * 0.8) - r * 0.06 - this.landK * 0.025 - crouch * 0.01 * (1 - a) - d * 0.25 - th * 0.12;
    pos.z += this.kick * (1 - a * 0.5);
    this.rig.rotation.set(
      this.kickRot * (1 - a * 0.6) + r * 0.35 + this.swayY * 2 - d * 0.9,
      this.swayX * 2 + this.kickSide + g.yaw * (1 - a),
      r * 0.6 + bx * 2 + (1 - a) * g.roll + d * 0.4,
    );

    // Bıçak: savurma (çapraz kesik) ve gösteri (elde çevirme)
    if (g.kind === "knife" && g.slide) this.animateKnife(g.slide, d);
    if (g.kind === "pistol" && g.slide) g.slide.position.z = this.slideK * 0.035;
    if (g.cycle && g.slide && g.kind === "long") {
      const c = Math.sin(this.cycleK * Math.PI);
      if (g.scope) g.slide.position.z = 0.07 + c * 0.06; // sürgü geri
      else g.slide.position.z = -0.27 + c * 0.08;        // pompa geri
    }
    if (g.mag) {
      const base = g.mag.userData.baseY ?? (g.mag.userData.baseY = g.mag.position.y);
      g.mag.position.y = base - magOut * 0.22;
      g.mag.visible = magOut < 0.95;
    }

    // Fırlatma eli
    this.throwHand.visible = this.throwK > 0;
    if (this.throwK > 0) {
      const t = 1 - this.throwK;
      // Geriye kurulma → öne savurma
      const wind = t < 0.35 ? t / 0.35 : 1 - (t - 0.35) / 0.65;
      this.throwHand.position.set(-0.12 + t * 0.06, -0.12 + wind * 0.1, -0.3 - (t > 0.35 ? (t - 0.35) * 0.5 : -wind * 0.05));
      this.throwHand.rotation.set(-wind * 0.8, 0, 0.3);
      this.throwHand.children[1].visible = t < 0.5; // bomba elden çıktı
    }

    // Dürbün: tam nişanda silah görünmez (ekranda dürbün görüntüsü var)
    this.rig.visible = !(g.scope && a > 0.85);

    this.flashT -= dt;
    const fOn = this.flashT > 0 && this.rig.visible;
    this.flash.visible = fOn;
    this.flashLight.intensity = fOn ? 6 : 0;
    if (fOn) {
      g.muzzle.getWorldPosition(this.lightPos);
      this.flashLight.position.copy(this.camera.worldToLocal(this.lightPos));
    }
  }

  private lightPos = new THREE.Vector3();

  /**
   * Bıçak animasyonları (öncelik sırasıyla): fırlatma, savurma/saplama, gösteri,
   * çekme sırasında elde çevirme, boşta hafif nefes salınımı.
   * @param draw çekme ilerlemesi (1 → 0, karesi alınmış)
   */
  private animateKnife(knife: THREE.Object3D, draw: number): void {
    const blade = knife.userData.blade as THREE.Group;
    const P = knife.position, Rt = knife.rotation;
    // Dinlenme duruşu + nefes (çok hafif)
    const br = Math.sin(this.clock * 1.6);
    P.set(0, br * 0.002, 0);
    Rt.set(0.35 + br * 0.015, 0, 0.2);
    blade.rotation.set(0, 0, 0);
    blade.visible = true;

    if (this.knifeThrowK > 0) {
      // Fırlatma: geriye kurulma (omuz üstü) → öne savurma, bıçak elden çıkar;
      // ardından yeni bıçak aşağıdan gelir
      const t = 1 - this.knifeThrowK;
      if (t < 0.22) {
        const w = easeOut(t / 0.22);
        P.set(0.03 * w, 0.09 * w, 0.06 * w);
        Rt.set(0.35 + 1.3 * w, 0.2 * w, 0.2 - 0.3 * w);
      } else if (t < 0.4) {
        const f = easeIn((t - 0.22) / 0.18);
        P.set(0.03 - 0.06 * f, 0.09 - 0.07 * f, 0.06 - 0.22 * f);
        Rt.set(1.65 - 2.2 * f, 0.2, -0.1);
        blade.visible = f < 0.6; // bıçak elden çıktı
      } else {
        // Boş el aşağı iner, yeni bıçak yukarı gelir
        const r = (t - 0.4) / 0.6;
        const down = r < 0.4 ? easeIn(r / 0.4) : 1 - easeOut((r - 0.4) / 0.6);
        P.set(-0.03 * (1 - r), -0.3 * down, -0.16 * (1 - r));
        Rt.set(-0.55 * (1 - r) + 0.35 * r - 0.6 * down, 0, 0.2);
        blade.visible = r >= 0.4;
      }
    } else if (this.slashK > 0) {
      const t = 1 - this.slashK;
      if (this.slashKind === 1) {
        // Saplama: kısa geri çekme → hızlı ileri itme → geri dönüş
        const back = t < 0.2 ? easeOut(t / 0.2) : 0;
        const thrust = t < 0.2 ? 0 : t < 0.45 ? easeOut((t - 0.2) / 0.25) : 1 - easeInOut((t - 0.45) / 0.55);
        P.set(-0.04 * thrust, 0.02 * thrust - 0.01 * back, 0.05 * back - 0.2 * thrust);
        Rt.set(0.35 - 0.5 * thrust + 0.2 * back, 0.15 * thrust, 0.2 - 1.5 * thrust);
      } else {
        // Kesik: hazırlık (karşı yöne kurulma) → hızlı çapraz kesik → takip ve dönüş
        const dir = this.slashDir;
        let u: number; // -1 kurulma ... +1 kesik sonu
        if (t < 0.18) u = -easeOut(t / 0.18) * 0.6;
        else if (t < 0.42) u = -0.6 + 1.6 * easeIn((t - 0.18) / 0.24);
        else u = 1 - easeInOut((t - 0.42) / 0.58);
        const arc = Math.sin(Math.min(1, Math.max(0, (u + 0.6) / 1.6)) * Math.PI); // kesiğin ortasında en önde
        P.set(-u * 0.11 * dir, u * 0.04 - arc * 0.01, -arc * 0.11);
        Rt.set(0.35 - arc * 0.7 + u * 0.15, u * 0.7 * dir, 0.2 + u * 1.25 * dir);
      }
    } else if (this.inspectK >= 0) {
      const t = this.inspectK;
      const up = easeInOut(Math.min(1, t / 0.2)) * (1 - easeInOut(Math.max(0, (t - 0.82) / 0.18)));
      if (this.inspectKind === 0) {
        // Elde çevirme: el ortaya kalkar, bıçak iki tur döner
        P.set(-0.07 * up, 0.05 * up, -0.02 * up);
        Rt.set(0.35 + 0.25 * up, -0.5 * up, 0.2 - 0.9 * up);
        const spin = t < 0.15 ? 0 : t > 0.85 ? 1 : (t - 0.15) / 0.7;
        blade.rotation.z = (1 - Math.cos(spin * Math.PI)) * Math.PI * 2;
      } else if (this.inspectKind === 1) {
        // Havaya atıp yakalama: bıçak yukarı uçar, takla atar, ele düşer
        P.set(-0.05 * up, 0.03 * up, 0);
        Rt.set(0.35 + 0.1 * up, -0.2 * up, 0.2 - 0.3 * up);
        if (t > 0.25 && t < 0.75) {
          const f = (t - 0.25) / 0.5;
          blade.position.set(0, 0.16 * 4 * f * (1 - f), 0); // parabol
          blade.rotation.x = -f * Math.PI * 2;               // tam takla
        } else blade.position.set(0, 0, 0);
        // Yakalarken el hafifçe aşağı iner
        if (t > 0.72 && t < 0.85) P.y -= Math.sin(((t - 0.72) / 0.13) * Math.PI) * 0.02;
      } else {
        // Ağzı inceleme: bıçağı yüze yaklaştırır, bileği çevirip iki yüzünü gösterir
        const turn = t < 0.25 ? 0 : t > 0.8 ? 1 : (t - 0.25) / 0.55;
        P.set(-0.09 * up, 0.06 * up, 0.04 * up);
        Rt.set(0.35 + 0.1 * up, -1.1 * up + Math.sin(turn * Math.PI * 2) * 0.5 * up, 0.2 + 1.2 * up);
        blade.rotation.z = Math.sin(turn * Math.PI) * Math.PI * up;
      }
      blade.position.y = this.inspectKind === 1 ? blade.position.y : 0;
    } else if (draw > 0) {
      // Çekme: bıçak ters tutuştan elde bir tur dönerek gelir
      blade.rotation.x = draw * Math.PI * 2;
    }
    if (this.inspectK < 0 || this.inspectKind !== 1) blade.position.set(0, 0, 0);
    // İsabet: el kısa geri teper
    if (this.knifeHitK > 0) {
      const h = Math.sin(this.knifeHitK * Math.PI);
      P.z += h * 0.025;
      Rt.x += h * 0.12;
    }
  }
}

/** Bıçak kombosunda vuruşlar arası en fazla süre (sn). */
const KNIFE_COMBO_GAP = 0.75;

const easeIn = (x: number) => x * x;
const easeOut = (x: number) => 1 - (1 - x) * (1 - x);
const easeInOut = (x: number) => (x < 0.5 ? 2 * x * x : 1 - 2 * (1 - x) * (1 - x));
