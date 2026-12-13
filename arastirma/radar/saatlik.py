"""Çevrimdışı saatlik sınav. Eşikleri her katta baştan, yalnız olgun geçmişle öğrenir."""
import argparse
import math
from collections import Counter

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as pencere

from ortak import SAATLIK, TOHUM, TEKRAR, MALIYET, dagilim, rapor, tarih

YASAK = set(range(51, 61)) | {9, 63, 64, 70}
GENEL = {61, 62, 63, 64, 70, 80, 81}
KOD = np.frombuffer(b'UuDd', np.uint8)
ADLAR = ('H0', 'H1', 'H2', 'H3', 'her_an')


def hizala(x, n, f, once=0):
    """Sona hizalanmış geçmiş pencere. Sembol sınırı 169 saat koşulu ile elenir."""
    return np.r_[np.full(n-1+once, np.nan), f(pencere(x[:len(x)-once], n), 1)]


def getiri(c, n):
    return np.r_[np.full(n, np.nan), c[n:]/c[:-n]-1]


def sureler(t, s):
    """Her satırda kesintisiz geçmiş/gelecek uzunluğu. Gelecek sadece sonuçta kullanılır."""
    kenar = (np.diff(t) != 1) | (s[1:] != s[:-1])
    i = np.arange(len(t))
    ilk = np.maximum.accumulate(np.where(np.r_[True, kenar], i, 0))
    son = np.minimum.accumulate(np.where(np.r_[kenar, True], i, len(i))[::-1])[::-1]
    return i - ilk, son - i


def ozellikler(d):
    t, s, c, v, l, h, atr = [d[k] for k in ('T','s','c','v','l','hi','atr')]
    once, sonra = sureler(t, s)
    uygun = ((once >= 168) & (d['h'] >= 5e6) & (atr > 0) &
             ((hizala(h, 24, np.max) - hizala(l, 24, np.min)) / c <= .25))
    btc = np.flatnonzero(s == list(d['semboller']).index('BTCUSDT'))
    btci = np.full(t.max()-t.min()+1, -1, np.int32)
    btci[t[btc] - t.min()] = btc
    j = btci[t - t.min()]
    btc_var = (j >= 0) & (once[j] >= 168)
    f = []
    for n in (4, 24, 168):
        r = getiri(c, n)
        f.append(r - r[j])
        if n == 4:
            toparlanma = (r > 0) & (r[j] > 0)
        if n == 24:
            btc24 = r[j]
            toparlanma &= r > btc24
    dip = hizala(l, 24, np.min, 1)
    tepe = hizala(h, 24, np.max, 1)
    hacim = hizala(v, 24, np.mean, 1)
    donus = (l < dip) & (c > dip) & (v > hacim)
    konum = np.divide(c-dip, tepe-dip, out=np.full_like(c, .5), where=tepe > dip)
    # Eksik günlük trend nötr (0,5). Eksik hacim için log(1+v).
    f.extend([btc24, konum, np.log1p(v)-np.log1p(hacim), atr, np.nan_to_num(d['ct'], nan=.5),
              np.nan_to_num(d['bt'], nan=.5), hizala(getiri(c, 1), 24, np.std), np.log1p(v)])
    x = np.column_stack(f)
    x[~(uygun & btc_var)] = np.nan
    return uygun, uygun & donus, uygun & btc_var & toparlanma, x, btc_var, sonra


def oylar(d):
    a, y = [np.zeros(len(d['T']), np.int16) for _ in range(2)]
    kod = np.zeros(256, np.uint8)
    kod[KOD] = np.arange(1, 5)
    k = kod[d['k']]
    for no, x in zip(d['nolar'], k):
        if no not in GENEL:
            y += (x == 1)*2 + (x == 2)
            a += (x == 3)*2 + (x == 4)
    return k, ((y+a >= 6) & (10*y >= 7*(y+a)))


