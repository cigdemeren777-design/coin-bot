import sys, numpy as np, json
exec(open("degerlendir.py").read().split("KURAL = {")[0])
d = json.load(open("../ar/n.json")); sem = d["semboller"]
c_ = np.array([np.nan if v is None else v for v in d["sutunlar"]["c"]], float)
l_ = np.array([np.nan if v is None else v for v in d["sutunlar"]["l"]], float)
atr_ = np.array([np.nan if v is None else v for v in d["sutunlar"]["atr"]], float)
del d
gson = T.max()
son_T = {k: T[s == k].max() for k in np.unique(s)}
# Veri sonu kesilen (delist) noktalar: son veriye kadar tut, stop görülürse stop; değilse son kapanışta sat
duz = O["e1"].copy(); duz_sure = O["sure1"].copy()
by = {}
for k in np.unique(s):
    if son_T[k] >= gson - 72 * H: continue
    m = np.where(s == k)[0]; m = m[np.argsort(T[m])]; by[k] = m
eklenen = 0
for k, m in by.items():
    for j, i in enumerate(m):
        if not np.isnan(duz[i]): continue
        if T[i] < son_T[k] - 72 * H: continue
        st = c_[i] * (1 - min(3 * (atr_[i] or 0), 0.10)) if atr_[i] and atr_[i] > 0 else c_[i] * 0.9
        ileri = m[j + 1:]
        r = None
        for q, i2 in enumerate(ileri):
            if l_[i2] <= st: r = (st / c_[i] - 1) * 100; duz_sure[i] = q + 1; break
        if r is None:
            r = ((c_[ileri[-1]] if len(ileri) else c_[i]) / c_[i] - 1) * 100; duz_sure[i] = len(ileri) + 1
        duz[i] = r - 0.2; eklenen += 1
print("delist nedeniyle eklenen nokta", eklenen)
O["e1"] = duz; O["sure1"] = duz_sure; gecerli = ~np.isnan(duz)
for esik in (-15, -20, -25):
    rs = []; dn = []
    for bas, bit in katlar:
        ix = islemler((T >= bas) & (T < bit) & (F[:, fi["p72"]] <= esik), "e1"); rs.append(ix); dn.append(O["e1"][ix].mean())
    ix = np.concatenate(rs); r = O["e1"][ix]; gun = T[ix] // (24*H); gl = np.unique(gun)
    dl = np.isin(s[ix], list(by)) & (T[ix] >= np.array([son_T[k] for k in s[ix]]) - 72*H)
    print(f"p72 ≤ {esik}: işlem {len(ix)} (delist içinde {dl.sum()}, ort {r[dl].mean() if dl.any() else 0:+.1f}) net {r.mean():+.2f} ortanca {np.median(r):+.2f} gün ort {np.mean([r[gun==x].mean() for x in gl]):+.2f} | " + " ".join(f"{x:+.1f}" for x in dn))
