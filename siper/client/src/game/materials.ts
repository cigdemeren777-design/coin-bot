/**
 * MALZEMELER
 *
 * Harita malzemesi (Mat) → PBR malzeme (Poly Haven CC0 dokuları).
 * Her doku üçlüsü: renk (_d), normal (_n), AO/pürüz/metal (_a, "ARM").
 * Dokular dünya koordinatına göre döşenir; `size` dokunun gerçek dünyadaki
 * boyutu (metre), böylece tuğla/oluklu sac gerçek ölçüsünde görünür.
 */
import * as THREE from "three";
import { Mat } from "@siper/shared/maps/index";

interface TexDef {
  /** Dosya adı öneki (public/tex/<file>_d.jpg ...). */
  file: string;
  /** Dokunun dünyadaki kenar uzunluğu (m). */
  size: number;
}

const TEX: Record<string, TexDef> = {
  asphalt: { file: "asphalt", size: 3 },
  concreteFloor: { file: "concrete_floor", size: 3 },
  corrugated: { file: "corrugated", size: 2.7 },
  concreteWall: { file: "concrete_wall", size: 2 },
  planks: { file: "planks", size: 1 },
  container: { file: "container", size: 1.94 },
  barrier: { file: "barrier", size: 2.5 },
  metal: { file: "metal", size: 0.5 },
};

interface MatDef {
  tex: keyof typeof TEX;
  color?: number | [number, number, number];
  roughness?: number;
  metalness?: number;
  /** Normal haritasının şiddeti. */
  normal?: number;
}

/** Harita malzemesi → doku + renk tonu. */
const MAT_DEFS: Record<Mat, MatDef> = {
  [Mat.Asphalt]: { tex: "asphalt", normal: 0.8 },
  [Mat.ConcreteFloor]: { tex: "concreteFloor", normal: 0.7 },
  [Mat.Corrugated]: { tex: "corrugated", color: [1.15, 1.18, 1.2], metalness: 0.3, normal: 1 },
  [Mat.ConcreteWall]: { tex: "concreteWall", color: [1.45, 1.42, 1.38], normal: 1 },
  [Mat.Wood]: { tex: "planks", color: 0xc9a77a, normal: 1 },
  [Mat.ContainerRed]: { tex: "container", color: 0xa8382c, metalness: 0.45, roughness: 0.65 },
  [Mat.ContainerBlue]: { tex: "container", color: 0x2f5f8f, metalness: 0.45, roughness: 0.65 },
  [Mat.ContainerGreen]: { tex: "container", color: 0x4f7a3c, metalness: 0.45, roughness: 0.65 },
  [Mat.Barrier]: { tex: "barrier", color: 0xe6e1d6, normal: 0.8 },
  [Mat.Metal]: { tex: "metal", color: [1.7, 1.85, 2.2], metalness: 0.35, roughness: 0.7, normal: 1 },
  [Mat.Roof]: { tex: "corrugated", color: 0x9aa2a8, metalness: 0.3, normal: 1 },
};

export interface MaterialSet {
  /** Mat kimliği → malzeme. */
  byMat: Map<Mat, THREE.MeshStandardMaterial>;
  /** Mat kimliği → doku dünya boyutu (UV ölçeği için). */
  texSize: Map<Mat, number>;
}

/**
 * Tüm dokuları yükler. `onProgress(0..1)` yükleme çubuğu için.
 * Düşük kalitede normal/ARM haritaları atlanır (daha az bellek, daha hızlı).
 */
export async function loadMaterials(
  renderer: THREE.WebGLRenderer,
  lowQuality: boolean,
  onProgress: (k: number) => void,
): Promise<MaterialSet> {
  const manager = new THREE.LoadingManager();
  manager.onProgress = (_url, loaded, total) => onProgress(total ? loaded / total : 1);
  const loader = new THREE.TextureLoader(manager);
  const maxAniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const base = import.meta.env.BASE_URL + "tex/";

  const cache = new Map<string, Promise<THREE.Texture>>();
  const load = (name: string, srgb: boolean): Promise<THREE.Texture> => {
    let p = cache.get(name);
    if (!p) {
      p = loader.loadAsync(base + name).then((t) => {
        t.wrapS = t.wrapT = THREE.RepeatWrapping;
        t.anisotropy = maxAniso;
        t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
        return t;
      });
      cache.set(name, p);
    }
    return p;
  };

  const byMat = new Map<Mat, THREE.MeshStandardMaterial>();
  const texSize = new Map<Mat, number>();
  const jobs: Promise<void>[] = [];
  for (const key of Object.keys(MAT_DEFS)) {
    const mat = Number(key) as Mat;
    const def = MAT_DEFS[mat];
    const td = TEX[def.tex];
    texSize.set(mat, td.size);
    // Renk > 1 olabilir: koyu dokuları aydınlatmak için (doğrusal çarpan)
    const color = Array.isArray(def.color) ? new THREE.Color(...def.color) : new THREE.Color(def.color ?? 0xffffff);
    const m = new THREE.MeshStandardMaterial({
      color,
      roughness: def.roughness ?? 1,
      metalness: def.metalness ?? 0,
    });
    byMat.set(mat, m);
    jobs.push(
      (async () => {
        m.map = await load(`${td.file}_d.jpg`, true);
        if (!lowQuality) {
          const [n, a] = await Promise.all([load(`${td.file}_n.jpg`, false), load(`${td.file}_a.jpg`, false)]);
          m.normalMap = n;
          m.normalScale.setScalar(def.normal ?? 1);
          // ARM: R = ortam kapanması, G = pürüzlülük (B = metalik; kullanılmıyor,
          // boyalı yüzeylerde sabit metalik değer daha doğal duruyor)
          m.aoMap = a;
          m.aoMapIntensity = 0.8;
          m.roughnessMap = a;
        }
        m.needsUpdate = true;
      })(),
    );
  }
  await Promise.all(jobs);
  onProgress(1);
  return { byMat, texSize };
}