def agirliklar(t, nolar, kod, egitim, arti):
    """geritest.agirlik_hesapla ile aynı 48 saatlik kümeler ve z küçültmesi."""
    taban = arti[egitim].mean()
    kume = (t[egitim] // 48).astype(np.int32)
    kume -= kume.min()
    n_kume = int(kume.max()) + 1
    etiket = arti[egitim].astype(float)
    w = np.zeros((len(nolar), 5))
    for i, no in enumerate(nolar):
        if no in YASAK:
            continue
        j = kod[i, egitim].astype(np.int32) * n_kume + kume
        say = np.bincount(j, minlength=5*n_kume).reshape(5, n_kume)
        yukari = np.bincount(j, weights=etiket, minlength=5*n_kume).reshape(5, n_kume)
        for b in range(1, 5):
            n = int(say[b].sum())
            if n < 50 or np.count_nonzero(say[b]) < 10:
                continue
            oran = yukari[b].sum() / n
            var = np.sum((yukari[b] - say[b] * oran)**2) / n**2
            fark = oran - taban
            z = fark/math.sqrt(var) if var > 1e-12 else 99.*np.sign(fark) if abs(fark) >= 1e-9 else 0.
            if abs(z) > 2:
                w[i, b] = round(float(fark*100*(1-(2/z)**2)), 3)
    return w


def puanla(kod, w, son):
    puan = np.zeros(kod.shape[1], np.longdouble)
    for x, wi in zip(kod, w):
        if wi.any():
            puan[son] += wi[x[son]]
    # Python round ile aynı davranış (ikili kayan noktada tam yarım durumları dahil).
    puan[son] = np.fromiter((round(float(x), 2) for x in puan[son]), float, len(son))
    return puan.astype(float)


def esikler(puan, esit):
    oran = max(esit.mean(), .02)
    a = np.sort(puan)
    al = max(.5, a[max(0, math.ceil(len(a)*(1-oran))-1)])
    ust = a[a >= al]
    return al, (ust[int(.9*len(ust))] if len(ust) else np.inf)


def sonuclar(d, sonra, aday, gec):
    """İndis, çıkış saati, brüt katsayı ve stop/yol kesilmesi maskeleri. Pozisyon elemesi sonra."""
    i = aday[sonra[aday] >= gec]
    j = i + gec
    c, l, t = d['c'], d['l'], d['T']
    stop = 1 - np.minimum(.1, 3*d['atr'][i])
    fiyat = c[j] * stop
    sure = np.minimum(72, sonra[j])
    vurdu = np.zeros(len(i), bool)
    for h in range(1, 73):
        a = np.flatnonzero((sure >= h) & ~vurdu)
        x = a[l[j[a]+h] <= fiyat[a]]
        sure[x], vurdu[x] = h, True
    carpan = np.where(vurdu, stop, c[j+sure] / c[j])
    return i, t[j+sure], carpan, vurdu, ~vurdu & (sure < 72)


def ridge(x, y, z):
    mu, sd = x.mean(0), x.std(0)
    sd[sd < 1e-12] = 1.
    a = (x - mu) / sd
    katsayi = np.linalg.solve(a.T @ a + .1 * len(y) * np.eye(a.shape[1]), a.T @ (y - y.mean()))
    return y.mean() + ((z - mu) / sd) @ katsayi


def net(carpan, k):
    return 100 * (carpan * (1-k) / (1+k) - 1)


def katlar(t):
    z = np.unique(t)
    return [z[int(len(z)*(.4+.6*i/6))] for i in range(6)] + [z[-1]+1]


def yaris(d):
    t, c = d['T'], d['c']
    uygun, donus, toparlanma, f, btc_var, sonra = ozellikler(d)
    k, esit = oylar(d)
    arti = np.roll(c, -24) > c
    i = np.flatnonzero(sonra >= 24)
    if (np.abs((c[i+24] / c[i]-1)*100 - d['r'][i]) > .000051).any():
        raise ValueError('24 saatlik kapanışlar dökümle uyuşmuyor')
    sinir = katlar(t)
    kat = np.searchsorted(sinir, t, side='right')-1
    secimler = {ad: np.zeros(len(t), bool) for ad in ADLAR}
    sabit = uygun & btc_var & (t % 6 == 0)
    tr, _, kar, _, _ = sonuclar(d, sonra, np.flatnonzero(sabit), 1)
    hedef = np.clip(net(kar, .0015), -20, 20)
    notlar = []
    for no, (bas, bit) in enumerate(zip(sinir, sinir[1:])):
        egitim = np.flatnonzero((t < bas-74) & (sonra >= 24))
        sinav = (kat == no) & uygun & (t <= t.max()-74)
        w = agirliklar(t, d['nolar'], k, egitim, arti)
        puan = puanla(k, w, np.r_[egitim, np.flatnonzero(sinav)])
        alt, ust = esikler(puan[egitim], esit[egitim])
        h0 = sinav & (puan >= ust)
        secimler['H0'] |= h0
        secimler['H1'] |= h0 & donus
        secimler['H3'] |= h0 & toparlanma
        secimler['her_an'] |= sinav
        test = np.flatnonzero(sinav & btc_var & (puan >= alt))
        gecmis = t[tr] < bas-74
        tahmin = ridge(f[tr[gecmis]], hedef[gecmis], f[test])
        secilen = np.flatnonzero(tahmin > .5)
        # Önce saat, sonra yüksek tahmin, eşitlikte sembol (döküm alfabetik).
        ix = secilen[np.lexsort((d['s'][test[secilen]], -tahmin[secilen], t[test[secilen]]))]
        saatler, ilk = np.unique(t[test[ix]], return_index=True)
        secimler['H2'][test[ix[ilk]]] = True
        bilgi = dict(kat=no+1, bas_saat=bas, bit_haric_saat=bit, egitim=len(egitim), son_egitim=t[egitim].max(),
                     ridge_n=gecmis.sum(), al=alt, guclu=ust if np.isfinite(ust) else None,
                     aday=sinav.sum(), H0=h0.sum(), H2=len(saatler))
        print(bilgi, flush=True)
        notlar.append(bilgi)
    return secimler, kat, sonra, notlar


def ortalamalar(gun, r):
    aktif, bolum, n = np.unique(gun, return_inverse=True, return_counts=True)
    return aktif, np.bincount(bolum, weights=r)/n


def alt_sinir(gun, r):
    """UTC Pazartesi ile başlayan haftaları tek parça yeniden örnekle."""
    aktif, ort = ortalamalar(gun, r)
    hafta, i, n = np.unique((gun+3)//7, return_inverse=True, return_counts=True)
    j = np.searchsorted(hafta, (aktif+3)//7)
    # Ana ölçümler için aynı haftalar birlikte çekilir.
    ix = np.random.default_rng(TOHUM).integers(0, len(hafta), (TEKRAR, len(hafta)))
    def alt(k, x, sayi):
        ort = np.bincount(k, weights=x)[ix].sum(1)/sayi[ix].sum(1)
        return np.quantile(ort, .05/8)
    return alt(i, r, n), alt(j, ort, np.bincount(j))


def simule(d, sec, kat, sonra, gec):
    secili = np.flatnonzero(sec)
    i, bit, carpan, stop, kayip = sonuclar(d, sonra, secili, gec)
    # Döküm sembol ve saat sıralı. Kat değişimi açık işlemi silmez.
    son = np.full(len(d['semboller']), -1, np.int64)
    tut = np.zeros(len(i), bool)
    for j, (s, t) in enumerate(zip(d['s'][i], d['T'][i])):
        if t > son[s]:
            tut[j] = True
            son[s] = bit[j]
    return dict(kat=kat[i[tut]], gun=(d['T'][i[tut]]+gec)//24, carpan=carpan[tut],
                stop=stop[tut], kayip=kayip[tut], girilemedi=len(secili)-len(i))


def degerlendir(d, sec, kat, sonra):
    matris, ana = {}, {}
    for gec in (0, 1, 2):
        v = simule(d, sec, kat, sonra, gec)
        for m in MALIYET:
            r = net(v['carpan'], m)
            stres = np.where(v['kayip'], -100., r)
            matris[f'{gec}s_{round(m*10000)}bp'] = dict(n=len(r), ortalama=r.mean() if len(r) else None,
                  stres=stres.mean() if len(r) else None, kopuk=v['kayip'].sum(), girilemedi=v['girilemedi'])
            if gec != 1 or m != .0015 or not len(r):
                continue
            gun = v['gun']
            aktif, ort = ortalamalar(gun, r)
            en_iyi = aktif[np.argsort(ort)[-5:]]
            kalan = r[~np.isin(gun, en_iyi)]
            islem_alt, gun_alt = alt_sinir(gun, r)
            ana = dict(**dagilim(r), stop=100*v['stop'].mean(), kopuk=v['kayip'].sum(), girilemedi=v['girilemedi'],
                       en_iyi_5_gun_haric=kalan.mean() if len(kalan) else None, gun=len(aktif), gun_ortalama=ort.mean(),
                       islem_alt=islem_alt, gun_alt=gun_alt, katlar=[dagilim(r[v['kat']==k]) for k in range(6)])
    ana['matris'] = matris
    ana['kosullar'] = dict(
        sayi=ana.get('n', 0) >= 100, gun=ana.get('gun', 0) >= 60,
        donem=sum(x['n'] >= 10 and x['ortalama'] > 0 for x in ana.get('katlar', [])) >= 5,
        ortalama=ana.get('ortalama', -1) >= 1, ortanca=ana.get('ortanca', -1) >= 0,
        sans=(ana.get('en_iyi_5_gun_haric') or 0) > 0, stres=all((x['stres'] or 0) > 0 for x in matris.values()),
        islem_alt=ana.get('islem_alt', -1) > 0, gun_alt=ana.get('gun_alt', -1) > 0)
    return ana


def test_et(d):
    assert str(d['sha']) == SAATLIK
    assert np.all((d['c'] > 0) & (d['l'] <= d['c']) & (d['hi'] >= d['c']))
    assert np.all((np.diff(d['s']) > 0) | ((np.diff(d['s']) == 0) & (np.diff(d['T']) > 0)))
    assert sorted(d['semboller']) == list(d['semboller'])
    secimler, kat, sonra, notlar = yaris(d)
    aday = {}
    for ad in ADLAR:
        x = aday[ad] = degerlendir(d, secimler[ad], kat, sonra)
        if ad in ('H1', 'H2', 'H3'):
            x['kosullar']['H0'] = x.get('ortalama', -np.inf) > aday['H0']['ortalama']
        x['gecti'] = ad != 'her_an' and all(x['kosullar'].values())
        print(ad, x.get('n'), x.get('ortalama'), x.get('islem_alt'), x['gecti'], flush=True)
    t = d['T']
    return dict(sha256=SAATLIK, ilk=tarih(t.min()//24), sinav_ilk=tarih(notlar[0]['bas_saat']//24),
                son=tarih(t.max()//24), kayit=len(t), sembol=len(d['semboller']),
                h24_dogrulanan=(sonra >= 24).sum(), katlar=notlar, aday=aday, nakit=0,
                gecen=[ad for ad, x in aday.items() if x['gecti']])


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('npz')
    p.add_argument('cikti')
    arg = p.parse_args()
    with np.load(arg.npz, allow_pickle=False) as d:
        sonuc = test_et(dict(d))
    rapor(sonuc, arg.cikti)
