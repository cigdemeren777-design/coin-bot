/**
 * DİĞER OYUNCULARIN GÖRÜNÜMÜ
 *
 * Asıl karakter: animasyonlu, CC0 lisanslı insan modeli (character.ts) —
 * forma ve ten rengi oyuncunun seçimi; elleri IK ile silahı tutar.
 * Model indirilemezse basit parçalardan (kapsül/kutu) yapılmış asker çizilir.
 * Ölçüler sunucudaki vuruş kutularıyla (hitbox) aynıdır:
 * boy 1.8 m, kafa küresi tepede, gövde kapsülü yarıçapı 0.3 m.
 *
 * Ortak: isim etiketi, elindeki silahın modeli, doğuş korumasında yanıp sönme.
 */
import * as THREE from "three";
import { mergeStatic } from "./merge.ts";
import { PLAYER_HEIGHT } from "@siper/shared/constants";
import { unpackLook } from "@siper/shared/look";
import { characterLib, SHIRT_COLORS, SkinnedBody } from "./character.ts";
import { DEATH_BLAST, DEATH_HEAD, DEATH_NORMAL, type DeathInfo } from "./deaths.ts";

/**
 * Ölünce elden düşen silahı alacak fonksiyon (Game kurar). Silahın bir kopyası
 * dünya konumunda verilir; savrulma yönü ve ölüm türüyle.
 */
export const avatarHooks: { gunDrop: ((gun: THREE.Object3D, dirX: number, dirZ: number, kind: number) => void) | null } = { gunDrop: null };

/** Açıyı -π..π aralığına getirir. */
function wrap(a: number): number {
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return a;
}
/** Ölünce gövde öldürenden uzağa dönerken en fazla bu kadar döner (rad): daha fazlası yapay görünür. */
const MAX_DEATH_SPIN = 1.9;

/** Basit karakterin forma renkleri (görünümdeki forma sırası). */
export const PLAYER_COLORS = SHIRT_COLORS;

const SKIN = 0xc99a7b;

/** Tüm avatarların paylaştığı geometri ve malzemeler (bellek dostu). */
class Shared {
  thigh = new THREE.CapsuleGeometry(0.085, 0.3, 4, 8);
  shin = new THREE.CapsuleGeometry(0.075, 0.32, 4, 8);
  boot = new THREE.BoxGeometry(0.13, 0.1, 0.27);
  torso = new THREE.CapsuleGeometry(0.19, 0.26, 4, 10);
  vest = new THREE.BoxGeometry(0.42, 0.36, 0.3);
  upperArm = new THREE.CapsuleGeometry(0.06, 0.22, 4, 8);
  foreArm = new THREE.CapsuleGeometry(0.055, 0.22, 4, 8);
  head = new THREE.SphereGeometry(0.12, 16, 12);
  helmet = new THREE.SphereGeometry(0.145, 16, 10, 0, Math.PI * 2, 0, Math.PI * 0.55);
  goggles = new THREE.BoxGeometry(0.17, 0.045, 0.05);
  /** Birim kutu: silah parçaları ölçeklenerek bundan yapılır. */
  unit = new THREE.BoxGeometry(1, 1, 1);
  scopeGeo = new THREE.CylinderGeometry(0.03, 0.03, 0.26, 10).rotateX(Math.PI / 2);
  skin = new THREE.MeshStandardMaterial({ color: SKIN, roughness: 0.75 });
  dark = new THREE.MeshStandardMaterial({ color: 0x23262a, roughness: 0.6, metalness: 0.3 });
  boots = new THREE.MeshStandardMaterial({ color: 0x2a2520, roughness: 0.9 });
  gun = new THREE.MeshStandardMaterial({ color: 0x1b1d20, roughness: 0.45, metalness: 0.6 });
  lens = new THREE.MeshStandardMaterial({ color: 0x111111, roughness: 0.15, metalness: 0.8 });
  wood = new THREE.MeshStandardMaterial({ color: 0x6b4126, roughness: 0.6 });
  tan = new THREE.MeshStandardMaterial({ color: 0x8a7a5a, roughness: 0.8 });
  steel = new THREE.MeshStandardMaterial({ color: 0xc8ccd2, roughness: 0.2, metalness: 1 });
  uniforms = PLAYER_COLORS.map((c) => new THREE.MeshStandardMaterial({ color: c, roughness: 0.85 }));
  vests = PLAYER_COLORS.map((c) => new THREE.MeshStandardMaterial({ color: new THREE.Color(c).multiplyScalar(0.55), roughness: 0.8 }));
}

