"""CoinRadar 2. Ön kayıtlı M1, D1, D2 ve D3 günlük deneyi."""
import argparse
import datetime as dt
import math
import sys
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as pencere

from ortak import EPOK, GUNLUK, MALIYET, TEKRAR, TOHUM, arsiv, dagilim, rapor, tarih

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from botlar.ortak import STABIL, HISSE_TOKENLARI

SEMBOL = ('BTCUSDT', 'ETHUSDT')
BAS = (dt.date(2018, 3, 5) - EPOK).days


def gunler_fiyat(d):
    m = [np.array(d[s]['m'], float) for s in SEMBOL]
    son = int(min(x[-1, 0] for x in m))
    gun = np.arange(BAS - 51, son + 1)
    fiyat = []
    for x in m:
        y = x[(x[:, 0] >= gun[0]) & (x[:, 0] <= son)]
        if not np.array_equal(y[:, 0], gun) or not np.all(y[:, 4] > 0):
            raise ValueError('Ana paritelerde eksik gün ya da geçersiz fiyat')
        fiyat.append(y[:, 4])
    return gun, np.array(fiyat).T


def genislik(d, gun):
    # Satırları günlere hizala. Günümüzün aktiflik bilgisi kullanılmaz.
    v, yukari = [], []
    for s, bilgi in sorted(d.items()):
        taban = s[:-4]
        if (not s.endswith('USDT') or taban in STABIL | HISSE_TOKENLARI
                or taban.endswith(('UP', 'DOWN', 'BULL', 'BEAR', 'USD'))):
            continue
        if len(bilgi['m']) < 90:
            continue
        x = np.array(bilgi['m'], float)
        assert np.all(np.diff(x[:, 0]) > 0)
        i = np.arange(89, len(x))
        i = i[(x[i, 0] >= gun[0]) & (x[i, 0] <= gun[-1]) & (x[i, 0] - x[i - 89, 0] == 89)]
        if not len(i):
            continue
        j = x[i, 0].astype(int) - gun[0]
        hacim = np.full(len(gun), -1.)
        artida = np.zeros(len(gun), bool)
        hacim[j] = pencere(x[:, 5], 90).mean(1)[i-89]
        artida[j] = x[i, 4] > x[i-7, 4]
        v.append(hacim)
        yukari.append(artida)
    v = np.array(v).T
    yukari = np.array(yukari).T
    sirali = np.argsort(-v, axis=1, kind='stable')
    kosul = {}
    for n in (20, 30):
        idx = sirali[:, :n]
        var = np.take_along_axis(v, idx, 1) >= 0
        say = var.sum(1)
        pozitif = (var & np.take_along_axis(yukari, idx, 1)).sum(1)
        kosul[n] = (say < 10) | (2 * pozitif >= say)
    return kosul, len(yukari.T)


def sinyaller(f, gen):
    ust = f[49:] > pencere(f, 50, axis=0).mean(2)
    m1 = ust[2:]
    tum = {'M1': m1, 'BTC_tut': np.tile([True, False], (len(m1), 1)),
           'ikisini_tut': np.ones_like(m1), 'nakit': np.zeros_like(m1)}
    for n in (2, 3):
        teyit = pencere(ust, n, axis=0).all(2)[3-n:]
        tum[f'D1_{n}'] = giris_filtresi(m1, teyit)
    for n in (5, 7):
        tum[f'D2_{n}'] = giris_filtresi(m1, m1, n)
    for n in (20, 30):
        tum[f'D3_{n}'] = giris_filtresi(m1, gen[n][:, None] & m1)
    return tum


def giris_filtresi(m1, uygun, bekle=0):
    sonuc = np.empty_like(m1)
    iceri = np.zeros(2, bool)
    son_cikis = np.full(2, -10000)
    for i, yukari in enumerate(m1):
        son_cikis[iceri & ~yukari] = i
        iceri = yukari & (iceri | (uygun[i] & (i - son_cikis > bekle)))
        sonuc[i] = iceri
    return sonuc


def portfoy(f, sinyal, maliyet, gecikme, btc_tut=False):
    """Nakit ve coin adetleriyle hesapla. Fiyatlara ve hedeflere yalnız o gün eriş."""
    nakit, adet, iceri = 1., [0., 0.], [False, False]
    deger = []
    giris, kapanan = {}, [[], []]
    for i, p in enumerate(f):
        istek = sinyal[i - gecikme] if i >= gecikme else [False, False]
        for j in (0, 1):
            if iceri[j] and not istek[j]:
                nakit += adet[j] * p[j] * (1 - maliyet)
                adet[j] = 0.
                t, alis = giris.pop(j)
                kapanan[j].append((t, i, 100 * (p[j] / alis * (1 - maliyet) / (1 + maliyet) - 1)))
                iceri[j] = False
        toplam = nakit + adet[0] * p[0] + adet[1] * p[1]
        yeni = [j for j in (0, 1) if istek[j] and not iceri[j]]
        if yeni:
            butce = min(toplam * (1. if btc_tut else .5), nakit / len(yeni))
            for j in yeni:
                if butce > 1e-14:
                    adet[j] = butce / (1 + maliyet) / p[j]
                    nakit -= butce
                    giris[j] = (i, p[j])
                    iceri[j] = True
        assert nakit > -1e-10
        deger.append(nakit + adet[0] * p[0] + adet[1] * p[1])
    deger[-1] = nakit + (deger[-1] - nakit) * (1 - maliyet)
    return np.asarray(deger), kapanan, list(giris)


