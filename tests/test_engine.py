from dataclasses import replace
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from coinbot.config import Config
from coinbot.engine import PaperEngine
from coinbot.store import Store
from coinbot.strategy import Candle, Signal

NOW = 1800000000.0


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "test.sqlite3"
        self.cfg = Config(symbols=("BTCUSDT", "ETHUSDT"))
        self.store = Store(self.path)
        self.engine = PaperEngine(self.store, self.cfg)
        self.quote = {s: dict(bid=99.9, ask=100, observed=NOW) for s in self.cfg.symbols}
        end = int(NOW * 1000) - 1
        self.series = {s: [Candle(end - 299999, 100, 101, 99, 100, 10, end)] for s in self.cfg.symbols}

    def buy(self, now=NOW, quotes=None):
        self.engine.update_quotes(quotes or self.quote, now)
        with patch("coinbot.engine.evaluate", return_value=Signal(90, True, 100, 1, ["test"])):
            self.engine.process(self.series, now)

    def test_duplicate_and_restart_do_not_double_buy(self):
        self.buy()
        self.engine = PaperEngine(Store(self.path), self.cfg)
        self.buy()
        s = self.store.snapshot()
        self.assertEqual(s["cash"], 900)
        self.assertEqual(len(s["positions"]), 2)
        self.assertEqual(sum(e["kind"] == "PAPER_BUY" for e in s["events"]), 2)

    def test_target_and_costs_are_accounted_once(self):
        self.buy()
        p = self.store.snapshot()["positions"]["BTCUSDT"]
        bid = p["target"] + .1
        q = {"BTCUSDT": dict(bid=bid, ask=bid + .1, observed=NOW + 1)}
        self.engine.update_quotes(q, NOW + 1)
        self.engine.update_quotes(q, NOW + 2)
        s = self.store.snapshot()
        expected = p["qty"] * bid * (1 - self.cfg.slippage) * (1 - self.cfg.fee)
        self.assertAlmostEqual(s["cash"], 900 + expected)
        self.assertEqual(len(s["trades"]), 1)
        self.assertAlmostEqual(s["trades"][0]["pnl"], expected - 50)
        self.assertEqual(s["trades"][0]["reason"], "target")

    def test_gap_stop_uses_current_bid_not_ideal_stop(self):
        self.buy()
        self.engine.update_quotes({"BTCUSDT": dict(bid=90, ask=90.1, observed=NOW + 1)}, NOW + 1)
        t = self.store.snapshot()["trades"][0]
        self.assertEqual(t["reason"], "stop")
        self.assertAlmostEqual(t["exit"], 90 * (1 - self.cfg.slippage))

    def test_stale_quote_cannot_open_or_close(self):
        old = {s: dict(bid=99.9, ask=100, observed=NOW - 20) for s in self.cfg.symbols}
        self.buy(quotes=old)
        self.assertEqual(self.store.snapshot()["positions"], {})
        self.assertTrue(all(s["action"] == "stale_quote" for s in self.store.snapshot()["signals"].values()))

    def test_daily_loss_pauses_buys_but_allows_exits(self):
        self.buy()
        self.engine.update_quotes({"BTCUSDT": dict(bid=20, ask=20.1, observed=NOW + 1)}, NOW + 1)
        self.assertLess(self.store.snapshot()["trades"][0]["pnl"], -30)
        for bars in self.series.values():
            bars[-1] = replace(bars[-1], end=bars[-1].end + 300000)
        new_time = NOW + 300
        quotes = {s: dict(bid=99.9, ask=100, observed=new_time) for s in self.cfg.symbols}
        self.buy(new_time, quotes)
        self.assertEqual(self.store.snapshot()["signals"]["BTCUSDT"]["action"], "daily_loss_limit")

    def test_position_limit(self):
        self.engine = PaperEngine(self.store, replace(self.cfg, max_positions=1))
        self.buy()
        self.assertEqual(len(self.store.snapshot()["positions"]), 1)
        self.assertEqual(self.store.snapshot()["cash"], 950)

    def test_wide_spread_blocks(self):
        q = {s: dict(bid=98, ask=100, observed=NOW) for s in self.cfg.symbols}
        self.buy(quotes=q)
        self.assertEqual(self.store.snapshot()["positions"], {})

    def test_pause_persists_and_exits_continue(self):
        self.buy()
        self.engine.pause(True)
        self.engine = PaperEngine(Store(self.path), self.cfg)
        self.assertTrue(self.store.snapshot()["paused"])
        self.engine.update_quotes({"BTCUSDT": dict(bid=90, ask=90.1, observed=NOW + 1)}, NOW + 1)
        self.assertEqual(len(self.store.snapshot()["trades"]), 1)

    def test_stale_bars_fail_without_consuming_signal(self):
        with self.assertRaises(ValueError):
            self.engine.process(self.series, NOW + 301)
        self.assertEqual(self.store.snapshot()["processed"], {})

    def test_transaction_rolls_back_both_cash_and_events(self):
        with self.assertRaises(RuntimeError):
            with self.store.transaction() as (s, event):
                s["cash"] -= 50
                event("PAPER_BUY", {})
                raise RuntimeError("interrupted write")
        self.assertEqual(self.store.snapshot()["cash"], 1000)
        self.assertEqual(self.store.snapshot()["events"], [])

    def test_timeout(self):
        self.buy()
        now = NOW + self.cfg.max_minutes * 60
        self.engine.update_quotes({"BTCUSDT": dict(bid=99.9, ask=100, observed=now)}, now)
        self.assertEqual(self.store.snapshot()["trades"][0]["reason"], "timeout")

    def test_dynamic_symbol_outside_initial_config_is_evaluated(self):
        self.series['NEWUSDT'] = self.series['BTCUSDT']
        self.engine.update_quotes({'NEWUSDT':dict(bid=99.9,ask=100,observed=NOW)},NOW)
        with patch('coinbot.engine.evaluate',return_value=Signal(90,True,100,1,['test'])):
            self.engine.process(self.series,NOW,symbols=['NEWUSDT'])
        self.assertIn('NEWUSDT',self.store.snapshot()['positions'])
