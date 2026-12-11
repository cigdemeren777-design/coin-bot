import sys, numpy as np
exec(open("degerlendir.py").read().split("KURAL = {")[0])
import json
sem = json.load(open("../ar/n.json"))["semboller"]
sin_all = np.zeros(len(T), bool)
for bas, bit in katlar: sin_all |= (T >= bas) & (T < bit)
# 1) Veri sonu yüzünden düşen sinyaller (delist / kesinti)
for esik in (-20,):
    m = sin_all & (F[:, fi["p72"]] <= esik)
    dus = m & ~gecerli
    son_T = {k: T[s == k].max() for k in np.unique(s)}
    print("C4 sinyal noktası", m.sum(), "geleceği eksik olduğu için sayılmayan", dus.sum())
    kay = {}
    for i in np.where(dus)[0]:
        kay.setdefault(sem[s[i]], []).append(int((son_T[s[i]] - T[i]) // H))
    for k, v in sorted(kay.items(), key=lambda x: -len(x[1]))[:15]: print("  ", k, len(v), "nokta, veri sonuna kalan saat min", min(v))
# 2) Eşik ve süre duyarlılığı (sınama dönemleri, E1)
print("\neşik | işlem | net | +%10 hit | gün ort | dönemler")
for esik in (-10, -15, -20, -25, -30, -40):
    for alan in ("p72", "p168", "p24"):
        if alan != "p72" and esik not in (-20, -30): continue
        rs = []; dn = []
        for bas, bit in katlar:
            ix = islemler((T >= bas) & (T < bit) & (F[:, fi[alan]] <= esik), "e1"); rs.append(ix); dn.append(O["e1"][ix].mean() if len(ix) else np.nan)
        ix = np.concatenate(rs); r = O["e1"][ix]; gun = T[ix] // (24*H); gl = np.unique(gun)
        print(f"{alan} ≤ {esik:4d} | {len(ix):5d} | {r.mean():+.2f} | {np.nanmean(O['hit'][ix])*100:4.1f} | {np.mean([r[gun==x].mean() for x in gl]):+.2f} | " + " ".join(f"{x:+.1f}" for x in dn))
# 3) Yoğunlaşma
rs = [islemler((T >= bas) & (T < bit) & (F[:, fi["p72"]] <= -20), "e1") for bas, bit in katlar]
ix = np.concatenate(rs); r = O["e1"][ix]; gun = T[ix] // (24*H)
print("\nC4 ortanca işlem", np.median(r), "ort", r.mean())
gl, say = np.unique(gun, return_counts=True); topl = {g_: r[gun == g_].sum() for g_ in gl}
en = sorted(topl.items(), key=lambda x: -x[1])
import datetime
print("en kârlı 10 gün:", [(datetime.datetime.utcfromtimestamp(g_*86400).strftime('%Y-%m-%d'), round(v,1), int((gun==g_).sum())) for g_, v in en[:10]])
print("toplam kâr", r.sum().round(1), "en iyi 10 gün hariç", (r.sum() - sum(v for _, v in en[:10])).round(1), "en iyi 20 gün hariç", (r.sum() - sum(v for _, v in en[:20])).round(1))
print("işlem sayısı en çok olan günler:", [(datetime.datetime.utcfromtimestamp(g_*86400).strftime('%Y-%m-%d'), c_) for g_, c_ in sorted(zip(gl, say), key=lambda x: -x[1])[:8]])
coin = {}
for i in ix: coin.setdefault(sem[s[i]], []).append(O["e1"][i])
cl = sorted(coin.items(), key=lambda x: -sum(x[1]))
print("coin sayısı", len(coin), "en çok kazandıran:", [(k, len(v), round(sum(v),1)) for k, v in cl[:8]])
print("en çok kaybettiren:", [(k, len(v), round(sum(v),1)) for k, v in cl[-8:]])
print("en iyi 5 coin hariç ort:", np.mean([x for k, v in cl[5:] for x in v]).round(2))
# BTC rejimi / coin trendi
for ad, mm in (("BTC 50g üstü", F[ix, fi["bt"]] == 1), ("BTC 50g altı", F[ix, fi["bt"]] == 0)):
    print(ad, mm.sum(), r[mm].mean().round(2), "hit", (np.nanmean(O['hit'][ix][mm])*100).round(1))