def ozet(d):
    v = np.r_[1., d]
    return {'carpan': v[-1], 'yillik': 100 * (v[-1] ** (365.25 / (len(d) - 1)) - 1),
            'dus_usd_yuzde': 100 * (v / np.maximum.accumulate(v) - 1).min()}


def log_fark_alt(fark):
    """Dairesel 28 günlük eşlenmiş blokları topla. Son bloğu tam uzunluğa kırp."""
    n = len(fark)
    rng = np.random.default_rng(TOHUM)
    s = np.r_[0., np.cumsum(np.r_[fark, fark[:28]])]
    ix = rng.integers(0, n, (TEKRAR, math.ceil(n / 28)))
    bit = ix + 28
    bit[:, -1] = ix[:, -1] + (n % 28 or 28)
    return np.quantile((s[bit] - s[ix]).sum(1) / n, .05 / 6)


def test_et(yol):
    d = arsiv(yol, GUNLUK)['semboller']
    gun, fiyat = gunler_fiyat(d)
    gun = gun[51:]
    gen, sayi = genislik(d, gun)
    sinyal = sinyaller(fiyat, gen)
    f = fiyat[51:]
    matris, detay, log = {}, {}, {}
    for gec in (0, 1, 2):
        for k in MALIYET:
            senaryo = f'{gec}g_{round(k*10000)}bp'
            matris[senaryo] = {}
            for ad, sin in sinyal.items():
                deger, islem, acik = portfoy(f, sin, k, gec, ad == 'BTC_tut')
                matris[senaryo][ad] = ozet(deger)
                if k != .0015 or gec != 1:
                    continue
                log[ad] = np.diff(np.log(np.r_[1., deger]))
                detay[ad] = dict(matris[senaryo][ad])
                detay[ad]['coin'] = {}
                for j, x in enumerate(islem):
                    r = np.array([t[2] for t in x])
                    if not len(r):
                        continue
                    detay[ad]['coin'][SEMBOL[j]] = {
                        **dagilim(r), 'ortanca_gun': np.median([b-a for a, b, _ in x]),
                        'en_iyi_5_haric': np.sort(r)[:-5].mean() if len(r) > 5 else None,
                        'acik': j in acik}
                detay[ad]['yillara_gore'] = {y: 100 * np.expm1(sum(log[ad][i] for i, g in enumerate(gun)
                                                                 if tarih(g).startswith(y)))
                                               for y in sorted({tarih(g)[:4] for g in gun})}
    for ad in [x for x in detay if x.startswith('D')]:
        r = detay[ad]
        fark = log[ad] - log['M1']
        r['matris_ustun'] = sum(x[ad]['yillik'] > x['M1']['yillik'] for x in matris.values())
        r['yarilar'] = [np.expm1(x.sum()) * 100 for x in np.array_split(fark, 2)]
        r['dilimler'] = [np.expm1(x.sum()) * 100 for x in np.array_split(fark, 6)]
        r['gunluk_log_fark_alt_bp'] = log_fark_alt(fark) * 10000
        r['gecti'] = (r['matris_ustun'] == 9 and min(r['yarilar']) > 0 and sum(x > 0 for x in r['dilimler']) >= 4
                      and r['dus_usd_yuzde'] >= detay['M1']['dus_usd_yuzde'] - 5 and r['gunluk_log_fark_alt_bp'] > 0)
    aday = [x for x, y in [('D1_2', 'D1_3'), ('D2_5', 'D2_7'), ('D3_20', 'D3_30')]
            if detay[x]['gecti'] and detay[y]['gecti']]
    secim = max(aday, key=lambda x: detay[x]['gunluk_log_fark_alt_bp'], default='M1')
    return dict(sha256=GUNLUK, ilk=tarih(gun[0]), son=tarih(gun[-1]), gun=len(gun), arsiv=len(d), evren=sayi,
                secim=secim, ana=detay, matris=matris)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('kaynak')
    p.add_argument('cikti')
    args = p.parse_args()
    sonuc = test_et(args.kaynak)
    rapor(sonuc, args.cikti)
    print(sonuc['ilk'], sonuc['son'], sonuc['secim'])
    for ad, x in sonuc['ana'].items():
        print(ad, round(x['yillik'], 2), round(x['dus_usd_yuzde'], 2), x.get('matris_ustun'), x.get('gecti'))
