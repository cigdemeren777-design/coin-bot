#!/usr/bin/env python3
"""
Poly Haven'dan (CC0) PBR dokuları indirir ve telefona uygun boyuta küçültür.

Kullanım:
    python3 -I tools/fetch_textures.py <indirme-klasörü> <çıktı-klasörü>

- İndirilen ham dosyalar ayrı bir klasöre (indirme-klasörü) konur.
- Çıktı: <ad>_d.jpg (renk), <ad>_n.jpg (normal, OpenGL), <ad>_a.jpg (AO/pürüz/metal)
- Kaynak ve lisans bilgisi <çıktı-klasörü>/textures.json dosyasına yazılır
  (CREDITS.md bunu kullanır).
"""
import json
import os
import sys
import urllib.request

from PIL import Image

API = "https://api.polyhaven.com"

# (Poly Haven adı, oyundaki kısa ad, renk dokusu boyutu, gri tonlamaya çevir?)
# Gri tonlanan doku oyunda renklendirilir (ör. konteyner: kırmızı/mavi/yeşil).
TEXTURES = [
    ("asphalt_02", "asphalt", 1024, False),
    ("concrete_floor_worn_001", "concrete_floor", 1024, False),
    ("corrugated_iron_02", "corrugated", 1024, False),
    ("concrete_block_wall", "concrete_wall", 512, False),
    ("brown_planks_03", "planks", 512, False),
    ("container_side", "container", 1024, True),
    ("brushed_concrete", "barrier", 512, False),
    ("metal_plate", "metal", 512, False),
    # Şehir ve Çöl arenaları
    ("red_brick_03", "brick", 512, False),
    ("white_plaster_02", "plaster", 512, True),
    ("aerial_sand", "sand", 1024, False),
    ("sandstone_blocks_08", "sandstone", 512, False),
    ("sandstone_cracks", "rock", 512, False),
]
NORMAL_SIZE = 512
ARM_SIZE = 256


def get_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "siper-asset-fetcher/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def download(url: str, dest: str) -> None:
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return
    req = urllib.request.Request(url, headers={"User-Agent": "siper-asset-fetcher/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        f.write(r.read())


def resize_save(src: str, dest: str, size: int, quality: int, gray: bool = False) -> None:
    with Image.open(src) as im:
        im = im.convert("RGB")
        if gray:
            # Parlaklığı koru, rengi at; ortalamayı ~170'e çek ki renklendirme koyu kalmasın.
            g = im.convert("L")
            mean = sum(i * c for i, c in enumerate(g.histogram())) / (g.width * g.height)
            k = 170.0 / max(mean, 1.0)
            im = g.point(lambda v: min(255, int(v * k))).convert("RGB")
        if im.width != size:
            im = im.resize((size, size), Image.LANCZOS)
        im.save(dest, "JPEG", quality=quality, optimize=True, progressive=True)


def main() -> None:
    raw_dir, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    credits = []
    for ph_name, short, diff_size, gray in TEXTURES:
        info = get_json(f"{API}/info/{ph_name}")
        files = get_json(f"{API}/files/{ph_name}")
        maps = {"d": "Diffuse", "n": "nor_gl", "a": "arm"}
        for suffix, key in maps.items():
            url = files[key]["1k"]["jpg"]["url"]
            raw = os.path.join(raw_dir, f"{ph_name}_{suffix}.jpg")
            download(url, raw)
            dest = os.path.join(out_dir, f"{short}_{suffix}.jpg")
            if suffix == "d":
                resize_save(raw, dest, diff_size, 80, gray)
            elif suffix == "n":
                resize_save(raw, dest, NORMAL_SIZE, 88)
            else:
                resize_save(raw, dest, ARM_SIZE, 85)
        authors = ", ".join(info.get("authors", {}).keys())
        credits.append({
            "file": f"tex/{short}_*.jpg",
            "name": info.get("name", ph_name),
            "source": f"https://polyhaven.com/a/{ph_name}",
            "author": authors,
            "license": "CC0 1.0",
        })
        print(f"{short:16s} <- {ph_name} ({authors})")
    with open(os.path.join(out_dir, "textures.json"), "w", encoding="utf-8") as f:
        json.dump(credits, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