let shared: Shared | null = null;

function part(geo: THREE.BufferGeometry, mat: THREE.Material, parent: THREE.Object3D, x = 0, y = 0, z = 0): THREE.Mesh {
  const m = new THREE.Mesh(geo, mat);
  m.position.set(x, y, z);
  m.castShadow = true;
  parent.add(m);
  return m;
}

/** Bir bacak: kalça → diz → ayak. */
class Leg {
  hip = new THREE.Group();
  knee = new THREE.Group();
  constructor(s: Shared, mat: THREE.Material, parent: THREE.Object3D, side: number) {
    this.hip.position.set(0.11 * side, 0, 0);
    parent.add(this.hip);
    part(s.thigh, mat, this.hip, 0, -0.225, 0);
    this.knee.position.set(0, -0.45, 0);
    this.hip.add(this.knee);
    part(s.shin, mat, this.knee, 0, -0.22, 0);
    part(s.boot, s.boots, this.knee, 0, -0.42, 0.05);
  }
}

/** Silahların tutma noktaları (silah tutucuya göre, metre): [sağ el, sol el (yoksa null)]. */
const GRIPS: Record<number, [[number, number, number], [number, number, number] | null]> = {
  0: [[0, -0.09, -0.06], [0, -0.05, -0.27]],
  1: [[0, -0.06, -0.05], [0.015, -0.07, -0.03]],
  2: [[0, -0.1, -0.09], [0, -0.04, -0.22]],
  3: [[0, -0.04, 0.12], [0, -0.04, -0.2]],
  4: [[0, -0.05, 0.06], [0, -0.04, -0.3]],
  5: [[0, 0, -0.02], null],
};

export class Avatar {
  readonly root = new THREE.Group();
  /** Animasyonlu model (yüklendiyse); yoksa basit karakter parçaları kullanılır. */
  private body: SkinnedBody | null = null;
  /** Basit karakter: kalça (eğilmede alçalır). */
  private pelvis = new THREE.Group();
  /** Basit karakter: üst gövde (bakışla eğilir). */
  private chest = new THREE.Group();
  private headPivot = new THREE.Group();
  private legL: Leg | null = null;
  private legR: Leg | null = null;
  /** Modelli karakter: silah omuz hizasında bu noktanın etrafında yukarı-aşağı döner. */
  private gunPivot = new THREE.Group();
  /** Silah ucu (namlu ağzı ateşi için dünya konumu). */
  readonly muzzle = new THREE.Object3D();
  private gripR = new THREE.Object3D();
  private gripL = new THREE.Object3D();
  private hasGripL = true;
  private nameSprite: THREE.Sprite;

  private walkPhase = 0;
  private deathT = 0;
  /** Ölüm: bilgisi (yön/tür), ölümden beri geçen süre, düşüş yönü (yaw) ve savrulma. */
  private death: DeathInfo | null = null;
  private deathInfoAt = -1;
  private wasAlive = true;
  private deadAge = 0;
  private deathYaw = 0;
  private deathYaw0 = 0;
  private knockX = 0;
  private knockZ = 0;
  private lastX = 0;
  private lastY = 0;
  private lastZ = 0;
  private speed = 0;
  private moveYaw = 0;
  private vy = 0;
  private colorIndex = -1;

  constructor(name: string, colorIndex: number) {
    const s = (shared ??= new Shared());
    const lib = characterLib();
    if (lib) {
      const look = unpackLook(colorIndex);
      this.body = new SkinnedBody(lib, look.shirt, look.skin);
      this.root.add(this.body.group);
      this.root.add(this.gunPivot);
      this.gunPivot.add(this.gunHolder);
      this.gunHolder.position.set(0.13, -0.1, -0.34);
    } else {
      this.buildBlocks(s);
    }
    this.setWeapon(0);

    // İsim etiketi
    this.nameSprite = makeNameSprite(name, false);
    this.name = name;
    this.nameSprite.position.set(0, PLAYER_HEIGHT + 0.32, 0);
    this.root.add(this.nameSprite);

    // Önce bakış (Y), sonra yere düşme (X) dönüşü uygulansın
    this.root.rotation.order = "YXZ";
    this.colorIndex = -1;
    this.setColor(colorIndex);
  }

