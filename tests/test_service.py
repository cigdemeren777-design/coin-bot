from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch, Mock

from coinbot.config import Config
from coinbot.engine import PaperEngine
from coinbot.service import make_handler, worker
from coinbot.store import Store


class ServiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name) / "state.sqlite3")
        self.cfg = Config()
        self.market = Mock()
        self.market.chart.return_value = {"symbol": "BTCUSDT", "interval": "5m",
                                          "candles": [], "fetched_at": time.time()}
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.store, self.cfg, self.market))
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = "http://127.0.0.1:" + str(self.server.server_port)

    def test_dashboard_and_api(self):
        with urllib.request.urlopen(self.url) as r:
            self.assertIn("Coin Tarayıcı", r.read().decode())
        with urllib.request.urlopen(self.url + "/api/state") as r:
            s = json.load(r)
            self.assertEqual(s["mode"], "paper")
            self.assertEqual(s["cash"], 1000)
            self.assertFalse(s["ready"])

    def test_chart_is_cached_and_validates_symbol_and_interval(self):
        for _ in range(2):
            with urllib.request.urlopen(self.url + "/api/chart?symbol=BTCUSDT&interval=5m") as r:
                self.assertEqual(json.load(r)["symbol"], "BTCUSDT")
        self.market.chart.assert_called_once_with("BTCUSDT", "5m")
        for query in ("symbol=INVALID&interval=5m", "symbol=BTCUSDT&interval=bad"):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(self.url + "/api/chart?" + query)
            self.assertEqual(ctx.exception.code, 400)
        self.assertEqual(self.market.chart.call_count, 1)

    def test_chart_failure_is_reported_without_fake_prices(self):
        self.market.chart.side_effect = RuntimeError("network failure")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(self.url + "/api/chart?symbol=ETHUSDT")
        self.assertEqual(ctx.exception.code, 502)

    def test_readiness_tracks_worker(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(self.url + "/readyz")
        self.assertEqual(ctx.exception.code, 503)
        engine = PaperEngine(self.store, self.cfg)
        engine.heartbeat("running", time.time(), scan=True)
        with urllib.request.urlopen(self.url + "/readyz") as r:
            self.assertTrue(json.load(r)["ok"])

    def test_no_http_trading_endpoint(self):
        request = urllib.request.Request(self.url + "/api/buy", data=b"{}")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(request)
        self.assertEqual(ctx.exception.code, 404)

    def test_market_error_is_visible_and_never_buys(self):
        class StopAfterFailure:
            stopped = False
            def is_set(self): return self.stopped
            def wait(self, seconds): self.stopped = True
        engine = PaperEngine(self.store, self.cfg)
        with patch("coinbot.service.BinancePublic") as market:
            market.return_value.quotes.side_effect = RuntimeError("network unavailable")
            worker(engine, StopAfterFailure())
        s = self.store.snapshot()
        self.assertEqual(s["positions"], {})
        self.assertTrue(any(e["kind"] == "HEALTH" and e["body"].get("status") == "degraded" for e in s["events"]))

    def test_live_mode_rejected(self):
        with patch.dict("os.environ", {"COINBOT_MODE": "live"}):
            with self.assertRaises(ValueError):
                Config.from_env()

    def test_settings_save_without_password_and_persist(self):
        request = urllib.request.Request(self.url + "/api/settings", data=b'{"stake":75}', headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(request) as response:
            self.assertTrue(json.load(response)["ok"])
        self.assertEqual(self.store.snapshot()["settings"]["stake"],75)
        invalid=urllib.request.Request(self.url+"/api/settings",data=b'{"max_positions":999}')
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(invalid)
        self.assertEqual(ctx.exception.code,400)
        self.assertEqual(self.store.snapshot()["settings"],{"stake":75})

    def test_manual_paper_sale_requires_fresh_quote_and_closes_once(self):
        now = time.time()
        with self.store.transaction() as (state, _):
            state["cash"] -= 50
            state["positions"]["BTCUSDT"] = dict(
                entry=100, qty=.5, cost=50, opened=now, stop=95, target=110)
        def request():
            return urllib.request.urlopen(urllib.request.Request(
                self.url + "/api/paper/sell",
                data=json.dumps(dict(symbol="BTCUSDT", opened=now)).encode(),
                headers={"Content-Type": "application/json"}))
        with self.assertRaises(urllib.error.HTTPError) as stale:
            request()
        self.assertEqual(stale.exception.code, 409)
        with self.store.transaction() as (state, _):
            state["quotes"]["BTCUSDT"] = dict(bid=101, ask=102, observed=time.time())
        with request() as response:
            self.assertTrue(json.load(response)["ok"])
        with self.assertRaises(urllib.error.HTTPError) as duplicate:
            request()
        self.assertEqual(duplicate.exception.code, 409)
        state = self.store.snapshot()
        self.assertEqual(state["positions"], {})
        self.assertEqual([trade["reason"] for trade in state["trades"]], ["manual"])
        self.assertAlmostEqual(state["cash"], 950 + .5 * 101 *
                               (1 - self.cfg.slippage) * (1 - self.cfg.fee))
