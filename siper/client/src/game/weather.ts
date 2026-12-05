/**
 * HAVA EFEKTLERİ: yağmur çizgileri ve kum fırtınası tozu.
 *
 * Parçacıklar kameranın çevresindeki bir kutuda yaşar; hareketleri tamamen
 * ekran kartında (vertex shader) hesaplanır: her karede yalnızca zaman ve
 * kamera konumu gönderilir, işlemciye yük binmez. Kutudan çıkan parçacık
 * öbür yandan geri girer (mod ile sarma), böylece hiç bitmez.
 *
 * Gökyüzü/sis/ışık değişimi haritanın temasındadır (bkz. weatherTheme).
 */
import * as THREE from "three";
import { WEATHER_RAIN, WEATHER_SAND } from "@siper/shared/weather";

/** Ortak sarma kodu: taban konumu zamanla kaydır, kameranın etrafındaki kutuya sar. */
const WRAP = /* glsl */ `
  uniform float uTime;
  uniform vec3 uCam;
  uniform vec3 uBox;
  uniform vec3 uVel;
  vec3 wrapPos(vec3 base, vec3 vel) {
    vec3 p = base + vel * uTime;
    return mod(p - uCam + uBox * 0.5, uBox) + uCam - uBox * 0.5;
  }
`;

const RAIN_VS = /* glsl */ `
  ${WRAP}
  attribute float tip;
  uniform float uLen;
  varying float vA;
  void main() {
    vec3 p = wrapPos(position, uVel);
    // Çizginin üst ucu: hız yönünün tersine uzanır (düşen damla izi)
    p -= normalize(uVel) * uLen * tip;
    vec4 mv = viewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    // Uzaktaki ve en yakındaki damlalar silikleşir
    float d = -mv.z;
    vA = smoothstep(0.3, 1.5, d) * (1.0 - smoothstep(10.0, 17.0, d)) * mix(1.0, 0.35, tip);
  }
`;

const RAIN_FS = /* glsl */ `
  uniform vec3 uColor;
  uniform float uOpacity;
  varying float vA;
  void main() { gl_FragColor = vec4(uColor, uOpacity * vA); }
`;

const SAND_VS = /* glsl */ `
  ${WRAP}
  uniform float uSize;
  uniform float uScale;
  attribute float seed;
  varying float vA;
  void main() {
    // Rüzgârla sürüklenme + her taneye kendi girdabı
    vec3 vel = uVel * (0.7 + seed * 0.6);
    vec3 p = wrapPos(position, vel);
    p.y += sin(uTime * 1.3 + seed * 40.0) * 0.35;
    p.x += cos(uTime * 0.9 + seed * 25.0) * 0.4;
    vec4 mv = viewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * mv;
    float d = max(0.3, -mv.z);
    gl_PointSize = uSize * (0.5 + seed) * uScale / d;
    vA = smoothstep(0.4, 2.0, d) * (1.0 - smoothstep(12.0, 20.0, d));
  }
`;

const SAND_FS = /* glsl */ `
  uniform vec3 uColor;
  uniform float uOpacity;
  varying float vA;
  void main() {
    vec2 c = gl_PointCoord - 0.5;
    float r = dot(c, c) * 4.0;
    if (r > 1.0) discard;
    gl_FragColor = vec4(uColor, uOpacity * vA * (1.0 - r));
  }
`;

export class WeatherView {
  private obj: THREE.Object3D | null = null;
  private mat: THREE.ShaderMaterial | null = null;
  private time = 0;

  /**
   * @param weather 0 açık, 1 yağmur, 2 kum fırtınası
   * @param low düşük kalite: daha az parçacık
   */
  constructor(private scene: THREE.Scene, readonly weather: number, low: boolean) {
    if (weather === WEATHER_RAIN) this.buildRain(low ? 700 : 1600);
    else if (weather === WEATHER_SAND) this.buildSand(low ? 900 : 2200);
    if (this.obj) {
      this.obj.frustumCulled = false;
      this.obj.renderOrder = 3;
      scene.add(this.obj);
    }
  }

  private buildRain(n: number): void {
    const box = new THREE.Vector3(30, 18, 30);
    const pos = new Float32Array(n * 6), tip = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) {
      const x = Math.random() * box.x, y = Math.random() * box.y, z = Math.random() * box.z;
      pos.set([x, y, z, x, y, z], i * 6);
      tip[i * 2 + 1] = 1;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geo.setAttribute("tip", new THREE.BufferAttribute(tip, 1));
    this.mat = new THREE.ShaderMaterial({
      vertexShader: RAIN_VS,
      fragmentShader: RAIN_FS,
      transparent: true,
      depthWrite: false,
      uniforms: {
        uTime: { value: 0 }, uCam: { value: new THREE.Vector3() }, uBox: { value: box },
        // Hafif eğik yağış (rüzgâr)
        uVel: { value: new THREE.Vector3(1.2, -14, 0.6) },
        uLen: { value: 0.55 },
        uColor: { value: new THREE.Color(0xc4d0dc) },
        uOpacity: { value: 0.42 },
      },
    });
    this.obj = new THREE.LineSegments(geo, this.mat);
  }

  private buildSand(n: number): void {
    const box = new THREE.Vector3(36, 12, 36);
    const pos = new Float32Array(n * 3), seed = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      pos.set([Math.random() * box.x, Math.random() * box.y, Math.random() * box.z], i * 3);
      seed[i] = Math.random();
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geo.setAttribute("seed", new THREE.BufferAttribute(seed, 1));
    this.mat = new THREE.ShaderMaterial({
      vertexShader: SAND_VS,
      fragmentShader: SAND_FS,
      transparent: true,
      depthWrite: false,
      uniforms: {
        uTime: { value: 0 }, uCam: { value: new THREE.Vector3() }, uBox: { value: box },
        uVel: { value: new THREE.Vector3(11, 0.4, 3.5) },
        uSize: { value: 0.08 },
        uScale: { value: 400 },
        uColor: { value: new THREE.Color(0xe8c896) },
        uOpacity: { value: 0.7 },
      },
    });
    this.obj = new THREE.Points(geo, this.mat);
  }

  /** Ekran yüksekliği (piksel) değişince toz tanelerinin boyu. */
  setScale(heightPx: number, fovDeg: number): void {
    if (this.mat?.uniforms.uScale) this.mat.uniforms.uScale.value = heightPx / (2 * Math.tan((fovDeg * Math.PI) / 360));
  }

  update(dt: number, cam: THREE.Vector3): void {
    if (!this.mat) return;
    // Zaman çok büyüyünce float hassasiyeti bozulmasın diye sar (~16 dakikada bir tek karelik sıçrama)
    this.time = (this.time + dt) % 1000;
    this.mat.uniforms.uTime.value = this.time;
    this.mat.uniforms.uCam.value.copy(cam);
  }

  dispose(): void {
    if (!this.obj) return;
    this.scene.remove(this.obj);
    (this.obj as THREE.Mesh).geometry.dispose();
    this.mat?.dispose();
    this.obj = null;
  }
}
