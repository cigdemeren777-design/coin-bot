"""Public Binance market data only. No credentials or order endpoints."""
import json
import math
import time
import urllib.parse
import urllib.request
from .strategy import Candle

BASES = ("https://data-api.binance.vision", "https://api.binance.com")


def validate_bars(rows, server_ms):
    bars = []
    for row in rows:
        b = Candle(int(row[0]), *map(float, row[1:6]), int(row[6]))
        if b.end >= server_ms:
            continue
        if (not all(math.isfinite(x) for x in (b.open, b.high, b.low, b.close, b.volume))
                or min(b.open, b.high, b.low, b.close) <= 0 or b.volume < 0
                or b.high < max(b.open, b.close) or b.low > min(b.open, b.close)
                or b.time % 300000 or b.end != b.time + 299999):
            raise ValueError("Invalid candle")
        bars.append(b)
    if len(bars) < 211:
        raise ValueError("At least 211 closed candles required")
    if any(b.time - a.time != 300000 for a, b in zip(bars, bars[1:])):
        raise ValueError("Candle gap or duplicate")
    if not 0 <= server_ms - bars[-1].end <= 330000:
        raise ValueError("Stale candle series")
    return bars


class BinancePublic:
    def universe(self):
        info = self.get("/api/v3/exchangeInfo", {"permissions": "SPOT"})
        symbols = sorted({r["symbol"] for r in info["symbols"]
                          if r.get("status") == "TRADING" and r.get("quoteAsset") == "USDT"
                          and r.get("isSpotTradingAllowed", False)})
        if not symbols:
            raise ValueError("No active USDT spot symbols")
        return symbols

    def chart(self, symbol, interval):
        rows = self.get("/api/v3/klines", {"symbol": symbol, "interval": interval, "limit": 500})
        bars = []
        for row in rows:
            b = dict(time=int(row[0]) / 1000, open=float(row[1]), high=float(row[2]),
                     low=float(row[3]), close=float(row[4]), volume=float(row[5]))
            if (not all(math.isfinite(v) for v in b.values())
                    or min(b[k] for k in ("open", "high", "low", "close")) <= 0
                    or b["volume"] < 0 or b["high"] < max(b["open"], b["close"])
                    or b["low"] > min(b["open"], b["close"])
                    or (bars and b["time"] <= bars[-1]["time"])):
                raise ValueError("Invalid chart candle")
            bars.append(b)
        if not bars:
            raise ValueError("Empty chart")
        return {"symbol": symbol, "interval": interval, "candles": bars, "fetched_at": time.time()}

    def get(self, path, params=None):
        errors = []
        last_error = None
        for base in BASES:
            try:
                query = "?" + urllib.parse.urlencode(params) if params else ""
                req = urllib.request.Request(base + path + query, headers={"User-Agent": "CoinBotPaper/2"})
                with urllib.request.urlopen(req, timeout=8) as response:
                    return json.load(response)
            except Exception as exc:
                last_error = exc
                errors.append(base + ": " + type(exc).__name__ +
                              (" HTTP " + str(exc.code) if hasattr(exc, "code") else ""))
                # Never hammer another endpoint after rate limiting / IP ban.
                if getattr(exc, "code", None) in (418, 429):
                    raise RuntimeError("Binance rate limit; retry after backoff") from exc
        raise RuntimeError("Market data unavailable: " + ", ".join(errors)) from last_error

    def server_time(self):
        return int(self.get("/api/v3/time")["serverTime"])

    def bars(self, symbol, server_ms):
        return validate_bars(self.get("/api/v3/klines", {
            "symbol": symbol, "interval": "5m", "limit": 300}), server_ms)

    def quotes(self, symbols):
        # bookTicker uses the buy ask / sell bid rather than the last trade.
        path = "/api/v3/ticker/bookTicker"
        requested = set(symbols)
        if not requested:
            return {}
        if len(requested) > 20:
            raw = self.get(path)
        else:
            try:
                raw = self.get(path, {"symbols": json.dumps(list(symbols), separators=(",", ":"))})
            except RuntimeError as exc:
                if getattr(exc.__cause__, "code", None) != 400:
                    raise
                # Binance can reject an entire filtered request for an unknown symbol.
                raw = self.get(path)
        observed = time.time()
        out = {}
        for row in raw:
            if not isinstance(row, dict) or row.get("symbol") not in requested:
                continue
            try:
                bid, ask = float(row["bidPrice"]), float(row["askPrice"])
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            if not all(math.isfinite(v) and v > 0 for v in (bid, ask)) or ask < bid:
                continue
            out[row["symbol"]] = {"bid": bid, "ask": ask, "observed": observed}
        return out
