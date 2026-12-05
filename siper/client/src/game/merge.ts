/**
 * ÇİZİM ÇAĞRISI AZALTMA: aynı gruptaki, aynı malzemeli, hareketsiz parçaları tek
 * bir mesh'te birleştirir.
 *
 * Silah modelleri onlarca küçük kutudan oluşur; her kutu ekran kartına ayrı bir
 * "çiz" komutu demektir (telefonda pahalı). Birleştirince görüntü birebir aynı
 * kalır, komut sayısı malzeme sayısına iner. Hareket eden alt gruplar (şarjör,
 * sürgü, bıçak ağzı) kendi içinde birleştirilir, yine ayrı hareket eder.
 */
import * as THREE from "three";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";

/**
 * `root` altındaki her grupta, alt nesnesi olmayan düz mesh'leri malzemeye göre birleştirir.
 * `keep`: birleştirilmeyecek (kodda ayrıca kullanılan) nesneler.
 */
export function mergeStatic(root: THREE.Object3D, keep: ReadonlySet<THREE.Object3D> = new Set()): void {
  const groups: THREE.Object3D[] = [];
  root.traverse((o) => { if (!(o as THREE.Mesh).isMesh) groups.push(o); });
  for (const g of groups) {
    const byMat = new Map<THREE.Material, THREE.Mesh[]>();
    for (const c of g.children) {
      const m = c as THREE.Mesh;
      if (!m.isMesh || (m as THREE.SkinnedMesh).isSkinnedMesh || m.children.length || keep.has(m) || Array.isArray(m.material)) continue;
      if (!m.geometry.index || !m.geometry.attributes.normal) continue;
      const list = byMat.get(m.material as THREE.Material) ?? [];
      list.push(m);
      byMat.set(m.material as THREE.Material, list);
    }
    for (const [mat, list] of byMat) {
      if (list.length < 2) continue;
      const geos: THREE.BufferGeometry[] = [];
      for (const m of list) {
        m.updateMatrix();
        const geo = m.geometry.clone();
        // Birleştirilecek geometrilerde aynı öznitelikler olmalı
        for (const name of Object.keys(geo.attributes)) if (!["position", "normal", "uv"].includes(name)) geo.deleteAttribute(name);
        geo.applyMatrix4(m.matrix);
        geos.push(geo);
      }
      if (!geos.every((x) => x.attributes.uv) && geos.some((x) => x.attributes.uv)) for (const x of geos) x.deleteAttribute("uv");
      const merged = mergeGeometries(geos, false);
      for (const x of geos) x.dispose();
      if (!merged) continue;
      const mesh = new THREE.Mesh(merged, mat);
      mesh.castShadow = list.some((m) => m.castShadow);
      mesh.receiveShadow = list.some((m) => m.receiveShadow);
      mesh.renderOrder = list[0].renderOrder;
      for (const m of list) g.remove(m);
      g.add(mesh);
    }
  }
}
