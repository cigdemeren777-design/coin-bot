"""AL sonrası yön ve 24 saatlik net getiri. Yalnız araştırma, canlı kod içine alınmaz."""
import argparse
import numpy as np

import gunluk
import saatlik as st
from ortak import GUNLUK, SAATLIK, MALIYET, TEKRAR, TOHUM, arsiv, rapor, tarih

ADLAR = ("F", "P0", "P1", "P2", "P3", "P4", "P5")


def olcum(d, sonra, i, gec, maliyet):
    """i sinyal, j gecikmeli giriş, k vade. Yol kopunca sonraki veriye atlama."""
    c = d["c"]
    uzun = sonra[i]
    j = i + np.minimum(uzun, gec)
    k = i + np.minimum(uzun, gec+24)
    tam = uzun >= gec+24
    artmis = (uzun >= 24) & (c[i+np.minimum(uzun, 24)] > c[i])
    getiri = np.where(uzun >= gec, st.net(c[k]/c[j], maliyet), 0.)
    return artmis, getiri, ~tam, artmis & tam & (getiri > 0)


def sayac(t, aktif, pozitif):
    a = t-t.min()
    n = np.bincount(a, weights=aktif.astype(float))
    k = np.bincount(a, weights=(aktif & pozitif).astype(float))
    return np.divide(k, n, out=np.full_like(n, .5), where=n > 0)[a]


def ozellikler(d):
    uygun, donus, _, f, btc_var, sonra = st.ozellikler(d)
    t, c, s, v = (d[k] for k in ("T", "c", "s", "v"))
    r = st.getiri(c, 1)
    endeks = np.flatnonzero(s == list(d["semboller"]).index("BTCUSDT"))
    btc = np.full(t.max()-t.min()+1, np.nan)
    btc[t[endeks]-t.min()] = r[endeks]
    gen1 = sayac(t, uygun, r > 0)
    gen24 = sayac(t, uygun, st.getiri(c, 24) > 0)
    mesafe = d["hi"]-d["l"]
    yer = np.divide(c-d["l"], mesafe, out=np.full_like(c, .5), where=mesafe > 0)
    v24 = st.hizala(v, 24, np.sum)
    pay = np.divide(st.hizala(v, 4, np.sum), v24, out=np.zeros_like(c), where=v24 > 0)
    x = np.column_stack((f, gen1, gen24, r-btc[t-t.min()], yer, pay))
    # Sembol sınırındaki kısa pencerelerin ara değerlerini de sil. İlk 168 saat sınava ve eğitime kapalıdır.
    model_uygun = uygun & btc_var & np.isfinite(x).all(axis=1)
    x[~model_uygun] = np.nan
    return uygun, donus, model_uygun, x, sonra


def sigmoid(v):
    return 1/(1+np.exp(-np.clip(v, -40, 40)))


def egit(x, y):
    """Sabit ceza ile Newton adımları. Eğitimden gelen ölçekler sınavda değişmez."""
    mu, sd = x.mean(0), x.std(0)
    sd[sd < 1.e-10] = 1.
    a = np.column_stack((np.ones(len(x)), np.clip((x-mu)/sd, -6, 6)))
    l2 = np.eye(a.shape[1]) * (.01 * len(x))
    l2[0, 0] = 0.
    w = np.zeros(a.shape[1])
    for _ in range(40):
        p = sigmoid(a@w)
        g = a.T@(p-y) + l2@w
        h = a.T@((p*(1-p))[:, None]*a) + l2
        adim = np.linalg.solve(h, g)
        w -= adim
        if np.abs(adim).max() <= 1.e-9:
            return dict(merkez=mu, olcek=sd, agirlik=w)
    raise ValueError("Lojistik regresyon yakınsamadı")


def tahmin(x, model):
    a = np.clip((x-model["merkez"])/model["olcek"], -6, 6)
    w = model["agirlik"]
    return sigmoid(w[0]+a@w[1:])


