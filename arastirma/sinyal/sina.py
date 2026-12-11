# Ön kayıt: /home/user/coin-bot/arastirma/sinyal_onkayit.md
import sys, json, pickle, time, random
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as swv
sys.path.insert(0, "/home/user/coin-bot")
import geritest as g

t0 = time.time()
H = 3600_000
V = 72
d = json.load(open(sys.argv[1]))
al = d["alanlar"]; S = d["sutunlar"]
sem = d["semboller"]
col = {a: S[a] for a in al}
print("alanlar", al, round(time.time() - t0), flush=True)
s_idx = np.array(col["s"]) if not isinstance(col["s"][0], str) else np.array([sem.index(x) if isinstance(x, str) else x for x in col["s"]])
T = np.array(col["T"], dtype=np.int64) * H
def arr(a):
    return np.array([np.nan if v is None else float(v) for v in col[a]])
c, hi, lo, h, atr = arr("c"), arr("hi"), arr("l"), arr("h"), arr("atr")
bt = np.array([np.nan if v is None else float(bool(v)) for v in col["bt"]])
ct = np.array([np.nan if v is None else float(bool(v)) for v in col["ct"]])
del d, S, col
N = len(T)
print("nokta", N, round(time.time() - t0), flush=True)

# Saatlik ızgara: her coin için T -> konum
t_min = T.min()
gi = ((T - t_min) // H).astype(np.int64)
G = gi.max() + 1 + V + 5
coins = np.unique(s_idx)
FEAT = ["p6", "p24", "p72", "p168", "b24", "b72", "hacim", "tepe7", "dip24", "atr", "ct", "bt"]
F = np.full((N, len(FEAT)), np.nan)
O = {k: np.full(N, np.nan) for k in ("e1", "e2", "e1g", "e2g", "hit", "sure1", "sure2")}  # g: 1 saat geç giriş
btc_id = sem.index("BTCUSDT")
def grid(m, v):
    x = np.full(G, np.nan); x[gi[m]] = v[m]; return x
mb = s_idx == btc_id
bc = grid(mb, c)
def degisim(x, n):
    y = np.full_like(x, np.nan); y[n:] = (x[n:] / x[:-n] - 1) * 100; return y
b24g, b72g = degisim(bc, 24), degisim(bc, 72)

def sonuc(cg, hg, lg, ag, giris_kay=0):
    """Her ızgara saati için giriş (kapanış + giris_kay saat) → (E1 net, E2 net, stoptan önce +%10, süreler)."""
    n = len(cg)
    e = np.roll(cg, -giris_kay) if giris_kay else cg
    stop = e * (1 - np.minimum(3 * np.nan_to_num(ag, nan=0.0), 0.10))
    stop = np.where(np.nan_to_num(ag, nan=0.0) > 0, stop, e * 0.9)
    hh = np.concatenate([hg, np.full(V + 2, np.nan)]); ll = np.concatenate([lg, np.full(V + 2, np.nan)]); cc = np.concatenate([cg, np.full(V + 2, np.nan)])
    s0 = 1 + giris_kay
    Wh = swv(hh[s0:], V)[:n]; Wl = swv(ll[s0:], V)[:n]
    son_c = cc[s0 + V - 1: s0 + V - 1 + n]
    gecerli = ~np.isnan(Wh).any(1) & ~np.isnan(Wl).any(1) & ~np.isnan(e)
    st = Wl <= stop[:, None]; ht = Wh >= (e * 1.10)[:, None]
    ilk_st = np.where(st.any(1), st.argmax(1), V + 1); ilk_ht = np.where(ht.any(1), ht.argmax(1), V + 1)
    r1 = np.where(ilk_st <= V, stop / e - 1, son_c / e - 1) * 100 - 0.2
    stop_once = ilk_st <= ilk_ht
    r2 = np.where((ilk_st <= V) & stop_once, stop / e - 1, np.where(ilk_ht <= V, 0.10, son_c / e - 1)) * 100 - 0.2
    hit = (ilk_ht <= V) & ~((ilk_st <= V) & stop_once)
    s1 = np.minimum(ilk_st + 1, V) + giris_kay; s2 = np.minimum(np.minimum(ilk_st, ilk_ht) + 1, V) + giris_kay
    for x in (r1, r2): x[~gecerli] = np.nan
    return r1, r2, np.where(gecerli, hit.astype(float), np.nan), s1, s2

for co in coins:
    m = s_idx == co
    cg, hg, lg, ag, vg = grid(m, c), grid(m, hi), grid(m, lo), grid(m, atr), grid(m, h)
    pos = gi[m]
    p = {n: degisim(cg, n) for n in (6, 24, 72, 168)}
    hv = swv(np.concatenate([np.full(167, np.nan), vg]), 168).mean(1)
    tepe = swv(np.concatenate([np.full(167, np.nan), hg]), 168).max(1)
    dip = swv(np.concatenate([np.full(23, np.nan), lg]), 24).min(1)
    F[m] = np.column_stack([p[6][pos], p[24][pos], p[72][pos], p[168][pos], b24g[pos], b72g[pos],
                            (vg / hv)[pos], ((cg / tepe - 1) * 100)[pos], ((cg / dip - 1) * 100)[pos],
                            ag[pos] * 100, ct[m], bt[m]])
    r1, r2, hit, s1, s2 = sonuc(cg, hg, lg, ag)
    r1g, r2g, _, _, _ = sonuc(cg, hg, lg, ag, 1)
    O["e1"][m], O["e2"][m], O["hit"][m], O["sure1"][m], O["sure2"][m] = r1[pos], r2[pos], hit[pos], s1[pos], s2[pos]
    O["e1g"][m], O["e2g"][m] = r1g[pos], r2g[pos]
print("özellikler hazır", round(time.time() - t0), flush=True)

# Bot skorları (sınama noktaları, dönem modeliyle; ar2.py)
D = pickle.load(open(sys.argv[2], "rb"))
skor = {}
katlar = []
for k in D["katlar"]:
    an, kural, es = k["anahtar"], k["kural"], k["esik"]["ust10"]
    for x in k["sinama"]:
        if g._al_karari(x, kural):
            skor[(x["s"], x["T"])] = x[an] >= es
    katlar.append((k["bas"], k["bit"]))
del D
sym = np.array(sem)[s_idx] if True else None
guclu = np.array([skor.get((sym[i], int(T[i])), False) for i in range(N)])
print("skorlar", sum(guclu), round(time.time() - t0), flush=True)

np.savez_compressed(sys.argv[3], T=T, s=s_idx, F=F, guclu=guclu, katlar=np.array(katlar), **O)
print("kaydedildi", round(time.time() - t0))
