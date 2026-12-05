/**
 * ANİMASYONLU KARAKTER MODELİ
 *
 * Model: Quaternius "Animated Human" (CC0, OpenGameArt). FBX'ten GLB'ye
 * tools/convert_character ile çevrildi; içinde Idle, Walk, Run, Jump, Death
 * animasyonları var.
 *
 * Modelin dokusu yalnızca renk şeritlerinden oluşur (ten, göz, saç, gömlek,
 * pantolon). Bu yüzden her oyuncunun seçtiği forma ve ten rengiyle küçük bir
 * doku üretilir; model aynı kalır.
 *
 * Animasyonlar silah tutmayı içermez; bunu her karede "iki kemikli IK" ile
 * çözüyoruz: eller silahın tutma noktalarına uzanır, eğilince kalça alçalır ve
 * dizler bükülür (ayaklar yerde kalır), yukarı-aşağı bakışta gövde eğilir.
 */
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import * as SkeletonUtils from "three/addons/utils/SkeletonUtils.js";
import { PLAYER_HEIGHT } from "@siper/shared/constants";

/** Forma renkleri (Look.shirt sırası). */
export const SHIRT_COLORS = [0x5b7f3a, 0x3d6aa8, 0xa8483d, 0xb08a3a, 0x6d4f9e, 0x2f8f86, 0x8f8f8f, 0x2b2d31];
/** Ten renkleri (Look.skin sırası). */
export const SKIN_COLORS = [0xf0c49c, 0xc58c64, 0x7a4f35];
const HAIR = [0x3a2a1a, 0x1f1712, 0x141010];

/** Modelin dokusundaki renk şeritleri (32 piksel yüksekliğinde, satır aralıkları). */
const BANDS = { skin: [0, 6], eyes: [6, 11], hair: [11, 17], shirt: [17, 23], pants: [23, 32] } as const;

/** Yüklenen model (bir kez) — her oyuncu bunun bir kopyasını kullanır. */
export interface CharacterLib {
  scene: THREE.Object3D;
  clips: Map<string, THREE.AnimationClip>;
  /** Model birimini metreye çeviren ölçek. */
  scale: number;
}

let libPromise: Promise<CharacterLib | null> | null = null;

/** Modeli indirir (bir kez). Başarısız olursa null: oyun basit karaktere döner. */
export function loadCharacter(url = "models/soldier.glb"): Promise<CharacterLib | null> {
  libPromise ??= new GLTFLoader().loadAsync(url).then((gltf) => {
    const scene = gltf.scene;
    scene.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(scene);
    // Kafa tepesi vuruş kutusunun tepesinin biraz altında kalsın
    const scale = (PLAYER_HEIGHT - 0.04) / (box.max.y - box.min.y);
    const clips = new Map(gltf.animations.map((c) => [c.name, c]));
    return { scene, clips, scale };
  }).catch((e) => {
    console.warn("Karakter modeli yüklenemedi, basit karakter kullanılacak:", e);
    return null;
  });
  return libPromise;
}

/** Yüklendiyse modeli hemen verir (yüklenmediyse null). */
let libReady: CharacterLib | null = null;
export function characterLib(): CharacterLib | null { return libReady; }
export async function preloadCharacter(): Promise<void> { libReady = await loadCharacter(); }

const paletteCache = new Map<string, THREE.Texture>();

/** Forma + ten rengine göre modelin renk dokusu (aynı seçim için paylaşılır). */
export function paletteTexture(shirt: number, skin: number): THREE.Texture {
  const key = `${shirt}:${skin}`;
  const hit = paletteCache.get(key);
  if (hit) return hit;
  const c = document.createElement("canvas");
  c.width = 4; c.height = 32;
  const g = c.getContext("2d")!;
  const shirtCol = new THREE.Color(SHIRT_COLORS[shirt] ?? SHIRT_COLORS[0]);
  // Pantolon: formanın koyu, griye çekilmiş hali (takım elbisesi gibi uyumlu)
  const pants = shirtCol.clone().lerp(new THREE.Color(0x34352f), 0.6).multiplyScalar(0.8);
  const fill = (band: readonly [number, number], col: THREE.Color | number) => {
    g.fillStyle = `#${new THREE.Color(col).getHexString()}`;
    g.fillRect(0, band[0], 4, band[1] - band[0]);
  };
  fill(BANDS.skin, SKIN_COLORS[skin] ?? SKIN_COLORS[0]);
  fill(BANDS.eyes, 0x222222);
  fill(BANDS.hair, HAIR[skin] ?? HAIR[0]);
  fill(BANDS.shirt, shirtCol);
  fill(BANDS.pants, pants);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.magFilter = THREE.NearestFilter;
  tex.minFilter = THREE.NearestFilter;
  tex.generateMipmaps = false;
  // Model FBX'ten çevrildi: doku koordinatları alışılmış yönde (görüntü ters çevrilerek yüklenir)
  tex.flipY = true;
  paletteCache.set(key, tex);
  return tex;
}

