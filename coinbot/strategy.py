"""Five-minute momentum rules ported from the original browser Core.

Only closed, contiguous bars enter this module. No network or account state.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Candle:
    time: int  # milliseconds, opening time
    open: float
    high: float
    low: float
    close: float
    volume: float
    end: int


@dataclass
class Signal:
    score: int = 0
    signal: bool = False
    price: float = 0
    stop_dist: float = 0
    reasons: list = field(default_factory=list)
    diagnosis: dict = field(default_factory=dict)


def ema(values, n):
    out = [None] * len(values)
    if len(values) < n:
        return out
    value = sum(values[:n]) / n
    out[n - 1] = value
    for i in range(n, len(values)):
        value = values[i] * (2 / (n + 1)) + value * (1 - 2 / (n + 1))
        out[i] = value
    return out


def rsi(values, n=14):
    gain = sum(max(values[i] - values[i - 1], 0) for i in range(1, n + 1)) / n
    loss = sum(max(values[i - 1] - values[i], 0) for i in range(1, n + 1)) / n
    for i in range(n + 1, len(values)):
        d = values[i] - values[i - 1]
        gain = (gain * (n - 1) + max(d, 0)) / n
        loss = (loss * (n - 1) + max(-d, 0)) / n
    return 100 if loss == 0 else 100 - 100 / (1 + gain / loss)


def atr(bars, n=14):
    tr = [max(b.high - b.low, abs(b.high - bars[i - 1].close),
              abs(b.low - bars[i - 1].close)) for i, b in enumerate(bars) if i]
    value = sum(tr[:n]) / n
    for v in tr[n:]:
        value = (value * (n - 1) + v) / n
    return value


def btc_ok(bars):
    return len(bars) >= 50 and bars[-1].close > ema([b.close for b in bars], 50)[-1]


def evaluate(bars, cfg, btc=True):
    if len(bars) < 211:
        return Signal(diagnosis={"blockers": ["insufficient_history"]})
    c = [b.close for b in bars]
    last = bars[-1]
    e20, e50, e200 = (ema(c, n)[-1] for n in (20, 50, 200))
    e12, e26 = ema(c, 12), ema(c, 26)
    line = [e12[i] - e26[i] for i in range(25, len(c))]
    sig = ema(line, 9)
    hist, prev = line[-1] - sig[-1], line[-2] - sig[-2]
    a, r = atr(bars), rsi(c)
    vavg = sum(b.volume for b in bars[-21:-1]) / 20
    vr = last.volume / vavg if vavg else 0
    hh = max(b.high for b in bars[-21:-1])
    s, why = 0, []
    if last.close > e50 > e200:
        s += 25; why.append("Fiyat > EMA50 > EMA200")
    elif last.close > e50:
        s += 10; why.append("Fiyat EMA50 üstünde")
    if hist > 0:
        s += 20 if hist > prev else 10
        why.append("MACD güçleniyor" if hist > prev else "MACD pozitif")
    if 52 <= r <= 70:
        s += 15; why.append("RSI sağlıklı bölgede")
    elif 70 < r <= 78:
        s += 5
    if vr >= 2:
        s += 20; why.append("Hacim en az 2 kat")
    elif vr >= 1.5:
        s += 12; why.append("Hacim en az 1,5 kat")
    elif vr >= 1.2:
        s += 5
    if last.close > hh:
        s += 20; why.append("20 mum zirvesi kırıldı")
    elif last.close > hh * .997:
        s += 8; why.append("Zirveye yakın")
    if last.close - e20 > 2.5 * a:
        s -= 20; why.append("Fiyat fazla uzamış")
    if last.close < last.open:
        s -= 10
    if not btc:
        s = min(s, 60); why.append("BTC filtresi alımı engelliyor")
    s = max(0, min(100, s))
    dist = max(cfg.stop_atr * a, last.close * cfg.min_stop_pct / 100)
    atr_pct = a / last.close * 100
    blockers = []
    if s < cfg.threshold:
        blockers.append("score_below_threshold")
    if not .15 <= atr_pct <= 5:
        blockers.append("atr_out_of_range")
    if not btc:
        blockers.append("btc_filter")
    return Signal(s, not blockers, last.close, dist, why,
                  {"threshold": cfg.threshold, "atr_pct": atr_pct, "blockers": blockers})
