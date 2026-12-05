# CREDITS: Kullanılan asset'ler ve lisansları

Oyunda kullanılan her model, doku, ses ve yazı tipi burada kaynağı ve lisansıyla listelenir.
Kural: Sadece lisansı açık olanlar (tercihen **CC0**) kullanılır. Gerçek marka logoları ve başka oyunlardan alınmış içerik kullanılmaz.

| Asset | Dosya (oyunda) | Kaynak | Yazar | Lisans | Değişiklik |
|---|---|---|---|---|---|
| Asphalt 02 (doku) | `client/public/tex/asphalt_*.jpg` | [polyhaven.com/a/asphalt_02](https://polyhaven.com/a/asphalt_02) | Rob Tuytel | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü (renk 512-1024, normal 512, ARM 256 px) |
| Concrete Floor Worn 001 (doku) | `client/public/tex/concrete_floor_*.jpg` | [polyhaven.com/a/concrete_floor_worn_001](https://polyhaven.com/a/concrete_floor_worn_001) | Dimitrios Savva, Rico Cilliers | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü (renk 512-1024, normal 512, ARM 256 px) |
| Corrugated Iron 02 (doku) | `client/public/tex/corrugated_*.jpg` | [polyhaven.com/a/corrugated_iron_02](https://polyhaven.com/a/corrugated_iron_02) | Jenelle van Heerden, Sergej Majboroda | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü (renk 512-1024, normal 512, ARM 256 px) |
| Concrete Block Wall (doku) | `client/public/tex/concrete_wall_*.jpg` | [polyhaven.com/a/concrete_block_wall](https://polyhaven.com/a/concrete_block_wall) | Charlotte Baglioni | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü (renk 512-1024, normal 512, ARM 256 px) |
| Brown Planks 03 (doku) | `client/public/tex/planks_*.jpg` | [polyhaven.com/a/brown_planks_03](https://polyhaven.com/a/brown_planks_03) | Rob Tuytel | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü (renk 512-1024, normal 512, ARM 256 px) |
| Container Side (doku) | `client/public/tex/container_*.jpg` | [polyhaven.com/a/container_side](https://polyhaven.com/a/container_side) | Dimitrios Savva | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü (renk 512-1024, normal 512, ARM 256 px); renk dokusu gri tonlandı (oyunda kırmızı/mavi/yeşil boyanıyor) |
| Brushed Concrete  (doku) | `client/public/tex/barrier_*.jpg` | [polyhaven.com/a/brushed_concrete](https://polyhaven.com/a/brushed_concrete) | Dario Barresi, Dimitrios Savva | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü (renk 512-1024, normal 512, ARM 256 px) |
| Metal Plate (doku) | `client/public/tex/metal_*.jpg` | [polyhaven.com/a/metal_plate](https://polyhaven.com/a/metal_plate) | Rob Tuytel | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü (renk 512-1024, normal 512, ARM 256 px) |
| Red Brick 03 (doku) | `client/public/tex/brick_*.jpg` | [polyhaven.com/a/red_brick_03](https://polyhaven.com/a/red_brick_03) | Rob Tuytel | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü |
| White Plaster 02 (doku) | `client/public/tex/plaster_*.jpg` | [polyhaven.com/a/white_plaster_02](https://polyhaven.com/a/white_plaster_02) | Rob Tuytel | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü; renk dokusu gri tonlandı (oyunda sıva renklerine boyanıyor) |
| Aerial Sand (doku) | `client/public/tex/sand_*.jpg` | [polyhaven.com/a/aerial_sand](https://polyhaven.com/a/aerial_sand) | Rob Tuytel | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü |
| Sandstone Blocks 08 (doku) | `client/public/tex/sandstone_*.jpg` | [polyhaven.com/a/sandstone_blocks_08](https://polyhaven.com/a/sandstone_blocks_08) | Rob Tuytel | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü |
| Sandstone Cracks (doku) | `client/public/tex/rock_*.jpg` | [polyhaven.com/a/sandstone_cracks](https://polyhaven.com/a/sandstone_cracks) | Rob Tuytel | CC0 1.0 | 1k JPG indirildi, telefona göre küçültüldü; oyunda kaya rengine boyanıyor |
| Animated Human (karakter modeli + boşta/yürüme/koşma/zıplama/ölüm animasyonları) | `client/public/models/soldier.glb` | [OpenGameArt: Animated Human by @Quaternius](https://opengameart.org/sites/default/files/Animated%20Human%20by%20%40Quaternius_0.zip) | Quaternius | CC0 1.0 | FBX → GLB dönüştürüldü (`tools/convert_character`), gereksiz animasyonlar atıldı; renkleri oyunda üretilen küçük bir palet dokusuyla boyanıyor (forma/ten seçimi). Kask, yelek ve botlar kodla ekleniyor |
| Silahlar (tüfek, tabanca, hafif makineli, pompalı, keskin nişancı, bıçak, el bombası), zırh yeleği, kask/yelek, cam, varil, kapı, merdiven, yağmur/kum efektleri ve tüm sesler | (kodla üretiliyor) | Bu projede yazıldı (orijinal tasarım, gerçek marka/model kopyası değil) | SİPER | Proje kodu | – |
| Uygulama simgesi | `client/public/icons/*` | Bu projede çizildi (`PIL` ile) | SİPER | Proje kodu | – |

## Yazılım kütüphaneleri

| Kütüphane | Lisans |
|---|---|
| Three.js | MIT |
| Colyseus | MIT |
| Vite | MIT |
| Express | MIT |
| esbuild | MIT |

## Planlanan kaynaklar (henüz indirilmedi)
- Poly Haven (https://polyhaven.com): CC0 modeller, HDRI (dokular yukarıda kullanılıyor)
- ambientCG (https://ambientcg.com): CC0 dokular
- Quaternius (https://quaternius.com): Universal Base Characters ve Universal Animation Library, CC0
- itch.io "Free CC0 Guns & Explosives Pack" (https://3dmodelscc0.itch.io/free-cc0-guns-explosives-pack): CC0
- OpenGameArt (https://opengameart.org): yalnızca CC0 etiketli modeller ve sesler

Arena önizleme resimleri (`client/public/maps/*.jpg`) oyunun kendi motoruyla, kendi haritalarımızdan çekildi.

Dokuları yeniden indirmek için: `python3 -I tools/fetch_textures.py <indirme-klasörü> client/public/tex` (kaynak ve yazarlar `client/public/tex/textures.json` dosyasına da yazılır).
