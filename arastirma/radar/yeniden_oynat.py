"""Araştırma motorundan bağımsız olarak M1'in canlı defterini gün gün sınar."""
import argparse
import datetime
import hashlib
import json
import lzma
import math
from pathlib import Path
import statistics
import sys

KOK = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(KOK))
from botlar import radar
from botlar.ortak import Mum


def denetle(yol):
    rapor = json.loads(Path(__file__).with_name("gunluk.json").read_text())
    if hashlib.sha256(yol.read_bytes()).hexdigest() != rapor["sha256"]:
        raise ValueError("Günlük arşiv sürümü farklı")
    with lzma.open(yol, "rt") as f:
        gunluk = json.load(f)["semboller"]
    veriler = {}
    for s in radar.PARITELER:
        veriler[s] = [Mum([g*86400000, o, h, l, c, 1, 0, v, 1, 0]) for g, o, h, l, c, v in gunluk[s]["m"]]
    bas = (datetime.date.fromisoformat(rapor["ilk"])-datetime.date(1970, 1, 1)).days
    konum = {s: next(i for i, x in enumerate(m) if x.t == bas*86400000) for s, m in veriler.items()}
    hafiza, zirve, dusus = {}, 1., 0.
    for i in range(rapor["gun"]):
        kapanis = (bas+i+1)*86400
        # Canlı kodun erişebildiği son günlük mumları, yalnız bugün kapanmış kısmıyla sun.
        g = {s: m[max(0, konum[s]+i-399):konum[s]+i+1] for s, m in veriler.items()}
        x = radar.gunluk(hafiza, g, kapanis+1800)
        assert x["gecerli"] and x["karne"]["son"] == kapanis
        k = hafiza["M1"]
        deger = k["nakit"] + sum(y["adet"]*g[s][-1].c for s, y in k["acik"].items())
        if i == rapor["gun"]-1:
            deger = 1+x["karne"]["net"]/100
        zirve = max(zirve, deger)
        dusus = min(dusus, (deger/zirve-1)*100)
    m1 = rapor["ana"]["M1"]
    assert math.isclose(deger, m1["carpan"], abs_tol=1.e-6)
    assert math.isclose(dusus, m1["dus_usd_yuzde"], abs_tol=1.e-6)
    for s, kayit in m1["coin"].items():
        r = [x["net"] for x in k["biten"] if x["s"] == s]
        assert len(r) == kayit["n"]
        assert math.isclose(statistics.median(r), kayit["ortanca"], abs_tol=1.e-5)
        assert math.isclose(statistics.mean(r), kayit["ortalama"], abs_tol=1.e-5)
        print(s, len(r), "işlem, net ortanca", statistics.median(r))
    print(rapor["gun"], "gün, çarpan", round(deger, 5), "düşüş", round(dusus, 5))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument('kaynak', type=Path)
    denetle(p.parse_args().kaynak)
