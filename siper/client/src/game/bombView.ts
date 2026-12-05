/**
 * BOMBA MODU GÖRÜNÜMÜ: A/B noktaları ve bomba.
 *
 * - Noktalar: yerde kırmızı-turuncu halka + havada büyük harf ("A", "B").
 *   Harf duvar arkasından da hafifçe görünür (yön bulmak için).
 * - Bomba: yerdeyken (düşmüş ya da kurulu) çizilir; kuruluyken kırmızı ışığı
 *   yanıp söner, patlamaya yaklaştıkça bip sesi hızlanır.
 *
 * Çalışırken yeni ışık eklenmez (telefonda shader yeniden derlenip takılmasın diye):
 * yanıp sönme parlak bir malzeme ve büyüyen bir parıltı sprite'ı ile yapılır.
 */
import * as THREE from "three";
import type { MapDef } from "@siper/shared/maps/index";
import { BOMB_DROPPED, BOMB_PLANTED, BOMB_TIMER_MS } from "@siper/shared/bomb";

/** Tuvale harf çizip sprite dokusu yapar. */
function letterTexture(letter: string): THREE.Texture {
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const g = c.getContext("2d")!;
  g.font = "900 96px system-ui, sans-serif";
  g.textAlign = "center";
  g.textBaseline = "middle";
  g.lineWidth = 10;
  g.strokeStyle = "rgba(0,0,0,0.65)";
  g.strokeText(letter, 64, 70);
  g.fillStyle = "#ffb347";
  g.fillText(letter, 64, 70);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/** Yumuşak, yuvarlak parıltı dokusu (kırmızı ışık için). */
function glowTexture(): THREE.Texture {
  const c = document.createElement("canvas");
  c.width = c.height = 64;
  const g = c.getContext("2d")!;
  const grd = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grd.addColorStop(0, "rgba(255,80,60,1)");
  grd.addColorStop(0.35, "rgba(255,40,30,0.55)");
  grd.addColorStop(1, "rgba(255,0,0,0)");
  g.fillStyle = grd;
  g.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}

export class BombView {
  private sites = new THREE.Group();
  private bomb = new THREE.Group();
  private led: THREE.MeshStandardMaterial;
  private glow: THREE.Sprite;
  private blinkT = 0;
  private lit = 0;
  /** Bip sesi çalınacak (Game ses sistemine iletir). */
  onBeep: ((x: number, y: number, z: number, urgent: boolean) => void) | null = null;

  constructor(private scene: THREE.Scene) {
    scene.add(this.sites);
    // Bomba: koyu gövde, üstünde tuş takımı ve kırmızı gösterge, yan tarafta kablolar
    const body = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.12, 0.22), new THREE.MeshStandardMaterial({ color: 0x2f3328, roughness: 0.8 }));
    body.position.y = 0.06;
    const pad = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.012, 0.1), new THREE.MeshStandardMaterial({ color: 0x9a9c94, roughness: 0.5 }));
    pad.position.set(-0.07, 0.126, 0);
    this.led = new THREE.MeshStandardMaterial({ color: 0x401010, emissive: 0xff2010, emissiveIntensity: 0.2, roughness: 0.3 });
    const screen = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.014, 0.06), this.led);
    screen.position.set(0.08, 0.127, 0.02);
    const wireMat = new THREE.MeshStandardMaterial({ color: 0xb02020, roughness: 0.6 });
    const wire = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.3, 6), wireMat);
    wire.rotation.z = Math.PI / 2;
    wire.position.set(0, 0.1, 0.115);
    const wire2 = wire.clone();
    wire2.material = new THREE.MeshStandardMaterial({ color: 0x2050c0, roughness: 0.6 });
    wire2.position.y = 0.075;
    this.bomb.add(body, pad, screen, wire, wire2);
    this.bomb.traverse((o) => { o.castShadow = true; });
    this.glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTexture(), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0 }));
    this.glow.position.set(0.08, 0.16, 0.02);
    this.glow.scale.setScalar(0.5);
    this.bomb.add(this.glow);
    this.bomb.visible = false;
    scene.add(this.bomb);
  }

  /** Harita kuruldu: bomba modundaysa noktaları çiz. */
  setMap(map: MapDef, active: boolean): void {
    for (const c of [...this.sites.children]) {
      c.removeFromParent();
      c.traverse((o) => {
        const m = o as THREE.Mesh;
        m.geometry?.dispose();
        const mat = m.material as THREE.Material & { map?: THREE.Texture };
        mat?.map?.dispose();
        mat?.dispose();
      });
    }
    this.bomb.visible = false;
    if (!active) return;
    (map.bombSites ?? []).forEach((s, i) => {
      const g = new THREE.Group();
      g.position.set(s.x, s.y + 0.03, s.z);
      const ring = new THREE.Mesh(
        new THREE.RingGeometry(s.r - 0.22, s.r, 48),
        new THREE.MeshBasicMaterial({ color: 0xff8a3d, transparent: true, opacity: 0.55, depthWrite: false, side: THREE.DoubleSide }),
      );
      ring.rotation.x = -Math.PI / 2;
      // İçi hafif boyalı (alan belli olsun)
      const fill = new THREE.Mesh(
        new THREE.CircleGeometry(s.r - 0.22, 48),
        new THREE.MeshBasicMaterial({ color: 0xff8a3d, transparent: true, opacity: 0.08, depthWrite: false }),
      );
      fill.rotation.x = -Math.PI / 2;
      const letter = new THREE.Sprite(new THREE.SpriteMaterial({ map: letterTexture(i === 0 ? "A" : "B"), transparent: true, depthWrite: false, depthTest: false, opacity: 0.85, fog: false }));
      letter.position.y = 3.4;
      letter.scale.setScalar(1.6);
      letter.renderOrder = 5;
      g.add(fill, ring, letter);
      this.sites.add(g);
    });
  }

  /** Ön ısıtma için (shader derlensin): bomba ve noktalar sahnede görünmez olsa da derlenir. */
  get root(): THREE.Object3D { return this.bomb; }

  /**
   * Her kare: bombanın yeri/durumu. `left`: kurulu bombanın patlamasına kalan ms.
   */
  update(dt: number, state: number, x: number, y: number, z: number, left: number): void {
    const show = state === BOMB_DROPPED || state === BOMB_PLANTED;
    this.bomb.visible = show;
    if (!show) { this.glow.material.opacity = 0; return; }
    this.bomb.position.set(x, y, z);
    if (state !== BOMB_PLANTED) {
      // Düşmüş bomba: ışık sönük, hafif döner (fark edilsin)
      this.bomb.rotation.y += dt * 0.8;
      this.led.emissiveIntensity = 0.15;
      this.glow.material.opacity = 0;
      return;
    }
    // Kurulu: kalan süre azaldıkça daha sık yanıp söner (1 sn → 0,12 sn)
    const k = Math.max(0, Math.min(1, left / BOMB_TIMER_MS));
    const interval = 0.12 + 0.88 * k * k;
    this.blinkT += dt;
    if (this.blinkT >= interval) {
      this.blinkT = 0;
      this.lit = 1;
      this.onBeep?.(x, y, z, left < 10000);
    }
    this.lit = Math.max(0, this.lit - dt * 7);
    this.led.emissiveIntensity = 0.3 + this.lit * 3;
    this.glow.material.opacity = this.lit;
    this.glow.scale.setScalar(0.35 + this.lit * 0.5);
  }
}
