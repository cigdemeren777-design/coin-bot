/**
 * ÖN ISITMA: takılmaları (kasma) önler.
 *
 * WebGL'de bir malzeme ilk kez ekrana geldiğinde shader'ı derlenir ve dokuları
 * ekran kartına yüklenir; bu, telefonda 50–300 ms'lik donmaya yol açar (ilk el
 * bombası, ilk kan efekti, ilk silah değiştirme, ilk karakter...). Burada
 * harita yüklenirken, görünmeyen nesneler de dahil hepsi bir kez derlenir ve
 * dokular yüklenir. Görüntüye hiçbir etkisi yoktur.
 */
import * as THREE from "three";

/** Sahnedeki tüm (gizli dahil) nesnelerin shader'larını derler, dokularını yükler. */
export async function prewarmScene(renderer: THREE.WebGLRenderer, scene: THREE.Object3D, camera: THREE.Camera): Promise<void> {
  // Gizli nesneler derlenmez: kısa süre görünür yap (derleme eşzamanlı başlar, hemen geri alınır)
  const hidden: THREE.Object3D[] = [];
  scene.traverse((o) => { if (!o.visible) { o.visible = true; hidden.push(o); } });
  const textures = new Set<THREE.Texture>();
  scene.traverse((o) => {
    const mat = (o as THREE.Mesh).material as THREE.Material | THREE.Material[] | undefined;
    if (!mat) return;
    for (const m of Array.isArray(mat) ? mat : [mat]) {
      for (const v of Object.values(m)) if ((v as THREE.Texture)?.isTexture) textures.add(v as THREE.Texture);
      const u = (m as THREE.ShaderMaterial).uniforms;
      if (u) for (const k in u) if ((u[k].value as THREE.Texture)?.isTexture) textures.add(u[k].value as THREE.Texture);
    }
  });
  let done: Promise<unknown> = Promise.resolve();
  try {
    done = renderer.compileAsync(scene, camera, scene instanceof THREE.Scene ? scene : null);
  } finally {
    for (const o of hidden) o.visible = false;
  }
  for (const t of textures) { try { renderer.initTexture(t); } catch { /* yüklenemeyen doku: atla */ } }
  await done.catch(() => {});
}
