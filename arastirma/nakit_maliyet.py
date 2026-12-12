"""Trend portföyü (M1): (1) BEKLE'de duran nakde faiz eklense yıllık getiri ne olur, (2) işlem maliyeti düşerse ne
olur. Kullanım: python nakit_maliyet.py gunluk_uzun.json.xz
Nakit faizi basit varsayımdır: o gün nakitte duran payı yıllık oran / 365 kadar kazanır (bileşik, günlük)."""
import sys

import numpy as np

import adaylar as A
from motor import Veri, calistir, ozet

V = Veri(sys.argv[1])
BAS, BIT = V.gun_index("2018-03-05"), V.n - 1
YARI = (BAS + BIT) // 2
W = A.m1(V)
yil = (BIT - BAS) / 365.25
print("Dönem", V.gun_tarih(BAS), "→", V.gun_tarih(BIT), f"({yil:.1f} yıl)")

g, islem, maruz = calistir(V, W, BAS, BIT, maruz_dizi=True)
nakit = 1 - maruz
print(f"\nPiyasada ortalama %{maruz.mean()*100:.1f}, nakitte %{nakit.mean()*100:.1f}; yılda ortalama {islem/yil:.1f} alım/satım")
yarilar = [(0, YARI - BAS), (YARI - BAS, len(g))]
print("Nakit oranı yarılar:", [f"%{nakit[a:b].mean()*100:.1f}" for a, b in yarilar])
print("Yıllara göre nakitte kalma:", {y: f"%{np.mean([nakit[k] for k in range(len(g)) if V.gun_tarih(BAS+1+k)[:4]==y])*100:.0f}"
                                     for y in sorted({V.gun_tarih(BAS+1+k)[:4] for k in range(len(g))})})

print("\n1) Nakde faiz (maliyet %0,15):")
for apy in (0.0, 0.02, 0.04, 0.06, 0.08):
    gg = g + nakit * ((1 + apy) ** (1 / 365) - 1)
    o = ozet(gg); o1, o2 = ozet(gg[:YARI - BAS]), ozet(gg[YARI - BAS:])
    print(f"  yıllık %{apy*100:.0f} faiz: yıllık getiri %{o['cagr']:.1f}  düşüş %{o['dd']:.1f}  yarılar %{o1['cagr']:.1f} / %{o2['cagr']:.1f}  toplam %{o['toplam']:.0f}")

print("\n2) İşlem maliyeti (taraf başına, faizsiz):")
for m in (0.0015, 0.0010, 0.00075, 0.0005, 0.0):
    gg, _, _ = calistir(V, W, BAS, BIT, maliyet=m)
    o = ozet(gg)
    print(f"  %{m*100:.3f}: yıllık getiri %{o['cagr']:.2f}  düşüş %{o['dd']:.1f}  toplam %{o['toplam']:.0f}")

print("\n3) İkisi birlikte (maliyet %0,075 + nakde %4 faiz):")
gg, _, mz = calistir(V, W, BAS, BIT, maliyet=0.00075, maruz_dizi=True)
gg = gg + (1 - mz) * (1.04 ** (1 / 365) - 1)
o = ozet(gg); print(f"  yıllık getiri %{o['cagr']:.1f}  düşüş %{o['dd']:.1f}  toplam %{o['toplam']:.0f}")
