"""Yalnız çevrimdışı araştırma. Canlı tarayıcı bu modülleri ve NumPy'ı yüklemez."""
import datetime as dt
import hashlib
import json
import lzma
from pathlib import Path

import numpy as np

GUNLUK = "32909a2671ee8fdca385d6520b2d356b96641dda43cef95d563c97a09e7511f8"
SAATLIK = "ec35e5fed2e0d40a13cd90318cc0a6082ffa7ae78dd18d29e18d5f26037af085"
MALIYET = (.001, .0015, .0025)
TOHUM = 20261213
TEKRAR = 10000
EPOK = dt.date(1970, 1, 1)


def arsiv(yol, sha):
    yol = Path(yol)
    if hashlib.sha256(yol.read_bytes()).hexdigest() != sha:
        raise ValueError("Ön kayıttaki arşiv ile uyuşmuyor, yeni veri için yeni sınav açın.")
    with lzma.open(yol, "rt", encoding="utf-8") as f:
        return json.load(f)


def tarih(gun):
    return str(EPOK + dt.timedelta(days=int(gun)))


def rapor(d, dosya):
    def sade(x):
        if isinstance(x, dict):
            return {str(k): sade(v) for k, v in x.items()}
        if isinstance(x, (np.ndarray, list, tuple)):
            return [sade(t) for t in x]
        if isinstance(x, np.generic):
            x = x.item()
        return round(x, 7) if isinstance(x, float) else x
    Path(dosya).write_text(json.dumps(sade(d), ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")


def dagilim(x):
    x = np.asarray(x)
    if not len(x):
        return {"n": 0}
    return dict(n=len(x), isabet=100 * (x > 0).mean(), ortalama=x.mean(), ortanca=np.median(x),
                p10=np.quantile(x, .1), p25=np.quantile(x, .25), p75=np.quantile(x, .75),
                p90=np.quantile(x, .9), en_iyi=x.max(), en_kotu=x.min())
