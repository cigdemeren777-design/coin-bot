"""Paper fills only. Account changes and signal consumption commit together."""
from dataclasses import asdict, replace
from datetime import datetime, timezone
import math
import time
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
                # A stored quote from the "future" (system clock stepped back) or an
                # expired one must not block newer data, or stops would freeze.
                if self.fresh(quote, now) and (
                        not self.fresh(previous, now) or quote["observed"] > previous["observed"]):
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

    def process(self, series, now, symbols=None, defer=False):
        """Evaluate closed bars. With defer=True actionable signals are queued in
        state["pending"] and bought later by flush_pending(), so a universe scan
        split into batches can rank every signal before filling position slots."""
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
                if defer:
                    result["action"] = "pending"
                    s.setdefault("pending", {})[symbol] = result["signal_id"]
                    continue
                q = s["quotes"].get(symbol)
                reason = self.buy_block(s, symbol, asdict(sig), q, now)
                result["action"] = reason or "PAPER_BUY"
                result["quote"] = dict(q) if q else None
                if not event.decision(result):
                    result["action"] = "duplicate_decision"
                    continue
                event("SIGNAL", result)
                if reason:
                    continue
                self.open_position(s, event, result, q, now, version)

    def flush_pending(self, now):
        """Decide queued signals best score first across the whole scan."""
        with self.store.transaction() as (s, event):
            queued = s.get("pending") or {}
            s["pending"] = {}
            items = []
            for symbol, signal_id in queued.items():
                result = s["signals"].get(symbol)
                if result and result["signal_id"] == signal_id and result.get("action") == "pending":
                    items.append((symbol, result))
            items.sort(key=lambda item: (-item[1]["score"], item[0]))
            version = event.settings(self.cfg)
            for symbol, result in items:
                q = s["quotes"].get(symbol)
                if not 0 <= now * 1000 - result["candle"] < 300000:
                    reason = "signal_expired"
                else:
                    reason = self.buy_block(s, symbol, result, q, now)
                result["action"] = reason or "PAPER_BUY"
                result["quote"] = dict(q) if q else None
                if not event.decision(result):
                    result["action"] = "duplicate_decision"
                    continue
                event("SIGNAL", result)
                if reason:
                    continue
                self.open_position(s, event, result, q, now, version)

    def buy_block(self, state, symbol, signal, quote, now, manual=False):
        cfg = self.cfg
        if not manual and (state["paused"] or not cfg.auto_buy):
            return "automatic_buy_disabled"
        if not self.fresh(quote, now):
            return "stale_quote"
        if quote["ask"] / quote["bid"] - 1 > .005:
            return "spread_too_wide"
        if (quote["ask"] > signal["price"] * 1.005
                or quote["bid"] <= signal["price"] - signal["stop_dist"]):
            return "price_moved"
        if symbol in state["positions"] or (not manual and len(state["positions"]) >= cfg.max_positions):
            return "position_limit"
        if state["cash"] < cfg.stake:
            return "insufficient_cash"
        today = datetime.fromtimestamp(now, timezone.utc).date()
        pnl = sum(t["pnl"] for t in state["trades"]
                  if datetime.fromtimestamp(t["closed"], timezone.utc).date() == today)
        if cfg.daily_loss and pnl <= -cfg.daily_loss:
            return "daily_loss_limit"
        if state["cooldown"].get(symbol, 0) > now:
            return "cooldown"
        return None

    def open_position(self, state, event, signal, quote, now, version, manual=False):
        cfg = self.cfg
        symbol = signal["symbol"]
        fill = quote["ask"] * (1 + cfg.slippage)
        distance = signal["stop_dist"]
        position = dict(symbol=symbol, entry=fill, qty=cfg.stake / fill * (1 - cfg.fee),
                        cost=cfg.stake, stop=fill - distance,
                        target=fill + distance * cfg.reward_ratio, opened=now,
                        signal_id=signal["signal_id"], settings_version=version,
                        strategy_version=STRATEGY_VERSION, max_minutes=cfg.max_minutes,
                        manual=manual)
        state["positions"][symbol] = position
        state["cash"] -= cfg.stake
        event("PAPER_BUY", position)

    def buy(self, symbol, candle, quote):
        with self.store.transaction() as (state, event):
            now = time.time()
            signal = state["signals"].get(symbol)
            if (not signal or not signal["signal"] or signal["candle"] != candle
                    or not 0 <= now * 1000 - candle < 300000
                    or signal["action"] in {"PAPER_BUY", "duplicate_decision"}):
                raise ValueError("Bu alım sinyali artık geçerli değil.")
            engine = PaperEngine(self.store, replace(self.cfg, **state.get("settings", {})))
            stored = state["quotes"].get(symbol)
            if quote and engine.fresh(stored, now) and stored["observed"] > quote["observed"]:
                quote = stored
            reason = engine.buy_block(state, symbol, signal, quote, now, manual=True)
            if reason:
                raise ValueError(reason)
            state["quotes"][symbol] = quote
            version = event.settings(engine.cfg)
            event("MANUAL_BUY", dict(signal_id=signal["signal_id"], symbol=symbol,
                                     candle=candle, settings_version=version, quote=quote))
            if signal["action"] == "pending":
                # Bought before the scan ranked it: record the decision now so the
                # queued entry can never buy the same signal a second time.
                state.get("pending", {}).pop(symbol, None)
                if not event.decision({**signal, "action": "PAPER_BUY", "manual": True,
                                       "quote": quote}):
                    raise ValueError("Bu alım sinyali artık geçerli değil.")
            signal["action"] = "PAPER_BUY"
            engine.open_position(state, event, signal, quote, now, version, manual=True)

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
