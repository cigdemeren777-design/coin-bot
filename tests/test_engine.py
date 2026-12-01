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

    def test_audit_versions_follow_entry_and_exit(self):
        import json
        self.buy()
        position = self.store.snapshot()['positions']['BTCUSDT']
        original_version = position['settings_version']
        self.engine.cfg = replace(self.cfg, stake=75)
        self.engine.update_quotes({'BTCUSDT': dict(bid=90, ask=90.1, observed=NOW+1)}, NOW+1)
        trade = self.store.snapshot()['trades'][0]
        self.assertEqual(trade['settings_version'], original_version)
        self.assertEqual(trade['signal_id'], position['signal_id'])
        self.assertNotEqual(trade['exit_settings_version'], original_version)
        with self.store.connect() as db:
            body = json.loads(db.execute('SELECT body FROM settings_versions WHERE version=?',
                                        (original_version,)).fetchone()[0])
            self.assertEqual(body['stake'], 50)
            decision = json.loads(db.execute('SELECT body FROM decisions WHERE signal_id=?',
                                            (position['signal_id'],)).fetchone()[0])
            self.assertEqual(decision['btc_bar_close'], decision['bar_close'])
            self.assertTrue(decision['bar_closed'])
            self.assertEqual(decision['decision_time'], NOW)

    def test_unique_decision_blocks_buy_even_if_processed_marker_is_lost(self):
        self.buy()
        with self.store.transaction() as (s, event):
            s['processed'] = {}
            s['positions'] = {}
        self.engine.cfg = replace(self.cfg, stake=75)
        self.buy()
        self.assertEqual(self.store.snapshot()['cash'], 900)
        self.assertEqual(self.store.snapshot()['positions'], {})
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM decisions').fetchone()[0], 2)

    def test_negative_decisions_are_audited(self):
        import json
        with patch('coinbot.engine.evaluate', return_value=Signal(20, False, 100, 1, ['weak'])):
            self.engine.process(self.series, NOW)
        with self.store.connect() as db:
            rows = db.execute('SELECT body FROM decisions').fetchall()
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(json.loads(r[0])['action'] == 'no_signal' for r in rows))

    def test_audit_is_immutable_and_rolls_back_with_account(self):
        import sqlite3
        with self.assertRaises(RuntimeError):
            with self.store.transaction() as (s, event):
                version = event.settings(self.cfg)
                event.decision(dict(signal_id='rollback', settings_version=version))
                s['cash'] = 1
                raise RuntimeError('failure before commit')
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM decisions').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT count(*) FROM settings_versions').fetchone()[0], 0)
        self.buy()
        Store(self.path)  # Additive schema is safe on restart with existing trades.
        for table in ('events', 'settings_versions', 'decisions'):
            with self.store.connect() as db:
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(f'DELETE FROM {table}')
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(f"UPDATE {table} SET body='{{}}'")

    def test_partial_quotes_stop_one_position_and_older_quote_is_ignored(self):
        self.buy()
        self.engine.update_quotes({"BTCUSDT": dict(bid=99.9, ask=100, observed=NOW + 2)}, NOW + 2)
        self.engine.update_quotes({"BTCUSDT": dict(bid=90, ask=91, observed=NOW + 1)}, NOW + 3)
        state = self.store.snapshot()
        self.assertEqual(state["quotes"]["BTCUSDT"]["observed"], NOW + 2)
        self.assertFalse(state["trades"])
        self.engine.update_quotes({"BTCUSDT": dict(bid=90, ask=91, observed=NOW + 4)}, NOW + 4)
        state = self.store.snapshot()
        self.assertEqual(list(state["positions"]), ["ETHUSDT"])
        self.assertEqual(state["trades"][0]["reason"], "stop")

    def test_open_position_keeps_original_timeout(self):
        self.buy()
        self.engine.cfg = replace(self.cfg, max_minutes=5)
        self.engine.update_quotes({"BTCUSDT": dict(bid=99.9, ask=100, observed=NOW + 600)}, NOW + 600)
        self.assertIn("BTCUSDT", self.store.snapshot()["positions"])

    def test_clock_stepping_back_does_not_freeze_stops(self):
        self.buy()
        # Quote stored at NOW + 30, then the system clock steps back to NOW + 5.
        self.engine.update_quotes({"BTCUSDT": dict(bid=99.9, ask=100, observed=NOW + 30)}, NOW + 30)
        self.engine.update_quotes({"BTCUSDT": dict(bid=90, ask=91, observed=NOW + 5)}, NOW + 5)
        state = self.store.snapshot()
        self.assertNotIn("BTCUSDT", state["positions"])
        self.assertEqual(state["trades"][0]["reason"], "stop")

    def queue(self, now=NOW):
        self.engine.update_quotes(self.quote, now)
        with patch("coinbot.engine.evaluate", return_value=Signal(90, True, 100, 1, ["test"])):
            self.engine.process(self.series, now, defer=True)

    def test_deferred_signal_expires_after_its_candle_window(self):
        self.queue()
        self.assertEqual(self.store.snapshot()["signals"]["ETHUSDT"]["action"], "pending")
        later = NOW + 301
        self.engine.update_quotes({s: dict(bid=99.9, ask=100, observed=later) for s in self.cfg.symbols}, later)
        self.engine.flush_pending(later)
        state = self.store.snapshot()
        self.assertEqual(state["positions"], {})
        self.assertEqual(state["cash"], 1000)
        self.assertEqual(state["signals"]["ETHUSDT"]["action"], "signal_expired")
        self.assertEqual(state["pending"], {})

    def test_manual_buy_of_pending_signal_is_not_bought_again_by_flush(self):
        self.queue()
        candle = self.store.snapshot()["signals"]["ETHUSDT"]["candle"]
        with patch("coinbot.engine.time.time", return_value=NOW + 1):
            self.engine.buy("ETHUSDT", candle, dict(bid=99.9, ask=100, observed=NOW + 1))
        self.engine.flush_pending(NOW + 2)
        state = self.store.snapshot()
        self.assertEqual(sorted(state["positions"]), ["BTCUSDT", "ETHUSDT"])
        self.assertEqual(state["cash"], 900)
        self.assertEqual(sum(e["kind"] == "PAPER_BUY" for e in state["events"]), 2)
