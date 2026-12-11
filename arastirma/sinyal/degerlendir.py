# Ön kayıt: /home/user/coin-bot/arastirma/sinyal_onkayit.md — adayları sınama dönemlerinde değerlendirir
import sys
import numpy as np
H = 3600_000
z = np.load(sys.argv[1])
T, s, F, guclu, katlar = z["T"], z["s"], z["F"], z["guclu"], z["katlar"]
O = {k: z[k] for k in ("e1", "e2", "e1g", "e2g", "hit", "sure1", "sure2")}
FEAT = ["p6", "p24", "p72", "p168", "b24", "b72", "hacim", "tepe7", "dip24", "atr", "ct", "bt"]
fi = {a: i for i, a in enumerate(FEAT)}
gecerli = ~np.isnan(O["e1"])
rng = np.random.default_rng(1)

def islemler(maske, cikis):
    """Bir coinde aynı anda tek işlem: işlem bitene kadar yeni giriş yok. Dönüş: seçilen nokta indeksleri."""
    idx = np.where(maske & gecerli)[0]
    idx = idx[np.lexsort((T[idx], s[idx]))]
    sure = O["sure1" if cikis == "e1" else "sure2"]
    out, son_s, serbest = [], -1, -1
    for i in idx:
        if s[i] != son_s:
            son_s, serbest = s[i], -1
        if T[i] < serbest:
            continue
        out.append(i); serbest = T[i] + sure[i] * H
    return np.array(out, dtype=np.int64)

def ozet(ix, cikis):
    if len(ix) == 0:
        return None
    r = O[cikis][ix]; gun = T[ix] // (24 * H)
    gunler = np.unique(gun)
    gun_ort = np.array([r[gun == g_].mean() for g_ in gunler])
    return {"n": len(ix), "net": r.mean(), "kaz": (r > 0).mean() * 100, "hit": np.nanmean(O["hit"][ix]) * 100,
            "gec": np.nanmean(O[cikis + "g"][ix]), "gun": len(gunler), "gun_ort": gun_ort.mean()}

def lojistik(X, y, l2=1.0, adim=300):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Xs = np.column_stack([np.ones(len(X)), (X - mu) / sd])
    w = np.zeros(Xs.shape[1])
    for _ in range(adim):  # Newton
        p = 1 / (1 + np.exp(-Xs @ w))
        gr = Xs.T @ (p - y) + l2 * np.r_[0, w[1:]]
        Hs = (Xs * (p * (1 - p))[:, None]).T @ Xs + l2 * np.eye(len(w))
        dw = np.linalg.solve(Hs, gr); w -= dw
        if np.abs(dw).max() < 1e-6:
            break
    return lambda Z: 1 / (1 + np.exp(-(np.column_stack([np.ones(len(Z)), (np.nan_to_num(Z) - mu) / sd]) @ w))), w

def X_(m):
    X = F[m].copy()
    X[:, fi["hacim"]] = np.log(np.clip(np.nan_to_num(X[:, fi["hacim"]], nan=1.0), 0.05, 50))
    for a in ("p6", "p24", "p72", "p168", "b24", "b72", "tepe7", "dip24"):
        X[:, fi[a]] = np.clip(X[:, fi[a]], -60, 200)
    X[:, fi["ct"]] = np.nan_to_num(X[:, fi["ct"]], nan=0.5); X[:, fi["bt"]] = np.nan_to_num(X[:, fi["bt"]], nan=0.5)
    return np.nan_to_num(X)