def yaris(d):
    t, c, s = d["T"], d["c"], d["s"]
    uygun, donus, model_uygun, x, sonra = ozellikler(d)
    kodlar, esit = st.oylar(d)
    sinir = st.katlar(t)
    kat = np.searchsorted(sinir, t, side="right")-1
    sec = {a: np.zeros(len(t), dtype=bool) for a in ADLAR}
    # Ağırlık öğrenimi eski modeldeki kapalı 24 saatlik fiyat çiftlerinden.
    arti = np.roll(c, -24) > c
    hedef = olcum(d, sonra, np.arange(len(t)), 1, .0015)[3]
    katlar = []
    for j, (bas, bit) in enumerate(zip(sinir, sinir[1:])):
        egitim = np.flatnonzero((t < bas-74) & (sonra >= 24))
        test = (kat == j) & uygun & (t <= t.max()-26)
        w = st.agirliklar(t, d["nolar"], kodlar, egitim, arti)
        puan = st.puanla(kodlar, w, np.r_[egitim, np.flatnonzero(test)])
        alt, ust = st.esikler(puan[egitim], esit[egitim])
        p0, p1 = test & (puan >= alt), test & (puan >= ust)
        sec["F"] |= test
        sec["P0"] |= p0
        sec["P1"] |= p1
        sec["P2"] |= p1 & donus
        tr = np.flatnonzero((t%6 == 0) & model_uygun & (t < bas-74))
        q = np.flatnonzero(test & model_uygun)
        assert max(t[tr].max(), t[egitim].max()) + 74 < t[q].min()
        model = egit(x[tr], hedef[tr])
        p = tahmin(x[q], model)
        sec["P3"][q] = p0[q] & (p >= .6)
        sec["P4"][q] = p1[q] & (p >= .6)
        jj = np.flatnonzero(p0[q] & (p >= .65))
        ix = q[jj[np.lexsort((s[q[jj]], -p[jj], t[q[jj]]))]]
        _, ilk = np.unique(t[ix], return_index=True)
        sec["P5"][ix[ilk]] = True
        hp = hedef[tr].mean()
        br = ((p-hedef[q])**2).mean()
        taban = ((hp-hedef[q])**2).mean()
        katlar.append(dict(kat=j+1, bas=tarih(bas//24), bit=tarih((bit-1)//24), saat=bas,
                           son_egitim=t[tr].max(), esik_egitim=t[egitim].max(), egitim=len(tr), sinav=len(q),
                           alt=alt, ust=ust if np.isfinite(ust) else None, brier=br, sabit_brier=taban,
                           sabit_oran=hp, agirlik=model["agirlik"]))
        print(j+1, len(tr), len(q), round(br, 6), round(taban, 6), flush=True)
    return sec, katlar, kat, sonra


def cakismasiz(d, sec, gec):
    """Gelecek sonuç veya fiyat bilgisi olmadan yalnız zaman sırasıyla pozisyon ayır."""
    t, s = d["T"], d["s"]
    bit = np.full(len(d["semboller"]), -1, np.int64)
    tut = []
    for i in np.flatnonzero(sec):
        if t[i] > bit[s[i]]:
            tut.append(i)
            bit[s[i]] = t[i]+gec+24
    return np.array(tut, dtype=np.int64)


def birlik(gun, getiri, basari):
    aktif, net = st.ortalamalar(gun, getiri)
    _, dogru = st.ortalamalar(gun, 100.*basari)
    hafta, j, say = np.unique((aktif+3)//7, return_inverse=True, return_counts=True)
    ix = np.random.default_rng(TOHUM).integers(0, len(hafta), (TEKRAR, len(hafta)))
    def alt(y):
        v = np.bincount(j, weights=y)[ix].sum(1)/say[ix].sum(1)
        return np.quantile(v, .05/12) if len(hafta) > 1 else None
    return dict(gun=len(aktif), hafta=len(hafta), gun_net=net.mean(), gun_dogru=dogru.mean(),
                net_alt=alt(net), dogru_alt=alt(dogru),
                en_iyi_bes_haric=np.sort(net)[:-5].mean() if len(net) > 5 else None)


def deger(d, sec, kat, sonra, model_iyi, secici=cakismasiz):
    grid = {}
    a = dict(n=0)
    for gec in (0,1,2):
        i = secici(d, sec, gec)
        for k in MALIYET:
            yukari, r, eksik, basari = olcum(d, sonra, i, gec, k)
            satir = dict(n=len(i), eksik=eksik.sum(), dogru=basari.sum(), isabet=100*basari.mean() if len(i) else None,
                         net=r.mean() if len(i) else None, stres=np.where(eksik, -100., r).mean() if len(i) else None)
            grid[f"{gec}s_{round(10000*k)}bp"] = satir
            if gec != 1 or k != .0015 or not len(i):
                continue
            a = {**satir, "ham_yukari": yukari.sum(), "net_kar": ((r>0)&~eksik).sum(),
                 "ortanca": np.median(r), "en_kotu": r.min(), "en_iyi": r.max()}
            a.update(birlik((d["T"][i]+gec)//24, r, basari))
            a["katlar"] = []
            for j in range(6):
                m = kat[i] == j
                a["katlar"].append(dict(kat=j+1, n=m.sum(), basari=basari[m].sum(),
                                  isabet=100*basari[m].mean() if m.any() else None,
                                  net=r[m].mean() if m.any() else None))
    def gecer(anahtar, alt):
        return a.get(anahtar) is not None and a[anahtar] > alt
    a["matris"] = grid
    a["kosullar"] = dict(sayi=a["n"] >= 100, gun=a.get("gun",0) >= 60,
                         oran=(a.get("isabet") or 0) >= 60,
                         donem=sum(k["n"] >= 10 and k["isabet"] >= 55 and k["net"] > 0
                                   for k in a.get("katlar",[])) >= 5,
                         ort=gecer("net",0) and gecer("gun_net",0), bes=gecer("en_iyi_bes_haric",0),
                         stres=all(v["n"] and v["net"] > 0 and v["stres"] > 0 for v in grid.values()),
                         alt=gecer("dogru_alt",50) and gecer("net_alt",0), model=model_iyi)
    a["gecti"] = all(a["kosullar"].values())
    return a


def trend(yol):
    gun, f = gunluk.gunler_fiyat(arsiv(yol, GUNLUK)["semboller"])
    out = {}
    for j, ad in enumerate(gunluk.SEMBOL):
        v = f[:,j]
        ma = st.hizala(v, 50, np.mean)
        ust = v > ma
        ii = np.arange(51, len(v)-2)
        i = ii[ust[ii] & ~ust[ii-1]]
        arti = v[i+1] > v[i]
        r = st.net(v[i+2]/v[i+1], .0015)
        basari = arti & (r > 0)
        out[ad] = dict(n=len(i), yon=arti.sum(), net_kar=(r > 0).sum(), dogru=basari.sum(),
                       oran=100*basari.mean(), net_24=r.mean(), **birlik(gun[i]+2, r, basari))
    return out


def test(d, gun):
    assert str(d["sha"]) == SAATLIK
    assert list(d["semboller"]) == sorted(d["semboller"])
    assert np.all((np.diff(d["s"]) > 0) | ((np.diff(d["s"]) == 0) & (np.diff(d["T"]) > 0)))
    sec, donem, kat, sonra = yaris(d)
    def brier(k):
        return sum(z[k]*z["sinav"] for z in donem)/sum(z["sinav"] for z in donem)
    br, sr = brier("brier"), brier("sabit_brier")
    adaylar = {}
    for ad in ADLAR:
        v = adaylar[ad] = deger(d, sec[ad], kat, sonra, ad not in ("P3","P4","P5") or br < sr)
        if ad=="F":
            v["gecti"] = False
        print(ad, v["n"],v.get("isabet"),v.get("net"),v.get("dogru_alt"),v["gecti"],flush=True)
    gecen = sorted((ad for ad,x in adaylar.items() if x['gecti']), key=lambda a:(-adaylar[a]["dogru_alt"], a))
    return dict(sha256=SAATLIK, gunluk_sha256=GUNLUK, kayit=len(d["T"]), sembol=len(d["semboller"]),
                katlar=donem, brier=br, sabit_brier=sr, adaylar=adaylar, gunluk=trend(gun),
                gecen=gecen, secilen=gecen[0] if gecen else None, otomatik_terfi=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("npz")
    p.add_argument("gunluk")
    p.add_argument("cikti")
    a = p.parse_args()
    with np.load(a.npz, allow_pickle=False) as d:
        sonuc = test(dict(d), a.gunluk)
    rapor(sonuc, a.cikti)