// ---------------------------------------------------------------------------
// İki kemikli IK (dünya uzayında)
// ---------------------------------------------------------------------------

const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _c = new THREE.Vector3();
const _v1 = new THREE.Vector3(), _v2 = new THREE.Vector3(), _n = new THREE.Vector3(), _p = new THREE.Vector3();
const _elbow = new THREE.Vector3();
const _q = new THREE.Quaternion(), _qw = new THREE.Quaternion(), _qp = new THREE.Quaternion();

/** Kemiği, `from` noktası (dünya) `to` noktasına gelecek şekilde döndürür. */
function aimBone(bone: THREE.Object3D, from: THREE.Vector3, to: THREE.Vector3): void {
  bone.getWorldPosition(_p);
  _v1.subVectors(from, _p);
  _v2.subVectors(to, _p);
  if (_v1.lengthSq() < 1e-10 || _v2.lengthSq() < 1e-10) return;
  _q.setFromUnitVectors(_v1.normalize(), _v2.normalize());
  bone.getWorldQuaternion(_qw);
  _qw.premultiply(_q);
  bone.parent!.getWorldQuaternion(_qp);
  bone.quaternion.copy(_qp.invert().multiply(_qw));
  bone.updateMatrixWorld(true);
}

/** Kemiği dünya ekseni etrafında döndürür (gövde eğme/bükme için). */
function rotateBoneWorld(bone: THREE.Object3D, axis: THREE.Vector3, angle: number): void {
  if (angle === 0) return;
  _q.setFromAxisAngle(axis, angle);
  bone.getWorldQuaternion(_qw);
  _qw.premultiply(_q);
  bone.parent!.getWorldQuaternion(_qp);
  bone.quaternion.copy(_qp.invert().multiply(_qw));
  bone.updateMatrixWorld(true);
}

/**
 * Üst kol (a) → ön kol (b) → el (c) zincirini, el `target`a uzanacak şekilde büker.
 * `pole`: dirseğin (veya dizin) bakacağı yöndeki bir nokta.
 */
function solveTwoBone(a: THREE.Object3D, b: THREE.Object3D, c: THREE.Object3D, target: THREE.Vector3, pole: THREE.Vector3): void {
  a.getWorldPosition(_a);
  b.getWorldPosition(_b);
  c.getWorldPosition(_c);
  const la = _a.distanceTo(_b), lb = _b.distanceTo(_c);
  _n.subVectors(target, _a);
  const d = THREE.MathUtils.clamp(_n.length(), Math.abs(la - lb) + 1e-4, la + lb - 1e-4);
  _n.normalize();
  // Dirsek yönü: kutup noktasının hedef doğrultusuna dik bileşeni
  _v1.subVectors(pole, _a);
  _v1.addScaledVector(_n, -_v1.dot(_n));
  if (_v1.lengthSq() < 1e-10) return;
  _v1.normalize();
  const cosA = THREE.MathUtils.clamp((la * la + d * d - lb * lb) / (2 * la * d), -1, 1);
  const sinA = Math.sqrt(1 - cosA * cosA);
  _elbow.copy(_a).addScaledVector(_n, la * cosA).addScaledVector(_v1, la * sinA);
  aimBone(a, _b.clone(), _elbow);
  c.getWorldPosition(_c);
  aimBone(b, _c.clone(), target);
}

// ---------------------------------------------------------------------------
// Bir oyuncunun modeli
// ---------------------------------------------------------------------------

