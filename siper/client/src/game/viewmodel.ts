/**
 * BİRİNCİ ŞAHIS SİLAH GÖRÜNÜMÜ (viewmodel)
 *
 * Silah ve kollar ayrı bir sahnede, ayrı kamerayla çizilir; böylece duvara
 * yaklaşınca silah duvarın içine girmez ve görüş açısı (FOV) değişse de
 * silah aynı boyutta kalır.
 *
 * Hareketler (hepsi sadece görsel, oyun mantığını etkilemez):
 * - sway: bakış dönünce silah biraz geriden gelir
 * - bob: yürürken sallanma
 * - ADS: nişan alınca silah ortalanır, nişangah göz hizasına gelir
 * - recoil: her atışta geri tepme + yukarı kalkma
 * - reload: şarjör çıkar/takılır
 * - muzzle flash + kovan fırlatma
 *
 * Model prosedürel (kodla üretilen, orijinal tasarım). 4. aşamada CC0 silah
 * modeliyle değişecek.
 */
import * as THREE from "three";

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
  // Işın kolları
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

export class ViewModel {
  readonly scene = new THREE.Scene();
  readonly camera = new THREE.PerspectiveCamera(54, 1, 0.01, 10);
  /** Kamera önündeki taşıyıcı: tüm hareketler bunun üzerinde. */
  private rig = new THREE.Group();
  private gun = new THREE.Group();
  private mag = new THREE.Group();
  private flash: THREE.Mesh;
  private flashLight: THREE.PointLight;
  private muzzleTip = new THREE.Object3D();
  private ejectPort = new THREE.Object3D();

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

  /** Hip (kalçadan) ve ADS konumları (kameraya göre). ADS'de nişangah noktası
   *  (silahta y = 0.062) tam ekran ortasına gelir. */
  private readonly hipPos = new THREE.Vector3(0.14, -0.145, -0.34);
  private readonly adsPos = new THREE.Vector3(0, -0.062, -0.2);

  constructor() {
    this.scene.add(this.camera);
    this.camera.add(this.rig);
    this.rig.add(this.gun);

    // Işıklar: sahne güneşine benzer yön + dolgu
    const key = new THREE.DirectionalLight(0xfff0d8, 2.2);
    key.position.set(0.5, 1, 0.3);
    const fill = new THREE.HemisphereLight(0xcfe0ff, 0x4a4238, 1.1);
    this.scene.add(key, fill);

    this.buildRifle();
    this.buildArms();

    // Namlu ağzı ateşi
    const fmat = new THREE.MeshBasicMaterial({ map: flashTexture(), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide });
    this.flash = new THREE.Mesh(new THREE.PlaneGeometry(0.16, 0.16), fmat);
    this.flash.visible = false;
    this.muzzleTip.add(this.flash);
    const side = this.flash.clone();
    side.rotation.y = Math.PI / 2;
    side.scale.set(1.6, 0.6, 1);
    this.flash.add(side);
    this.flashLight = new THREE.PointLight(0xffb060, 0, 1.2, 2);
    this.muzzleTip.add(this.flashLight);
  }

