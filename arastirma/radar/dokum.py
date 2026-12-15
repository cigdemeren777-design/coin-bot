"""Dökümdeki sütunlardan sık kullanılanları NumPy dizilerine çevir."""
import argparse
import numpy as np

from ortak import SAATLIK, arsiv


def oku(yol):
    d = arsiv(yol, SAATLIK)
    return cevir(d, SAATLIK)


def cevir(d, sha):
    """Önceden doğrulanmış arşivi bellekte dönüştürür, sütunlar tüketilir."""
    a = {k: np.asarray(d[k]) for k in ('semboller', 'nolar')}
    for key in ('s', 'T', 'c', 'l', 'hi', 'v', 'h', 'atr', 'bt', 'ct', 'r'):
        a[key] = np.array(d['sutunlar'].pop(key), dtype=(np.int32 if key in ('s', 'T') else np.float64))
    k = d['sutunlar']['k']
    assert all(len(x) == len(a['nolar']) for x in k)
    a['k'] = np.frombuffer(''.join(k).encode('ascii'), np.uint8).reshape(len(k), -1).T.copy()
    if 'o' in d['sutunlar']:
        a['o'] = np.array(d['sutunlar'].pop('o'), np.float64)
    a['sha'] = np.array(sha)
    return a


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('kaynak')
    p.add_argument('cikti')
    arg = p.parse_args()
    veri = oku(arg.kaynak)
    for k, x in veri.items():
        if x.dtype.kind in 'fiu':
            print(k, x.shape, np.nanmin(x), np.nanmax(x), np.isnan(x).sum())
    np.savez(arg.cikti, **veri)
