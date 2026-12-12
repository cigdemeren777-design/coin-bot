"""Ön kayıt DIŞI tanı (karar vermez): A6 modeli patlamayı başlamadan mı görüyor, başladıktan sonra mı? Çıkış
değişince ne olur? patlama.py'nin değişkenlerini kullanır."""
import sys
import numpy as np
exec(open("patlama.py").read().split("rng = np.random.default_rng(7)")[0])
rng = np.random.default_rng(7)
sinyal = np.zeros((S, N), bool)
for Y in YILLAR:
    test = gecerli & (yil[None, :] == Y)
    egt = gecerli & (np.arange(N)[None, :] + K < np.argmax(yil >= Y))
    ei = np.where(egt)
    if len(ei[0]) > 300_000:
        j = rng.choice(len(ei[0]), 300_000, replace=False); ei = (ei[0][j], ei[1][j])
    tahmin, _ = lojistik(X_(ei), olay[ei].astype(float))
    es = np.quantile(tahmin(X_(ei)), 0.99)
    ti = np.where(test); pt = tahmin(X_(ti)); m = pt >= es
    sinyal[ti[0][m], ti[1][m]] = True
ks, ts = np.where(sinyal)
print("A6 sinyal", len(ks), "isabet %", round(olay[ks, ts].mean() * 100, 1))
zaten = v1[ks, ts] >= 3
print(f"Sinyal günü hacmi zaten ≥3× ortanca: %{zaten.mean()*100:.0f}; o gün getirisi ortanca %{np.nanmedian(r1[ks,ts])*100:.1f}")
for ad, mm in (("zaten hareketli (hacim ≥3×)", zaten), ("henüz sakin (hacim <3×)", ~zaten)):
    print(f"  {ad}: {mm.sum()} sinyal, isabet %{olay[ks[mm], ts[mm]].mean()*100:.1f}")
sakin = gecerli & (v1 < 3) & (np.abs(r1) < 0.05)
print(f"Taban (tüm), (sakin günler): %{olay[gecerli & (yil[None,:]>=2019)].mean()*100:.1f}, %{olay[sakin & (yil[None,:]>=2019)].mean()*100:.1f}")
# 3 günlük yol: önce -10 mu +20 mi, stopsuz getiri
def yol(k, t):
    g = C[k, t]; dip, tepe = 0, 0; once = None
    for d in range(1, K + 1):
        j = t + d
        if j >= N or np.isnan(C[k, j]): return None
        lo, hi = L[k, j] / g - 1, H[k, j] / g - 1
        if once is None:
            if lo <= -0.10: once = "stop"
            elif hi >= 0.20: once = "hedef"
        dip, tepe = min(dip, lo), max(tepe, hi)
    return once, C[k, t + K] / g - 1, dip, tepe
R = [yol(k, t) for k, t in zip(ks, ts)]; R = [r for r in R if r]
once = np.array([r[0] or "yok" for r in R]); son = np.array([r[1] for r in R]); dip = np.array([r[2] for r in R]); tepe = np.array([r[3] for r in R])
print(f"\nA6 sinyallerinden sonraki 3 gün ({len(R)}): önce +%20: %{(once=='hedef').mean()*100:.0f}, önce −%10: %{(once=='stop').mean()*100:.0f}, hiçbiri %{(once=='yok').mean()*100:.0f}")
print(f"  3 gün sonu getiri ortalama %{son.mean()*100:+.1f}, ortanca %{np.median(son)*100:+.1f}; en derin düşüş ortanca %{np.median(dip)*100:.1f}; en yüksek ortanca %{np.median(tepe)*100:+.1f}")
for st, hd in ((0.10, 0.20), (0.20, 0.20), (0.20, 0.40), (None, None), (0.30, 0.50)):
    net = []
    for k, t in zip(ks, ts):
        g = C[k, t]; r = None
        for d in range(1, K + 1):
            j = t + d
            if j >= N or np.isnan(C[k, j]): break
            if st and L[k, j] <= g * (1 - st): r = -st; break
            if hd and H[k, j] >= g * (1 + hd): r = hd; break
            r_son = C[k, j] / g - 1
        if r is None:
            j2 = min(t + K, N - 1)
            while j2 > t and np.isnan(C[k, j2]): j2 -= 1
            r = C[k, j2] / g - 1
        net.append(r - 0.003)
    net = np.array(net)
    print(f"  stop {st} hedef {hd}: net ort %{net.mean()*100:+.2f}, kârlı %{(net>0).mean()*100:.0f}")