  /** Model yoksa: kapsül ve kutulardan basit asker. */
  private buildBlocks(s: Shared): void {
    this.root.add(this.pelvis);
    this.pelvis.add(this.chest);
    this.legL = new Leg(s, s.uniforms[0], this.pelvis, -1);
    this.legR = new Leg(s, s.uniforms[0], this.pelvis, 1);

    // Gövde + yelek
    part(s.torso, s.uniforms[0], this.chest, 0, 0.3, 0);
    part(s.vest, s.vests[0], this.chest, 0, 0.33, 0.01);

    // Kafa + kask + gözlük
    this.headPivot.position.set(0, 0.62, 0);
    this.chest.add(this.headPivot);
    part(s.head, s.skin, this.headPivot, 0, 0.06, 0);
    part(s.helmet, s.dark, this.headPivot, 0, 0.08, 0.005);
    part(s.goggles, s.lens, this.headPivot, 0, 0.09, -0.115);

    // Kollar: tüfeği iki elle tutar
    const armR = new THREE.Group(), armL = new THREE.Group();
    armR.position.set(0.23, 0.5, 0);
    this.chest.add(armR);
    const uaR = part(s.upperArm, s.uniforms[0], armR, 0, -0.14, -0.03);
    uaR.rotation.x = 0.35;
    const faR = part(s.foreArm, s.uniforms[0], armR, -0.04, -0.27, -0.2);
    faR.rotation.set(1.35, 0, 0.25);
    armL.position.set(-0.23, 0.5, 0);
    this.chest.add(armL);
    const uaL = part(s.upperArm, s.uniforms[0], armL, 0.02, -0.12, -0.08);
    uaL.rotation.set(0.9, 0, -0.3);
    const faL = part(s.foreArm, s.uniforms[0], armL, 0.12, -0.2, -0.32);
    faL.rotation.set(1.5, 0, -0.9);

    // Silah (göğüs hizasında, ileri bakar = -Z)
    this.gunHolder.position.set(0.1, 0.36, -0.3);
    this.chest.add(this.gunHolder);
  }