  /** Taarruz tüfeği: gövde, namlu, el kundağı, şarjör, dipçik, kabza, nişangah. */
  private buildRifle(): void {
    const metal = new THREE.MeshStandardMaterial({ color: 0x2b2e33, roughness: 0.38, metalness: 0.85 });
    const poly = new THREE.MeshStandardMaterial({ color: 0x3b3a34, roughness: 0.75, metalness: 0.05 });
    const dark = new THREE.MeshStandardMaterial({ color: 0x15161a, roughness: 0.5, metalness: 0.6 });
    const add = (geo: THREE.BufferGeometry, mat: THREE.Material, x: number, y: number, z: number, parent: THREE.Object3D = this.gun) => {
      const m = new THREE.Mesh(geo, mat);
      m.position.set(x, y, z);
      parent.add(m);
      return m;
    };
    // Gövde (üst ve alt)
    add(new THREE.BoxGeometry(0.05, 0.05, 0.3), metal, 0, 0, 0);
    add(new THREE.BoxGeometry(0.046, 0.04, 0.24), metal, 0, -0.042, 0.01);
    // Ray (üstte) + oyuklar
    add(new THREE.BoxGeometry(0.026, 0.012, 0.3), dark, 0, 0.031, -0.02);
    for (let i = 0; i < 9; i++) add(new THREE.BoxGeometry(0.03, 0.006, 0.012), dark, 0, 0.04, -0.15 + i * 0.03);
    // El kundağı
    add(new THREE.BoxGeometry(0.056, 0.058, 0.24), poly, 0, -0.008, -0.27);
    for (let i = 0; i < 5; i++) add(new THREE.BoxGeometry(0.058, 0.01, 0.025), dark, 0, -0.008 + 0.012, -0.37 + i * 0.045);
    // Namlu + alev gizleyici
    const barrel = add(new THREE.CylinderGeometry(0.011, 0.011, 0.2, 10), dark, 0, 0, -0.48);
    barrel.rotation.x = Math.PI / 2;
    const comp = add(new THREE.CylinderGeometry(0.016, 0.016, 0.055, 8), dark, 0, 0, -0.6);
    comp.rotation.x = Math.PI / 2;
    this.muzzleTip.position.set(0, 0, -0.64);
    this.gun.add(this.muzzleTip);
    // Kabza
    const grip = add(new THREE.BoxGeometry(0.036, 0.1, 0.045), poly, 0, -0.1, 0.07);
    grip.rotation.x = 0.32;
    // Tetik korkuluğu
    add(new THREE.BoxGeometry(0.008, 0.006, 0.07), dark, 0, -0.07, 0.01);
    // Dipçik
    add(new THREE.BoxGeometry(0.03, 0.03, 0.12), dark, 0, -0.01, 0.2);
    const stock = add(new THREE.BoxGeometry(0.042, 0.075, 0.13), poly, 0, -0.02, 0.3);
    stock.rotation.x = -0.05;
    // Şarjör (ayrı grup: şarjör değiştirirken hareket eder)
    this.mag.position.set(0, -0.06, -0.06);
    this.gun.add(this.mag);
    const magBox = add(new THREE.BoxGeometry(0.032, 0.15, 0.07), metal, 0, -0.07, 0, this.mag);
    magBox.rotation.x = -0.22;
    // Kırmızı nokta nişangah: çerçeve + cam + nokta
    const sight = new THREE.Group();
    sight.position.set(0, 0.058, -0.02);
    this.gun.add(sight);
    add(new THREE.BoxGeometry(0.036, 0.012, 0.07), dark, 0, -0.018, 0, sight);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.02, 0.0045, 6, 18), dark);
    ring.position.set(0, 0.004, -0.02);
    sight.add(ring);
    const glass = new THREE.Mesh(
      new THREE.CircleGeometry(0.018, 18),
      new THREE.MeshBasicMaterial({ color: 0x88aacc, transparent: true, opacity: 0.12, depthWrite: false }),
    );
    glass.position.set(0, 0.004, -0.02);
    sight.add(glass);
    const dot = new THREE.Mesh(new THREE.CircleGeometry(0.0014, 10), new THREE.MeshBasicMaterial({ color: 0xff2020 }));
    dot.position.set(0, 0.004, -0.021);
    sight.add(dot);
    // Kovan atma yeri (sağ)
    this.ejectPort.position.set(0.03, 0.01, -0.02);
    this.gun.add(this.ejectPort);
  }

  /** Kollar: kol kumaşı + eldivenli eller. */
  private buildArms(): void {
    const sleeve = new THREE.MeshStandardMaterial({ color: 0x4e5d3a, roughness: 0.9 });
    const glove = new THREE.MeshStandardMaterial({ color: 0x23211e, roughness: 0.8 });
    // Sağ el kabzada, kol aşağı-geriye uzanır
    const rHand = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.07, 0.09), glove);
    rHand.position.set(0.012, -0.095, 0.075);
    rHand.rotation.x = 0.3;
    this.gun.add(rHand);
    const rArm = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.042, 0.4, 10), sleeve);
    rArm.position.set(0.05, -0.17, 0.26);
    rArm.rotation.set(1.05, 0, 0.18);
    this.gun.add(rArm);
    // Sol el kundakta
    const lHand = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.05, 0.1), glove);
    lHand.position.set(-0.012, -0.045, -0.3);
    this.gun.add(lHand);
    const lArm = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.042, 0.42, 10), sleeve);
    lArm.position.set(-0.11, -0.13, -0.12);
    lArm.rotation.set(1.2, 0, -0.85);
    this.gun.add(lArm);
  }

  resize(aspect: number): void {
    this.camera.aspect = aspect;
    this.camera.updateProjectionMatrix();
  }

  /** Atış: geri tepme ve namlu ağzı ateşi. */
  fire(kick: number): void {
    this.kick = Math.min(this.kick + 0.022 * kick, 0.05);
    this.kickRot = Math.min(this.kickRot + 0.06 * kick, 0.2);
    this.kickSide = (Math.random() - 0.5) * 0.03 * kick;
    this.flashT = 0.05;
    this.flash.rotation.z = Math.random() * Math.PI;
    const sc = 0.8 + Math.random() * 0.5;
    this.flash.scale.set(sc, sc, sc);
  }

  /** Yere iniş sarsıntısı. */
  land(): void {
    this.landK = 1;
  }

  /** Kovanın dünyadaki çıkış noktası ve yönü (kovan efekti için). */
  ejectWorld(out: THREE.Vector3): THREE.Vector3 {
    return this.ejectPort.getWorldPosition(out);
  }

  /** Namlu ucunun viewmodel sahnesindeki konumu (iz mermisi başlangıcı için). */
  muzzleWorld(out: THREE.Vector3): THREE.Vector3 {
    return this.muzzleTip.getWorldPosition(out);
  }

  /**
   * Her kare.
   * @param lookDX/lookDY bu karedeki bakış değişimi (rad) → sway
   * @param speed yatay hız (m/sn) → bob
   * @param ads nişan alıyor mu
   * @param reloadK şarjör değiştirme ilerlemesi (0 = yok, 0..1)
   */
  update(dt: number, lookDX: number, lookDY: number, speed: number, grounded: boolean, ads: boolean, reloadK: number, crouch: number): void {
    const k = Math.min(1, dt * 12);
    // Sway: bakış hızına ters yönde, yumuşak
    const swayScale = ads ? 0.15 : 1;
    this.swayX += (-lookDX * 0.9 * swayScale - this.swayX) * k;
    this.swayY += (lookDY * 0.9 * swayScale - this.swayY) * k;
    this.swayX = THREE.MathUtils.clamp(this.swayX, -0.05, 0.05);
    this.swayY = THREE.MathUtils.clamp(this.swayY, -0.05, 0.05);

    // Bob: yürüme
    const target = grounded ? Math.min(1, speed / 5.6) : 0;
    this.bobAmt += (target - this.bobAmt) * Math.min(1, dt * 8);
    this.bobT += dt * (6 + speed * 0.9);
    const bobS = ads ? 0.18 : 1;
    const bx = Math.sin(this.bobT) * 0.012 * this.bobAmt * bobS;
    const by = -Math.abs(Math.cos(this.bobT)) * 0.012 * this.bobAmt * bobS;

    // ADS geçişi (~0.18 sn)
    const adsTarget = ads && reloadK <= 0 ? 1 : 0;
    this.adsK += (adsTarget - this.adsK) * Math.min(1, dt * 14);
    const a = this.adsK;

    // Geri tepme toparlanması
    this.kick += (0 - this.kick) * Math.min(1, dt * 16);
    this.kickRot += (0 - this.kickRot) * Math.min(1, dt * 12);
    this.kickSide += (0 - this.kickSide) * Math.min(1, dt * 10);
    this.landK += (0 - this.landK) * Math.min(1, dt * 7);

    // Şarjör değiştirme: silah aşağı ve yana yatar, şarjör çıkıp girer
    const r = reloadK > 0 ? Math.sin(Math.min(1, reloadK) * Math.PI) : 0;
    const magOut = reloadK > 0 ? Math.max(0, Math.sin(Math.min(1, reloadK * 1.15) * Math.PI)) : 0;

    const pos = this.rig.position;
    pos.lerpVectors(this.hipPos, this.adsPos, a);
    pos.x += bx + this.swayX * (1 - a * 0.8);
    pos.y += by + this.swayY * (1 - a * 0.8) - r * 0.06 - this.landK * 0.025 - crouch * 0.01 * (1 - a);
    pos.z += this.kick * (1 - a * 0.5);
    this.rig.rotation.set(
      this.kickRot * (1 - a * 0.6) + r * 0.35 + this.swayY * 2,
      this.swayX * 2 + this.kickSide,
      r * 0.6 + bx * 2 + (1 - a) * 0.02,
    );
    this.mag.position.y = -0.06 - magOut * 0.22;
    this.mag.position.z = -0.06 + magOut * 0.05;
    this.mag.visible = magOut < 0.95;

    // Namlu ağzı ateşi
    this.flashT -= dt;
    const fOn = this.flashT > 0;
    this.flash.visible = fOn;
    this.flashLight.intensity = fOn ? 6 : 0;
  }
}