/** Her karede gövdeye verilen hareket bilgisi. */
export interface BodyPose {
  /** Yatay hız (m/sn). */
  speed: number;
  /** Hareket yönünün bakış yönüne göre açısı (rad, 0 = ileri). */
  moveAngle: number;
  /** Eğilme 0..1. */
  crouch: number;
  /** Yukarı-aşağı bakış (rad, + = yukarı). */
  pitch: number;
  alive: boolean;
  /** Ölüm türü (deaths.ts: 0 normal, 1 kafadan, 2 patlama, 3 bıçak). */
  deathKind?: number;
  /** Havada mı (zıplama). */
  air: boolean;
}

type Arm = [THREE.Object3D, THREE.Object3D, THREE.Object3D];

const UP = new THREE.Vector3(0, 1, 0);

export class SkinnedBody {
  /** Avatar köküne eklenen grup (model -Z'ye bakacak şekilde döndürülmüş). */
  readonly group = new THREE.Group();
  private mixer: THREE.AnimationMixer;
  private idle: THREE.AnimationAction;
  private walk: THREE.AnimationAction;
  private run: THREE.AnimationAction;
  private jump: THREE.AnimationAction | null;
  private death: THREE.AnimationAction;
  private mesh: THREE.SkinnedMesh | null = null;
  private material: THREE.MeshStandardMaterial;
  private hips: THREE.Object3D;
  private spine: THREE.Object3D[];
  private head: THREE.Object3D;
  private armR: Arm;
  private armL: Arm;
  private legR: Arm;
  private legL: Arm;
  /** Kask ve yelek (askeri görünüm, forma rengine göre). */
  private gear: THREE.Mesh[] = [];
  private wasAlive = true;
  private weights = { idle: 1, walk: 0, run: 0, jump: 0 };

  constructor(lib: CharacterLib, shirt: number, skin: number) {
    const model = SkeletonUtils.clone(lib.scene);
    model.scale.setScalar(lib.scale);
    // Model +Z'ye bakıyor; oyunda ileri -Z
    model.rotation.y = Math.PI;
    this.group.add(model);

    this.material = new THREE.MeshStandardMaterial({ map: paletteTexture(shirt, skin), roughness: 0.85 });
    model.traverse((o) => {
      const m = o as THREE.SkinnedMesh;
      if (m.isSkinnedMesh) {
        m.material = this.material;
        m.castShadow = true;
        m.frustumCulled = false; // iskelet hareket edince sınır kutusu yanlış kalabiliyor
        this.mesh = m;
      }
    });
    const bone = (name: string) => {
      const b = model.getObjectByName(name);
      if (!b) throw new Error(`kemik yok: ${name}`);
      return b;
    };
    this.hips = bone("Hips");
    this.spine = [bone("Spine"), bone("Spine1"), bone("Spine2")];
    this.head = bone("Head");
    this.armR = [bone("RightArm"), bone("RightForeArm"), bone("RightHand")];
    this.armL = [bone("LeftArm"), bone("LeftForeArm"), bone("LeftHand")];
    this.legR = [bone("RightUpLeg"), bone("RightLeg"), bone("RightFoot")];
    this.legL = [bone("LeftUpLeg"), bone("LeftLeg"), bone("LeftFoot")];

    this.mixer = new THREE.AnimationMixer(model);
    const act = (name: string) => {
      const clip = lib.clips.get(name);
      if (!clip) throw new Error(`animasyon yok: ${name}`);
      const a = this.mixer.clipAction(clip);
      a.play();
      a.setEffectiveWeight(0);
      return a;
    };
    this.idle = act("Idle");
    this.walk = act("Walk");
    this.run = act("Run");
    this.jump = lib.clips.has("Jump") ? act("Jump") : null;
    this.death = act("Death");
    this.death.setLoop(THREE.LoopOnce, 1);
    this.death.clampWhenFinished = true;
    this.death.stop();
    this.idle.setEffectiveWeight(1);
    // Herkes aynı anda aynı adımı atmasın
    this.mixer.update(Math.random() * 3);

    this.addGear(shirt);
  }