  /** Görünümü (forma + ten rengi, `Player.color`) değiştirir. */
  setColor(i: number): void {
    if (i === this.colorIndex || !shared) return;
    this.colorIndex = i;
    const look = unpackLook(i);
    if (this.body) { this.body.setLook(look.shirt, look.skin); return; }
    const s = shared;
    const ci = look.shirt % PLAYER_COLORS.length;
    this.root.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      if (s.uniforms.includes(mesh.material as THREE.MeshStandardMaterial)) mesh.material = s.uniforms[ci];
      else if (s.vests.includes(mesh.material as THREE.MeshStandardMaterial)) mesh.material = s.vests[ci];
    });
  }

  private name = "";
  private friend = false;
  private gunHolder = new THREE.Group();
  /** Bıçak savurma (1 → 0) ve yönü: diğer oyuncular da bıçaklayanın kolunu savrulurken görür. */
  private meleeT = 0;
  private meleeDir = 1;

  /** Ekranda görünmüyor mu (Game her kare belirler): animasyon üç karede bir güncellenir. */
  offscreen = false;
  private skipN = 0;
  private skipDt = 0;

  /**
   * Öldürüldü: düşüş yönü (öldürenden uzağa), türü ve savrulma mesafesi.
   * Sunucunun "öldü" bilgisiyle bu mesaj hangi sırayla gelirse gelsin çalışır.
   */
  die(info: DeathInfo): void {
    this.death = info;
    this.deathInfoAt = this.wasAlive ? 0 : this.deadAge;
    if (!this.wasAlive && this.deadAge < 0.4) this.aimDeath(this.root.rotation.y);
  }

  /** Düşüş yönünü ve savrulmayı ölüm bilgisinden hesaplar. */
  private aimDeath(yaw: number): void {
    const d = this.death;
    this.deathYaw0 = yaw;
    if (!d) { this.deathYaw = yaw; this.knockX = this.knockZ = 0; return; }
    // Modelli karakter öne düşer: yüzü düşüş yönüne; basit karakter geriye düşer: sırtı düşüş yönüne
    const fwdYaw = Math.atan2(-d.dirX, -d.dirZ);
    const target = this.body ? fwdYaw : wrap(fwdYaw + Math.PI);
    const delta = Math.max(-MAX_DEATH_SPIN, Math.min(MAX_DEATH_SPIN, wrap(target - yaw)));
    this.deathYaw = yaw + delta;
    this.knockX = d.dirX * d.knock;
    this.knockZ = d.dirZ * d.knock;
  }

  /** Elindeki silahın dünya konumundaki kopyası yere düşsün. */
  private dropGun(): void {
    const hook = avatarHooks.gunDrop;
    if (!hook || !this.gunHolder.visible || !this.root.visible) return;
    this.root.updateMatrixWorld(true);
    const g = new THREE.Group();
    for (const c of this.gunHolder.children) if ((c as THREE.Mesh).isMesh) g.add(c.clone());
    if (!g.children.length) return;
    this.gunHolder.matrixWorld.decompose(g.position, g.quaternion, g.scale);
    const d = this.death;
    hook(g, d?.dirX ?? 0, d?.dirZ ?? 0, d?.kind ?? DEATH_NORMAL);
  }

  /** Bıçak vuruşu (sunucudan gelen atış efektiyle çağrılır). */
  melee(): void {
    this.meleeT = 1;
    this.meleeDir = -this.meleeDir;
  }
  private weaponId = -1;

  /**
   * Elindeki silahın modelini değiştirir (uzaktan görünen basit modeller).
   * Namlu ucu ve tutma noktaları da silaha göre taşınır.
   */
  setWeapon(id: number): void {
    if (id === this.weaponId || !shared) return;
    this.weaponId = id;
    const s = shared;
    // Birleştirilmiş eski silah geometrisi bu avatara özel: belleği boşalt
    for (const c of this.gunHolder.children) {
      const g = (c as THREE.Mesh).geometry;
      if (g && g !== s.unit && g !== s.scopeGeo) g.dispose();
    }
    this.gunHolder.clear();
    // [genişlik, yükseklik, uzunluk, x, y, z, malzeme] parçaları
    const P: Record<number, Array<[number, number, number, number, number, number, THREE.Material]>> = {
      0: [[0.06, 0.09, 0.62, 0, 0, 0, s.gun], [0.04, 0.16, 0.07, 0, -0.1, -0.08, s.gun]],
      1: [[0.04, 0.05, 0.2, 0, 0.02, -0.12, s.gun], [0.035, 0.12, 0.05, 0, -0.05, -0.04, s.gun]],
      2: [[0.06, 0.09, 0.42, 0, 0, -0.04, s.gun], [0.035, 0.18, 0.05, 0, -0.12, -0.1, s.gun]],
      3: [[0.05, 0.05, 0.75, 0, 0.02, -0.06, s.gun], [0.06, 0.06, 0.2, 0, -0.03, -0.18, s.wood], [0.05, 0.09, 0.26, 0, -0.02, 0.24, s.wood]],
      4: [[0.06, 0.08, 0.95, 0, 0, -0.1, s.tan], [0.03, 0.03, 0.3, 0, 0, -0.68, s.gun]],
      5: [[0.01, 0.04, 0.17, 0, 0.05, -0.18, s.steel], [0.03, 0.035, 0.11, 0, 0.0, -0.06, s.gun]],
    };
    for (const [w, h, d, x, y, z, mat] of P[id] ?? P[0]) {
      const m = part(s.unit, mat, this.gunHolder, x, y, z);
      m.scale.set(w, h, d);
    }
    if (id === 4) part(s.scopeGeo, s.gun, this.gunHolder, 0, 0.08, -0.05);
    // Aynı malzemeli parçalar tek mesh (daha az çizim çağrısı; görüntü aynı)
    mergeStatic(this.gunHolder);
    const tip: Record<number, number> = { 0: -0.34, 1: -0.24, 2: -0.27, 3: -0.45, 4: -0.85, 5: -0.27 };
    this.muzzle.position.set(0, 0.02, tip[id] ?? -0.34);
    this.gunHolder.add(this.muzzle);
    // Tutma noktaları (modelli karakterde eller buraya uzanır)
    const [r, l] = GRIPS[id] ?? GRIPS[0];
    this.gripR.position.set(...r);
    this.hasGripL = !!l;
    if (l) this.gripL.position.set(...l);
    this.gunHolder.add(this.gripR, this.gripL);
    // Tabanca ve bıçak gövdeye daha yakın tutulur
    if (this.body) this.gunHolder.position.set(0.13, -0.1, id === 1 ? -0.42 : id === 5 ? -0.3 : -0.34);
  }

  /** Özel odada arkadaşlar: isim etiketi yeşil. */
  setFriend(friend: boolean): void {
    if (friend === this.friend) return;
    this.friend = friend;
    this.setName(this.name);
  }

  setName(name: string): void {
    this.name = name;
    const old = this.nameSprite;
    this.nameSprite = makeNameSprite(name, this.friend);
    this.nameSprite.position.copy(old.position);
    this.root.remove(old);
    (old.material as THREE.SpriteMaterial).map?.dispose();
    old.material.dispose();
    this.root.add(this.nameSprite);
  }

  /** İsim etiketini göster/gizle (duvar arkasındaysa gizlenir). */
  showName(v: boolean): void {
    this.nameSprite.visible = v;
  }

  /**
   * Her karede çağrılır.
   * @param yaw bakış (rad), @param pitch yukarı-aşağı, @param crouch 0..1
   * @param protectedBlink doğuş korumasında yarı saydam yanıp söner
   */
  update(dt: number, x: number, y: number, z: number, yaw: number, pitch: number, crouch: number, alive: boolean, protectedBlink: boolean, time: number): void {
    // Yatay hız ve hareket yönü (yürüme animasyonu için), kare hızından bağımsız yumuşatılmış
    const dx = x - this.lastX, dz = z - this.lastZ;
    const inst = dt > 0 ? Math.hypot(dx, dz) / dt : 0;
    if (inst > 0.3) this.moveYaw = Math.atan2(-dx, -dz);
    const k = Math.min(1, dt * 10);
    this.speed += (Math.min(inst, 8) - this.speed) * k;
    if (dt > 0) this.vy += ((y - this.lastY) / dt - this.vy) * k;
    this.lastX = x; this.lastY = y; this.lastZ = z;

    this.root.position.set(x, y, z);
    this.root.rotation.y = yaw;
    if (!alive) this.nameSprite.visible = false;

    // --- Ölüm: öldürenden uzağa dönerek düşer, darbeyle geriye savrulur, silah elden düşer ---
    if (!alive && this.wasAlive) {
      this.deadAge = 0;
      // Ölüm bilgisi çok eskiyse (önceki ölümden kalmış) kullanma
      if (this.death && this.deathInfoAt !== 0) this.death = null;
      this.aimDeath(yaw);
      this.dropGun();
    }
    if (alive && !this.wasAlive) { this.death = null; this.deathInfoAt = -1; }
    this.wasAlive = alive;
    let deathKind = DEATH_NORMAL;
    if (!alive) {
      this.deadAge += dt;
      deathKind = this.death?.kind ?? DEATH_NORMAL;
      // Dönüş ilk 0,25 sn'de (darbenin çevirmesi), savrulma 0,45 sn'de (patlamada daha uzun, havaya kalkarak)
      const blast = deathKind === DEATH_BLAST;
      const turnK = easeOut(Math.min(1, this.deadAge / 0.25));
      const knockK = easeOut(Math.min(1, this.deadAge / (blast ? 0.6 : 0.45)));
      this.root.rotation.y = this.deathYaw0 + (this.deathYaw - this.deathYaw0) * turnK;
      this.root.position.x += this.knockX * knockK;
      this.root.position.z += this.knockZ * knockK;
      if (blast) this.root.position.y += Math.sin(Math.min(1, this.deadAge / 0.6) * Math.PI) * 0.45;
    }
    this.deathKind = deathKind;

    // Bıçak savurma: silah tutucusu çapraz yay çizer (eller IK ile takip eder)
    if (this.meleeT > 0) {
      this.meleeT = Math.max(0, this.meleeT - dt / 0.35);
      const s = Math.sin((1 - this.meleeT) * Math.PI);
      this.gunHolder.rotation.set(-s * 0.9, s * 0.8 * this.meleeDir, s * 0.6 * this.meleeDir);
    } else this.gunHolder.rotation.set(0, 0, 0);

    if (this.body) this.updateSkinned(dt, yaw, pitch, crouch, alive);
    else this.updateBlocks(dt, y, pitch, crouch, alive);

    // Doğuş koruması: yanıp sönme (paylaşılan malzemeler değişmesin diye görünürlükle)
    this.root.visible = !protectedBlink || Math.sin(time * 18) > -0.4;
  }

  private gR = new THREE.Vector3();
  private gL = new THREE.Vector3();
  /** Bu karedeki ölüm türü (gövde animasyonuna iletilir). */
  private deathKind = DEATH_NORMAL;

  /** Modelli karakter: animasyon karışımı + silah omuz hizasında, eller IK ile silahta. */
  private updateSkinned(dt: number, yaw: number, pitch: number, crouch: number, alive: boolean): void {
    const body = this.body!;
    // Ekran dışında: biriken süreyle üç karede bir (gölgesi yine doğru yerde kalır)
    if (this.offscreen && alive) {
      this.skipDt += dt;
      if (++this.skipN % 3 !== 0) return;
      dt = this.skipDt;
    } else if (this.skipDt > 0) {
      dt += this.skipDt;
    }
    this.skipDt = 0;
    let ang = this.moveYaw - yaw;
    while (ang > Math.PI) ang -= Math.PI * 2;
    while (ang < -Math.PI) ang += Math.PI * 2;
    // Silah omuz hizasında; bakışla yukarı-aşağı döner. Ölünce elden düşer (gizlenir).
    this.gunPivot.visible = alive;
    this.gunPivot.position.set(0, 1.42 - crouch * 0.5, 0);
    this.gunPivot.rotation.x = pitch;
    this.root.updateMatrixWorld(true);
    this.gripR.getWorldPosition(this.gR);
    this.gripL.getWorldPosition(this.gL);
    body.update(dt, {
      speed: this.speed, moveAngle: ang, crouch, pitch, alive, deathKind: this.deathKind,
      air: Math.abs(this.vy) > 1.2,
    }, alive ? this.gR : null, alive && this.hasGripL ? this.gL : null);
  }

  /** Basit karakter: bacak/kol salınımı, eğilme, ölünce geriye düşme. */
  private updateBlocks(dt: number, y: number, pitch: number, crouch: number, alive: boolean): void {
    // Ölüm: geriye doğru yere yığılma
    if (!alive) {
      this.deathT = Math.min(1, this.deathT + dt * (this.deathKind === DEATH_HEAD ? 3.6 : 2.6));
      const k = 1 - (1 - this.deathT) * (1 - this.deathT);
      this.root.rotation.x = k * 1.45;
      this.root.position.y += 0.12 * k;
    } else {
      this.deathT = 0;
      this.root.rotation.x = 0;
    }

    // Eğilme: kalça alçalır, dizler bükülür (ayaklar yerde kalır)
    const hipH = 0.9 - 0.5 * crouch;
    this.pelvis.position.y = hipH;
    const legLen = 0.45;
    const bend = Math.acos(Math.min(1, hipH / (2 * legLen)));

    // Yürüme salınımı
    const moving = Math.min(1, this.speed / 5.6);
    this.walkPhase += dt * (4 + this.speed * 1.6) * (moving > 0.05 ? 1 : 0);
    const swing = Math.sin(this.walkPhase) * 0.55 * moving;
    for (const [leg, sgn] of [[this.legL!, 1], [this.legR!, -1]] as const) {
      const sw = swing * sgn;
      leg.hip.rotation.x = -bend + sw;
      leg.knee.rotation.x = bend * 2 + Math.max(0, -sw) * 0.9 + moving * 0.15;
    }
    // Gövde: eğilince öne yatar; bakış yönüne göre üst gövde döner
    this.chest.rotation.x = pitch * 0.55 + crouch * 0.18;
    this.headPivot.rotation.x = pitch * 0.45;
    this.chest.position.y = Math.abs(Math.cos(this.walkPhase)) * 0.025 * moving;
  }

  dispose(): void {
    this.body?.dispose();
    (this.nameSprite.material as THREE.SpriteMaterial).map?.dispose();
    this.nameSprite.material.dispose();
    this.root.removeFromParent();
  }
}