KURAL = {
    "C1 güçlü AL (bugünkü)": lambda m: guclu,
    "C2 24s ≤ −%10": lambda m: F[:, fi["p24"]] <= -10,
    "C3 C2 + BTC düşüşte": lambda m: (F[:, fi["p24"]] <= -10) & (F[:, fi["b24"]] < 0),
    "C4 72s ≤ −%20": lambda m: F[:, fi["p72"]] <= -20,
    "C5 güçlü AL + 24s ≤ −%5": lambda m: guclu & (F[:, fi["p24"]] <= -5),
}
sonuc = {ad: {"e1": [], "e2": []} for ad in ["C0 rastgele", *KURAL, "C6 model üst %2", "C7 model üst %5"]}
secim = {ad: [] for ad in sonuc}
for f, (bas, bit) in enumerate(katlar):
    sin = (T >= bas) & (T < bit)
    egt = (T + 72 * H <= bas) & gecerli
    maskeler = {"C0 rastgele": sin & (rng.random(len(T)) < 0.01)}
    egt_maske = {"C0 rastgele": egt & (rng.random(len(T)) < 0.01)}
    for ad, k in KURAL.items():
        mk = k(None)
        maskeler[ad] = sin & mk; egt_maske[ad] = egt & mk
    # model: öğrenme verisinden alt örnek
    ei = np.where(egt)[0]
    if len(ei) > 400_000:
        ei = rng.choice(ei, 400_000, replace=False)
    tahmin, w = lojistik(X_(ei), O["hit"][ei])
    p_egt = tahmin(X_(ei)); p_sin = np.full(len(T), -1.0); si = np.where(sin)[0]; p_sin[si] = tahmin(X_(si))
    p_eall = np.full(len(T), -1.0); p_eall[ei] = p_egt
    for ad, q in (("C6 model üst %2", 0.98), ("C7 model üst %5", 0.95)):
        esik = np.quantile(p_egt, q)
        maskeler[ad] = sin & (p_sin >= esik); egt_maske[ad] = (p_eall >= esik)
    for ad in sonuc:
        for cikis in ("e1", "e2"):
            sonuc[ad][cikis].append(islemler(maskeler[ad], cikis))
        # çıkış seçimi yalnız öğrenme verisinde (C1/C5 öğrenme döneminde skor yok: önceki dönemlerin sınama sonucu)
        if ad.startswith(("C1", "C5")):
            onceki = {cx: np.concatenate(sonuc[ad][cx][:-1]) if f else np.array([], dtype=np.int64) for cx in ("e1", "e2")}
            sec = "e1" if f == 0 else max(("e1", "e2"), key=lambda cx: O[cx][onceki[cx]].mean() if len(onceki[cx]) else -9)
        else:
            sec = max(("e1", "e2"), key=lambda cx: O[cx][islemler(egt_maske[ad], cx)].mean() if egt_maske[ad].any() else -9)
        secim[ad].append(sec)
    print(f"dönem {f+1}: model ağırlıkları", dict(zip(["sabit"] + FEAT, np.round(w, 2))), flush=True)

taban_hit = None
print("\nAday | işlem | net/işlem | kârlı% | +%10 (stoptan önce)% | gün | gün ort. | 1 saat geç | dönem netleri | çıkışlar | GEÇTİ?")
for ad in sonuc:
    ix = np.concatenate([sonuc[ad][secim[ad][f]][f] for f in range(len(katlar))])
    o = ozet(ix, "e1")  # birleşik net seçilen çıkışlarla:
    r = np.concatenate([O[secim[ad][f]][sonuc[ad][secim[ad][f]][f]] for f in range(len(katlar))])
    rg = np.concatenate([O[secim[ad][f] + "g"][sonuc[ad][secim[ad][f]][f]] for f in range(len(katlar))])
    gun = T[ix] // (24 * H); gl = np.unique(gun); gun_ort = np.mean([r[gun == x].mean() for x in gl]) if len(gl) else np.nan
    donem = [O[secim[ad][f]][sonuc[ad][secim[ad][f]][f]].mean() if len(sonuc[ad][secim[ad][f]][f]) else np.nan for f in range(len(katlar))]
    hit = np.nanmean(O["hit"][ix]) * 100
    if ad.startswith("C0"):
        taban_hit = hit
    sart = [r.mean() >= 1.0, sum(1 for x in donem if x > 0) >= 5, gun_ort > 0 and len(gl) >= 30, np.nanmean(rg) > 0, hit >= taban_hit + 10]
    print(f"{ad:24s} | {len(ix):5d} | {r.mean():+.2f} | {(r>0).mean()*100:4.1f} | {hit:4.1f} | {len(gl):4d} | {gun_ort:+.2f} | {np.nanmean(rg):+.2f} | "
          + " ".join(f"{x:+.1f}" for x in donem) + f" | {''.join('1' if c_=='e1' else '2' for c_ in secim[ad])} | "
          + ("EVET" if all(sart) and not ad.startswith("C0") else "hayır " + "".join("✓" if x else "✗" for x in sart)), flush=True)