  /** Kask (kafa kemiğine) ve yelek (göğüs kemiğine). Ölçüler metre cinsinden. */
  private addGear(shirt: number): void {
    const vestCol = vestColor(shirt);
    const vestMat = new THREE.MeshStandardMaterial({ color: vestCol, roughness: 0.8 });
    const helmetMat = new THREE.MeshStandardMaterial({ color: 0x2c3027, roughness: 0.65, metalness: 0.2 });
    /**
     * Parçayı kemiğe bağlar. (x, y, z): karakterin kendi eksenlerinde kemikten
     * uzaklık (metre; +Y yukarı, -Z ileri). Parça başlangıçta karakterle aynı
     * yöne bakar, sonra kemikle birlikte döner. Kemik model ölçeğinde (cm)
     * olduğu için parçanın ölçeği tersine düzeltilir.
     */
    const attach = (mesh: THREE.Mesh, bone: THREE.Object3D, x: number, y: number, z: number) => {
      const s = new THREE.Vector3(), q = new THREE.Quaternion(), p = new THREE.Vector3();
      bone.getWorldScale(s);
      bone.getWorldQuaternion(q);
      bone.getWorldPosition(p).add(new THREE.Vector3(x, y, z));
      mesh.position.copy(bone.worldToLocal(p));
      mesh.quaternion.copy(q.invert());
      mesh.scale.multiplyScalar(1 / s.x);
      mesh.castShadow = true;
      bone.add(mesh);
      this.gear.push(mesh);
    };
    this.group.updateMatrixWorld(true);
    // Kask: kafa modeli iri olduğu için kafayı saran geniş yarım küre
    const helmet = new THREE.Mesh(new THREE.SphereGeometry(0.2, 16, 8, 0, Math.PI * 2, 0, Math.PI * 0.52), helmetMat);
    helmet.scale.set(1.05, 0.95, 1.1);
    attach(helmet, this.head, 0, 0.13, 0);
    // Yelek: göğsü saran kutu (ön ve arkadan görünür)
    const vest = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.3, 0.3), vestMat);
    attach(vest, this.spine[2], 0, -0.08, -0.01);
    // Postallar (model çıplak ayaklı)
    const bootMat = new THREE.MeshStandardMaterial({ color: 0x2a2520, roughness: 0.9 });
    // Postal, ayak kemiğinden parmak kemiğine uzanır (ayakla birlikte döner)
    for (const foot of [this.legR[2], this.legL[2]]) {
      const toe = foot.children.find((c) => (c as THREE.Bone).isBone);
      const pf = foot.getWorldPosition(new THREE.Vector3());
      const pt = toe ? toe.getWorldPosition(new THREE.Vector3()) : pf.clone().add(new THREE.Vector3(0, -0.08, -0.12));
      const dir = pt.clone().sub(pf);
      dir.y = 0;
      const len = Math.max(0.3, dir.length() + 0.3);
      dir.normalize();
      const boot = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.15, len), bootMat);
      // Merkez: topukla parmak ucu arası, tabanı parmak kemiği hizasında
      const center = pf.clone().addScaledVector(dir, len / 2 - 0.08);
      center.y = pt.y - 0.01;
      const s = new THREE.Vector3(), bq = new THREE.Quaternion();
      foot.getWorldScale(s);
      foot.getWorldQuaternion(bq);
      const wq = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), dir);
      boot.position.copy(foot.worldToLocal(center));
      boot.quaternion.copy(bq.invert().multiply(wq));
      boot.scale.multiplyScalar(1 / s.x);
      boot.castShadow = true;
      foot.add(boot);
      this.gear.push(boot);
    }
  }

  /** Forma/ten rengi değişti. */
  setLook(shirt: number, skin: number): void {
    this.material.map = paletteTexture(shirt, skin);
    this.material.needsUpdate = true;
    const vestMat = this.gear[1]?.material as THREE.MeshStandardMaterial | undefined;
    vestMat?.color.copy(vestColor(shirt));
  }

  private tmpFoot = [new THREE.Vector3(), new THREE.Vector3()];
  private fwd = new THREE.Vector3();
  private right = new THREE.Vector3();
  private target = new THREE.Vector3();
  private pole = new THREE.Vector3();

  /**
   * Animasyonu ilerletir ve el/ayak/gövde düzeltmelerini uygular.
   * `gripR`/`gripL`: silahın tutma noktaları (dünya); null ise o kol serbest.
   * Avatar kökünün dünya matrisi güncel olmalı.
   */
  update(dt: number, pose: BodyPose, gripR: THREE.Vector3 | null, gripL: THREE.Vector3 | null): void {
    // --- Ölüm: animasyon bir kez oynar ve yerde kalır ---
    if (!pose.alive) {
      const kind = pose.deathKind ?? 0;
      if (this.wasAlive) {
        // Kafadan vurulan bir anda yığılır, patlamada savrulur: animasyon hızı türe göre
        // Animasyon: ~1 sn sendeleme, 1,3 sn'de dizler, 2,3 sn'de yerde. Kafadan vuruş ve
        // patlamada sendeleme atlanır (anında yığılır); normal vuruşta kısa bir sendeleme kalır.
        this.death.reset().setEffectiveWeight(1).play();
        this.death.time = kind === 1 ? 0.9 : kind === 2 ? 1.0 : kind === 3 ? 0.25 : 0.45;
        this.death.timeScale = kind === 1 ? 1.6 : kind === 2 ? 1.5 : 1.3;
        for (const a of [this.idle, this.walk, this.run, this.jump]) a?.setEffectiveWeight(0);
        this.deadAge = 0;
      }
      this.wasAlive = false;
      this.deadAge += dt;
      this.mixer.update(dt);
      this.deathKick(kind);
      return;
    }
    if (!this.wasAlive) {
      this.death.stop();
      this.wasAlive = true;
    }

    // --- Yürüme/koşma karışımı (hıza göre) ---
    // Geri geri yürürken adım animasyonu tersine oynar, kalça hareket yönüne döner
    let ang = pose.moveAngle;
    let dir = 1;
    if (Math.abs(ang) > Math.PI * 0.6) { dir = -1; ang = ang > 0 ? ang - Math.PI : ang + Math.PI; }
    const sp = pose.speed;
    const want = { idle: 0, walk: 0, run: 0, jump: 0 };
    if (pose.air && this.jump) want.jump = 1;
    else if (sp < 0.4) want.idle = 1;
    else if (sp < 3.5 || pose.crouch > 0.5) { want.walk = 1; }
    else { const k = Math.min(1, (sp - 3.5) / 1.5); want.walk = 1 - k; want.run = k; }
    const blend = Math.min(1, dt * 10);
    const w = this.weights;
    for (const k of ["idle", "walk", "run", "jump"] as const) w[k] += (want[k] - w[k]) * blend;
    this.idle.setEffectiveWeight(w.idle);
    this.walk.setEffectiveWeight(w.walk);
    this.run.setEffectiveWeight(w.run);
    this.jump?.setEffectiveWeight(w.jump);
    this.walk.timeScale = dir * THREE.MathUtils.clamp(sp / 2.0, 0.6, 2.2);
    this.run.timeScale = dir * THREE.MathUtils.clamp(sp / 5.5, 0.8, 1.6);
    this.mixer.update(dt);
    this.group.updateMatrixWorld(true);

    // Avatar yönleri (dünya)
    // getWorldDirection grubun +Z eksenini verir; oyunda ileri -Z
    this.group.getWorldDirection(this.fwd).negate().setY(0).normalize();
    this.right.crossVectors(this.fwd, UP).normalize();

    // --- Eğilme: kalça alçalır, ayaklar yerinde kalır (bacak IK) ---
    const drop = pose.crouch * 0.5;
    this.legR[2].getWorldPosition(this.tmpFoot[0]);
    this.legL[2].getWorldPosition(this.tmpFoot[1]);
    // --- Kalça hareket yönüne döner, üst gövde bakış yönünde kalır ---
    const moving = Math.min(1, sp / 1.5);
    // + açı = sola (Y ekseni etrafında saat yönünün tersi), kalça da o yana döner
    const twist = THREE.MathUtils.clamp(ang, -1.0, 1.0) * moving;
    rotateBoneWorld(this.hips, UP, twist);
    if (drop > 0.001) {
      this.hips.getWorldPosition(this.target);
      this.target.y -= drop;
      this.target.addScaledVector(this.fwd, -drop * 0.25);
      this.hips.parent!.worldToLocal(this.target);
      this.hips.position.copy(this.target);
      this.hips.updateMatrixWorld(true);
    }
    for (const [i, leg] of [this.legR, this.legL].entries()) {
      // Kalça dönünce ayaklar da döner; eğilmede ayak eski yerinde kalsın
      if (drop > 0.001) {
        leg[0].getWorldPosition(this.pole);
        this.pole.addScaledVector(this.fwd, 1).y -= 0.3;
        solveTwoBone(leg[0], leg[1], leg[2], this.tmpFoot[i], this.pole);
      }
    }
    // Gövde: dönüşü geri al (omuzlar bakış yönünde) + yukarı-aşağı bakış + eğilince öne yatma
    const lean = pitchToLean(pose.pitch) - pose.crouch * 0.25;
    for (const s of this.spine) {
      rotateBoneWorld(s, UP, -twist / this.spine.length);
      rotateBoneWorld(s, this.right, lean / this.spine.length);
    }

    // --- Kollar: silahı tutar ---
    this.reach(this.armR, gripR, 1);
    this.reach(this.armL, gripL, -1);
  }

  /** Ölümden beri geçen süre (darbe tepkisi için). */
  private deadAge = 0;

  /**
   * Darbe tepkisi: animasyonun üstüne, ilk anlarda sönen ek dönüşler.
   * Kafadan: baş sertçe geriye savrulur. Diğerleri: göğüs darbeyle geriye itilir,
   * sonra animasyon öne yığılmayı sürdürür. Patlamada kollar açılır.
   */
  private deathKick(kind: number): void {
    const t = this.deadAge;
    const k = Math.exp(-t * 7) * Math.min(1, t * 30);
    if (k < 0.01) return;
    this.group.updateMatrixWorld(true);
    this.group.getWorldDirection(this.fwd).negate().setY(0).normalize();
    this.right.crossVectors(this.fwd, UP).normalize();
    if (kind === 1) {
      rotateBoneWorld(this.head, this.right, 0.9 * k);
      rotateBoneWorld(this.spine[2], this.right, 0.25 * k);
    } else {
      const chest = kind === 2 ? 0.7 : kind === 3 ? 0.2 : 0.35;
      for (const s of this.spine) rotateBoneWorld(s, this.right, (chest / 3) * k);
      rotateBoneWorld(this.head, this.right, 0.3 * k);
      if (kind === 2) {
        rotateBoneWorld(this.armR[0], this.fwd, -0.9 * k);
        rotateBoneWorld(this.armL[0], this.fwd, 0.9 * k);
      }
    }
  }

  private reach(arm: Arm, grip: THREE.Vector3 | null, side: number): void {
    if (!grip) return;
    arm[0].getWorldPosition(this.pole);
    // Dirsek aşağı ve hafif dışarı/geri baksın
    this.pole.y -= 0.6;
    this.pole.addScaledVector(this.right, side * 0.35).addScaledVector(this.fwd, -0.2);
    solveTwoBone(arm[0], arm[1], arm[2], grip, this.pole);
  }

  /** Göğüs kemiğinin dünya konumu (silah tutucu buna göre yerleşir). */
  chestWorld(out: THREE.Vector3): THREE.Vector3 {
    return this.spine[2].getWorldPosition(out);
  }

  /** Sağ omzun dünya konumu. */
  shoulderWorld(out: THREE.Vector3): THREE.Vector3 {
    return this.armR[0].getWorldPosition(out);
  }

  /** Ölüm animasyonu bitti mi (bittiyse yerdeki duruş sabit). */
  get deathDone(): boolean {
    return !this.wasAlive && !this.death.isRunning();
  }

  dispose(): void {
    this.mixer.stopAllAction();
    this.material.dispose();
    for (const g of this.gear) { g.geometry.dispose(); (g.material as THREE.Material).dispose(); }
    this.group.removeFromParent();
    void this.mesh;
  }
}

/** Yelek rengi: formanın koyu, haki yeşile çekilmiş hali (formadan ayırt edilsin). */
function vestColor(shirt: number): THREE.Color {
  return new THREE.Color(SHIRT_COLORS[shirt] ?? SHIRT_COLORS[0]).lerp(new THREE.Color(0x3b3f2a), 0.5).multiplyScalar(0.7);
}

/**
 * Bakış açısını gövde eğilmesine çevirir. Dünya "sağ" ekseni etrafında pozitif
 * dönüş göğsü yukarı kaldırır: yukarı bakınca geriye, aşağı bakınca öne eğilir.
 */
function pitchToLean(pitch: number): number {
  return pitch * 0.6;
}
