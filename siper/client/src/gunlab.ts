/**
 * YALNIZ GELİŞTİRME: silah modellerini yakından görmek için test sayfası (gunlab.html).
 * Oyuna dahil değildir (derlemede yalnız index.html paketlenir).
 * ?id=0..5 silah, ?view=side|vm|top|front, ?lo=1 düşük ayrıntı.
 */
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { GunMats } from "./game/guns/kit.ts";
import { buildModel } from "./game/guns/models.ts";
import { applyCamo } from "./game/guns/camo.ts";
import { ViewModel } from "./game/viewmodel.ts";

const q = new URLSearchParams(location.search);
const id = Number(q.get("id") ?? 0), view = q.get("view") ?? "side", lo = q.get("lo") === "1";
const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(devicePixelRatio);
renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x8a9099);
const pm = new THREE.PMREMGenerator(renderer);
scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.8;
const key = new THREE.DirectionalLight(0xfff0d8, 2.2);
key.position.set(0.5, 1, 0.3);
scene.add(key, new THREE.HemisphereLight(0xcfe0ff, 0x4a4238, 1.1));
const mats = new GunMats();
const gun = buildModel(id, mats, lo);
// ?camo=N: kaplamalı görünüm
const camo = Number(q.get("camo") ?? 0);
applyCamo(gun.root, mats, camo);
scene.add(gun.root);
const box = new THREE.Box3().setFromObject(gun.root);
const c = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3());
const cam = new THREE.PerspectiveCamera(30, innerWidth / innerHeight, 0.01, 20);
const d = Math.max(size.z, size.y * 2) * 1.05;
if (view === "side") cam.position.set(c.x + d, c.y, c.z);
else if (view === "left") cam.position.set(c.x - d, c.y, c.z);
else if (view === "top") cam.position.set(c.x + d * 0.5, c.y + d * 0.8, c.z + d * 0.2);
else if (view === "front") cam.position.set(c.x + d * 0.35, c.y + d * 0.15, c.z - d * 0.9);
else { cam.position.set(-0.12, 0.13, 0.42); cam.fov = 54; cam.updateProjectionMatrix(); }
cam.lookAt(view === "vm" ? new THREE.Vector3(0.0, 0.0, -0.2) : c);
let tris = 0;
gun.root.traverse((o) => { const g = (o as THREE.Mesh).geometry; if (g) tris += (g.index ? g.index.count : g.attributes.position.count) / 3; });
renderer.render(scene, cam);
document.title = `tris ${Math.round(tris)}`;
if (view === "fp" || view === "ads") {
  // Oyundaki birinci şahıs görünümü (telefon ekran oranı)
  const vm = new ViewModel();
  vm.scene.environment = scene.environment;
  vm.scene.background = new THREE.Color(0x9aa3ad);
  if (q.get("fov")) vm.camera.fov = Number(q.get("fov"));
  vm.resize(innerWidth / innerHeight);
  vm.setCamo(camo);
  vm.setWeapon(id, true);
  const gv = (vm as unknown as { gun: { yaw: number; roll: number } }).gun;
  if (q.get("yaw")) gv.yaw = Number(q.get("yaw"));
  if (q.get("roll")) gv.roll = Number(q.get("roll"));
  const hp = q.get("hip");
  if (hp) (vm as unknown as { gun: { hip: THREE.Vector3 } }).gun.hip.set(...(hp.split(",").map(Number) as [number, number, number]));
  if (q.get("throw")) { for (let i = 0; i < 30; i++) vm.update(1 / 60, 0, 0, 0, true, false, 0, 0); vm.throwAnim(); }
  if (q.get("inspect")) { for (let i = 0; i < 30; i++) vm.update(1 / 60, 0, 0, 0, true, false, 0, 0); vm.inspect(); }
  const frames = Number(q.get("frames") ?? 60);
  for (let i = 0; i < frames; i++) vm.update(1 / 60, 0, 0, 0, true, view === "ads", Number(q.get("reload") ?? 0), 0);
  renderer.render(vm.scene, vm.camera);
}
document.body.dataset.ready = "1";
