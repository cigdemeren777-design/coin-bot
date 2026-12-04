"""Hourly paper execution shared by monitoring and historical replay."""
from dataclasses import dataclass
import math
import statistics

SAAT = 3_600_000


@dataclass(frozen=True)
class Kosullar:
    sermaye: float = 10_000
    tutar: float = 1_000
    azami_acik: int = 5
    komisyon_bps: float = 10
    spread_bps: float = 5
    slippage_bps: float = 5

    def __post_init__(self):
        if not (type(self.azami_acik) is int and self.azami_acik > 0
                and 0 < self.tutar <= self.sermaye < math.inf):
            raise ValueError("Geçersiz sermaye, tutar veya pozisyon sınırı")
        if not all(0 <= x < 10000 for x in
                   (self.komisyon_bps, self.spread_bps, self.slippage_bps)):
            raise ValueError("Geçersiz maliyet")
        if self.spread_bps / 2 + self.slippage_bps >= 10000:
            raise ValueError("Satış maliyeti fiyatı sıfırlayamaz")

    def alis(self, fiyat):
        return fiyat * (1 + (self.spread_bps / 2 + self.slippage_bps) / 10000) * (1 + self.komisyon_bps / 10000)

    def satis(self, fiyat):
        return fiyat * (1 - (self.spread_bps / 2 + self.slippage_bps) / 10000) * (1 - self.komisyon_bps / 10000)

    def net(self, giris, cikis):
        return (self.satis(cikis) / self.alis(giris) - 1) * 100

    def yer_var(self, nakit, acik):
        return acik < self.azami_acik and nakit >= self.tutar


def cikis(mumlar, bas, son, hedef=None, stop=None):
    """First observable exit, using closed contiguous hours only.
    A stop wins an ambiguous bar. Gaps below stop fill at the open.
    A missing hour makes the eventual result unknowable.
    """
    beklenen = ((bas + SAAT - 1) // SAAT) * SAAT
    for m in mumlar:
        if m.t < beklenen:
            continue
        bitis = m.t + SAAT
        if bitis > son:
            break
        if m.t != beklenen:
            return None
        if stop is not None and m.l <= stop:
            return "STOP", min(stop, m.o), bitis
        if hedef is not None and m.h >= hedef:
            return "HEDEF", hedef, bitis
        if bitis + SAAT > son:
            return "SURE", m.c, bitis
        beklenen = bitis
    return None


def olcumler(egri, karlar, sermaye):
    zirve = sermaye
    dd = 0.0
    for _, deger in egri:
        zirve = max(zirve, deger)
        dd = max(dd, 1 - deger / zirve)
    gunler = {}
    for zaman, deger in egri:
        gunler[zaman // (24 * SAAT)] = deger
    degerler = [sermaye, *gunler.values()]
    r = [b / a - 1 for a, b in zip(degerler, degerler[1:]) if a > 0]
    ort = statistics.mean(r) if r else 0
    std = statistics.stdev(r) if len(r) > 1 else 0
    negatif = math.sqrt(sum(min(0, x) ** 2 for x in r) / len(r)) if len(r) > 1 else 0
    kar = sum(max(0, x) for x in karlar)
    zarar = -sum(min(0, x) for x in karlar)
    return dict(sermaye=sermaye, son_sermaye=egri[-1][1] if egri else sermaye,
                net_getiri=(degerler[-1] / sermaye - 1) * 100,
                profit_factor=kar / zarar if zarar else None,
                sharpe=ort / std * math.sqrt(365) if std else None,
                sortino=ort / negatif * math.sqrt(365) if negatif else None,
                max_drawdown=dd * 100, islem=len(karlar))