/** İsim etiketi: tuval üzerine yazı → sprite (ekranda sabit boyut). friend: yeşil. */
function makeNameSprite(name: string, friend: boolean): THREE.Sprite {
  const c = document.createElement("canvas");
  c.width = 256; c.height = 64;
  const g = c.getContext("2d")!;
  g.font = "bold 30px system-ui, sans-serif";
  g.textAlign = "center";
  g.textBaseline = "middle";
  const w = Math.min(240, g.measureText(name).width + 24);
  g.fillStyle = "rgba(0,0,0,0.45)";
  g.beginPath();
  g.roundRect(128 - w / 2, 12, w, 40, 10);
  g.fill();
  if (friend) {
    g.strokeStyle = "rgba(94,224,122,0.9)";
    g.lineWidth = 3;
    g.stroke();
  }
  g.fillStyle = friend ? "#6dff8a" : "#ffffff";
  g.fillText(name, 128, 33);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  const mat = new THREE.SpriteMaterial({ map: tex, depthTest: false, transparent: true, fog: false, sizeAttenuation: false });
  const s = new THREE.Sprite(mat);
  s.scale.set(0.16, 0.04, 1);
  s.renderOrder = 10;
  return s;
}

/** Yavaşlayarak biten geçiş (0..1). */
function easeOut(k: number): number {
  return 1 - (1 - k) * (1 - k);
}
