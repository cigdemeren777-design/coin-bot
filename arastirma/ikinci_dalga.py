"""Ön kayıt: arastirma/patlama_onkayit.md (Ek C) — patlama sonrası tutunan coinler sonraki ayda yükseliyor mu?
Kullanım: python ikinci_dalga.py gunluk_uzun.json.xz"""
import numpy as np
exec(open("patlama.py").read().split("def islem_sonucu")[0])
STOP2, GUN = 0.20, 30
sma50 = np.full((S, N), np.nan)
for k in range(S):
    sma50[k] = kayan(C[k], 50, np.mean)
with np.errstate(all="ignore"):
    ust = C > sma50
btc_ust = np.broadcast_to(ust[b], (S, N))
yil = np.array([int(V.gun_tarih(i)[:4]) for i in range(N)])


def sinyaller(w, kosul_trend=False):
    m = np.zeros((S, N), bool)
    for k in range(S):
        for e in np.where(pg[k] & (yas[k] >= 60))[0]:
            j = e + w
            if j >= N or np.isnan(C[k, j]) or np.isnan(C[k, e - 1]):
                continue
            if C[k, j] >= 1.15 * C[k, e - 1] and (not kosul_trend or (ust[k, j] and btc_ust[k, j])):
                m[k, j] = True
    return m


def islem(k, t, gec=0):
    e = t + gec
    if e >= N or np.isnan(C[k, e]):
        return None, None
    g, son = C[k, e], e
    for d in range(1, GUN + 1):
        j = e + d
        if j >= N or np.isnan(C[k, j]):
            break
        son = j
        if L[k, j] <= g * (1 - STOP2):
            return -STOP2 - 0.003, j
    return C[k, son] / g - 1 - 0.003, son


rng = np.random.default_rng(11)
taban_m = (yas >= 60) & ~np.isnan(C) & (rng.random((S, N)) < 0.01)
adaylar = {"C1 7 gün tutunma": sinyaller(7), "C2 14 gün tutunma": sinyaller(14), "C3 C1 + trend": sinyaller(7, True),
           "kıyas: rastgele": taban_m}
test = (yil[None, :] >= 2019)
sonuc = {}
for ad, m in adaylar.items():
    m = m & test
    net, gun, netg = [], [], []
    for k in np.unique(np.where(m)[0]):
        serbest = -1
        for t in np.where(m[k])[0]:
            if t <= serbest or t + 1 >= N:
                continue
            r, cik = islem(k, t)
            if r is None:
                continue
            rg, _ = islem(k, t, 1)
            net.append(r); gun.append(t); netg.append(np.nan if rg is None else rg)
            serbest = cik
    sonuc[ad] = (np.array(net), np.array(gun), np.array(netg))
taban_ort = sonuc["kıyas: rastgele"][0].mean()
print("\nAday | işlem | net/işlem% | ortanca% | kârlı% | yıllar | gün ort% | gün | en iyi 10 gün hariç toplam% | 1 gün geç% | GEÇTİ?")
for ad, (net, gun, netg) in sonuc.items():
    yy = yil[gun]
    ynet = {Y: net[yy == Y].mean() for Y in range(2019, 2027) if (yy == Y).any()}
    gl = np.unique(gun)
    gort = np.array([net[gun == g_].mean() for g_ in gl]); gtop = np.array([net[gun == g_].sum() for g_ in gl])
    en10 = net.sum() - np.sort(gtop)[-10:].sum()
    sart = [net.mean() >= 0.03 and net.mean() - taban_ort >= 0.03, sum(1 for v in ynet.values() if v > 0) >= 6,
            gort.mean() > 0 and len(gl) >= 100, en10 > 0, np.nanmean(netg) > 0]
    print(f"{ad:20s} | {len(net):5d} | {net.mean()*100:+.2f} | {np.median(net)*100:+.2f} | {(net>0).mean()*100:.0f} | "
          + " ".join(f"{Y % 100}:{v*100:+.0f}" for Y, v in ynet.items())
          + f" | {gort.mean()*100:+.2f} | {len(gl)} | {en10*100:+.0f} | {np.nanmean(netg)*100:+.2f} | "
          + ("EVET" if all(sart) and not ad.startswith("kıyas") else "hayır " + "".join("✓" if x else "✗" for x in sart)), flush=True)
