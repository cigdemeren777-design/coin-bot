"""Paper fills only. Account changes and signal consumption commit together."""
from dataclasses import asdict, replace
from datetime import datetime, timezone
import math
from .strategy import evaluate, btc_ok
from .audit import STRATEGY_VERSION, DATA_VERSION, decision_identity, fingerprint


class StaleSignalBars(ValueError):
    pass


class PaperEngine:
    def __init__(self, store, cfg):
        self.store, self.cfg = store, cfg

    def fresh(self, q, now):
        return bool(q and all(math.isfinite(q[k]) for k in ("bid", "ask", "observed"))
                    and q["ask"] >= q["bid"] > 0
                    and 0 <= now - q["observed"] <= self.cfg.max_quote_age)

    def update_quotes(self, quotes, now):
        with self.store.transaction() as (s, event):
            accepted = {}
            for symbol, quote in quotes.items():
                previous = s["quotes"].get(symbol)
                if self.fresh(quote, now) and (
                        previous is None or quote["observed"] > previous["observed"]):
                    accepted[symbol] = quote
            s["quotes"].update(accepted)
            for symbol, p in list(s["positions"].items()):
                q = accepted.get(symbol)
                if not self.fresh(q, now):
                    continue
                reason = ("stop" if q["bid"] <= p["stop"] else "target" if q["bid"] >= p["target"]
                          else "timeout" if now - p["opened"] >= p.get("max_minutes", self.cfg.max_minutes) * 60 else None)
                if reason:
                    self.close_position(s, event, symbol, p, q, now, reason)

    def sell(self, symbol, opened, now, quote):
        with self.store.transaction() as (s, event):
            position = s["positions"].get(symbol)
            if not position or position["opened"] != opened:
                raise ValueError("Bu açık işlem artık mevcut değil.")
            engine = PaperEngine(self.store, replace(self.cfg, **s.get("settings", {})))
            if not engine.fresh(quote, now):
                raise ValueError("Güncel fiyat yok. Biraz sonra tekrar dene.")
            stored = s["quotes"].get(symbol)
            if engine.fresh(stored, now) and stored["observed"] > quote["observed"]:
                quote = stored
            s["quotes"][symbol] = quote
            engine.close_position(s, event, symbol, position, quote, now, "manual")

    def close_position(self, s, event, symbol, p, q, now, reason):
        fill = q["bid"] * (1 - self.cfg.slippage)
        proceeds = p["qty"] * fill * (1 - self.cfg.fee)
        trade = dict(symbol=symbol, entry=p["entry"], exit=fill, cost=p["cost"],
                     proceeds=proceeds, pnl=proceeds - p["cost"],
                     opened=p["opened"], closed=now, reason=reason)
        for key in ("signal_id", "settings_version", "strategy_version"):
            if key in p:
                trade[key] = p[key]
        trade["exit_settings_version"] = event.settings(self.cfg)
        s["cash"] += proceeds
        s["trades"].append(trade)
        del s["positions"][symbol]
        s["cooldown"][symbol] = now + self.cfg.cooldown_minutes * 60
        event("PAPER_SELL", trade)

    def process(self, series, now, symbols=None):
        cfg = self.cfg
        btc_bars = series["BTCUSDT"]
        candidates = []
        for symbol in (cfg.symbols if symbols is None else symbols):
            bars = series[symbol]
            # Never evaluate against a different BTC candle or stale historical bars.
            if bars[-1].end != btc_bars[-1].end or not 0 <= now * 1000 - bars[-1].end < 300000:
                raise StaleSignalBars("Unsynchronized or stale signal bars")
            candidates.append((symbol, bars[-1].end, evaluate(bars, cfg, btc_ok(btc_bars))))
        candidates.sort(key=lambda c: (-c[2].score, c[0]))
        retain_negative = self.store.has_audit_space()
        with self.store.transaction() as (s, event):
            s["health"]["negative_audit_enabled"] = retain_negative
            version = event.settings(cfg)
            for symbol, candle, sig in candidates:
                if candle <= s["processed"].get(symbol, 0):
                    continue
                s["processed"][symbol] = candle
                result = dict(symbol=symbol, candle=candle, **asdict(sig),
                              signal_id=decision_identity(symbol, candle),
                              settings_version=version, strategy_version=STRATEGY_VERSION,
                              data_version=DATA_VERSION, decision_time=now,
                              bar_open=series[symbol][-1].time, bar_close=candle,
                              btc_bar_close=btc_bars[-1].end, bar_closed=True,
                              input_hash=fingerprint({"symbol": [asdict(b) for b in series[symbol]],
                                                      "btc": [asdict(b) for b in btc_bars]}))
                s["signals"][symbol] = result
                if not sig.signal:
                    result["action"] = "no_signal"
                    if retain_negative:
                        event.decision(result)
                    continue
                q = s["quotes"].get(symbol)
                today = datetime.fromtimestamp(now, timezone.utc).date()
                pnl = sum(t["pnl"] for t in s["trades"]
                          if datetime.fromtimestamp(t["closed"], timezone.utc).date() == today)
                reason = None
                if s["paused"] or not cfg.auto_buy:
                    reason = "automatic_buy_disabled"
                elif not self.fresh(q, now):
                    reason = "stale_quote"
                elif (q["ask"] / q["bid"] - 1) > .005:
                    reason = "spread_too_wide"
                elif q["ask"] > sig.price * 1.005 or q["bid"] <= sig.price - sig.stop_dist:
                    reason = "price_moved"
                elif symbol in s["positions"] or len(s["positions"]) >= cfg.max_positions:
                    reason = "position_limit"
                elif s["cash"] < cfg.stake:
                    reason = "insufficient_cash"
                elif cfg.daily_loss and pnl <= -cfg.daily_loss:
                    reason = "daily_loss_limit"
                elif s["cooldown"].get(symbol, 0) > now:
                    reason = "cooldown"
                result["action"] = reason or "PAPER_BUY"
                result["quote"] = dict(q) if q else None
                if not event.decision(result):
                    result["action"] = "duplicate_decision"
                    continue
                event("SIGNAL", result)
                if reason:
                    continue
                fill = q["ask"] * (1 + cfg.slippage)
                p = dict(symbol=symbol, entry=fill, qty=cfg.stake / fill * (1 - cfg.fee),
                         cost=cfg.stake, stop=fill - sig.stop_dist,
                         target=fill + sig.stop_dist * cfg.reward_ratio, opened=now,
                         signal_id=result["signal_id"], settings_version=version,
                         strategy_version=STRATEGY_VERSION, max_minutes=cfg.max_minutes)
                s["positions"][symbol] = p
                s["cash"] -= cfg.stake
                event("PAPER_BUY", p)

    def heartbeat(self, status, now, error=None, scan=False):
        with self.store.transaction() as (s, event):
            h = s["health"]
            if status != h.get("status") or error != h.get("error"):
                event("HEALTH", dict(status=status, error=error))
            h.update(status=status, heartbeat=now, error=error)
            if scan:
                h["last_scan"] = now

    def pause(self, paused):
        with self.store.transaction() as (s, event):
            s["paused"] = paused
            event("PAUSE" if paused else "RESUME", {"paused": paused})
