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


TOKEN = "test-admin-token-0123456789"
JSON = {"Content-Type": "application/json", "Authorization": "Bearer " + TOKEN}


class ServiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(Path(tmp.name) / "state.sqlite3")
        self.cfg = Config()
        self.market = Mock()
        self.market.chart.return_value = {"symbol": "BTCUSDT", "interval": "5m",
                                          "candles": [], "fetched_at": time.time()}
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.store, self.cfg, self.market, admin_token=TOKEN))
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

    def test_settings_save_with_token_and_persist(self):
        request = urllib.request.Request(self.url + "/api/settings", data=b'{"stake":75}', headers=JSON)
        with urllib.request.urlopen(request) as response:
            self.assertTrue(json.load(response)["ok"])
        self.assertEqual(self.store.snapshot()["settings"]["stake"],75)
        invalid=urllib.request.Request(self.url+"/api/settings",data=b'{"max_positions":999}', headers=JSON)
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
                headers=JSON))
        self.market.quotes.return_value = {}
        with self.assertRaises(urllib.error.HTTPError) as stale:
            request()
        self.assertEqual(stale.exception.code, 409)
        with self.store.transaction() as (state, _):
            state["quotes"]["BTCUSDT"] = dict(bid=101, ask=102, observed=time.time())
        with self.store.transaction() as (state, _):
            state["quotes"]["BTCUSDT"] = dict(bid=99, ask=100, observed=time.time() - 1)
        self.market.quotes.return_value = {"BTCUSDT": dict(bid=101, ask=102, observed=time.time())}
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

    def test_cross_origin_and_plain_text_settings_are_rejected(self):
        for headers, status in [
            ({**JSON, "Content-Type": "text/plain"}, 415),
            ({**JSON, "Origin": "https://other.example"}, 403),
        ]:
            request = urllib.request.Request(
                self.url + "/api/settings", data=b'{"auto_buy":false}', headers=headers)
            with self.assertRaises(urllib.error.HTTPError) as rejected:
                urllib.request.urlopen(request)
            self.assertEqual(rejected.exception.code, status)
        self.assertNotIn("settings", self.store.snapshot())

    def test_scan_continues_after_stale_group(self):
        from coinbot.engine import StaleSignalBars
        from coinbot.service import scan_market
        from coinbot.strategy import Candle

        stop = threading.Event()
        engine = PaperEngine(self.store, self.cfg)
        symbols = [f"TEST{i:02}USDT" for i in range(25)]
        self.market.universe.return_value = symbols
        self.market.server_time.side_effect = lambda: int(time.time() * 1000)
        self.market.bars.return_value = [Candle(0, 100, 101, 99, 100, 1, 299999)]
        self.market.quotes.side_effect = lambda batch: {
            symbol: dict(bid=99, ask=100, observed=time.time()) for symbol in batch
        }

        def process(series, now, symbols, defer=False):
            if symbols[0] == "TEST12USDT":
                raise StaleSignalBars()
            if symbols[0] == "TEST24USDT":
                stop.set()

        with patch.object(PaperEngine, "process", side_effect=process) as run:
            with patch.object(stop, "wait", side_effect=lambda _: stop.is_set()):
                scan_market(engine, stop, self.market)
        self.assertEqual(run.call_count, 3)
        self.assertEqual(self.store.snapshot()["scan_progress"],
                         {"done": 25, "total": 25, "errors": 12})

    def test_manual_buy_can_exceed_limit_but_cannot_reuse_signal(self):
        from coinbot.strategy import Candle, Signal

        cfg = self.cfg
        engine = PaperEngine(self.store, cfg)
        now = time.time()
        candle = int(now * 1000) - 1000
        bar = Candle(candle - 299999, 100, 101, 99, 100, 1, candle)
        with self.store.transaction() as (state, _):
            state["positions"] = {symbol: {} for symbol in ("AUSDT", "BUSDT", "CUSDT")}
            state["quotes"]["ETHUSDT"] = dict(bid=99.9, ask=100, observed=now)
        with patch("coinbot.engine.evaluate", return_value=Signal(95, True, 100, 1, [])):
            engine.process({"BTCUSDT": [bar], "ETHUSDT": [bar]}, now, ["ETHUSDT"])
        self.assertEqual(self.store.snapshot()["signals"]["ETHUSDT"]["action"], "position_limit")

        self.market.quotes.return_value = {"ETHUSDT": dict(bid=99.9, ask=100, observed=time.time())}
        request = urllib.request.Request(
            self.url + "/api/paper/buy",
            data=json.dumps({"symbol": "ETHUSDT", "candle": candle}).encode(),
            headers=JSON)
        with urllib.request.urlopen(request) as response:
            self.assertTrue(json.load(response)["ok"])
        state = self.store.snapshot()
        self.assertEqual(len(state["positions"]), cfg.max_positions + 1)
        self.assertTrue(state["positions"]["ETHUSDT"]["manual"])
        self.assertEqual(state["cash"], 1000 - cfg.stake)
        with self.store.transaction() as (state, _):
            del state["positions"]["ETHUSDT"]
        with self.assertRaises(urllib.error.HTTPError) as duplicate:
            urllib.request.urlopen(request)
        self.assertEqual(duplicate.exception.code, 409)
        self.assertEqual(self.store.snapshot()["cash"], 1000 - cfg.stake)

    def test_write_endpoints_require_token(self):
        def post(path, headers, handler_url=None):
            request = urllib.request.Request((handler_url or self.url) + path,
                                             data=b'{"auto_buy":false}', headers=headers)
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(request)
            return ctx.exception.code
        for path in ("/api/settings", "/api/paper/sell", "/api/paper/buy"):
            self.assertEqual(post(path, {"Content-Type": "application/json"}), 401)
            self.assertEqual(post(path, {**JSON, "Authorization": "Bearer wrong-token-0123456789"}), 401)
        # Without a configured token every write is refused, even with a header.
        open_server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.store, self.cfg, self.market))
        threading.Thread(target=open_server.serve_forever, daemon=True).start()
        self.addCleanup(open_server.server_close)
        self.addCleanup(open_server.shutdown)
        self.assertEqual(post("/api/settings", JSON, "http://127.0.0.1:%d" % open_server.server_port), 503)
        self.assertNotIn("settings", self.store.snapshot())

    def test_scan_buys_best_signal_across_batches(self):
        from coinbot.service import scan_market
        from coinbot.strategy import Candle, Signal

        with self.store.transaction() as (state, _):
            state["settings"] = {"max_positions": 1}
        stop = threading.Event()
        engine = PaperEngine(self.store, self.cfg)
        # 13 symbols plus BTC -> two batches; the best signal is alphabetically last.
        symbols = sorted([f"TEST{i:02}USDT" for i in range(13)] + ["BTCUSDT"])
        scores = {s: 80 for s in symbols if s != "BTCUSDT"}
        scores["TEST12USDT"] = 95
        end = int(time.time() * 1000) - 1000
        bars = {s: [Candle(end - 299999, 100, 101, 99, 100, 1, end)] for s in symbols}
        owner = {id(b): s for s, b in bars.items()}
        self.market.universe.return_value = symbols
        self.market.server_time.side_effect = lambda: int(time.time() * 1000)
        self.market.bars.side_effect = lambda symbol, _: bars[symbol]
        self.market.quotes.side_effect = lambda batch: {
            symbol: dict(bid=99.95, ask=100, observed=time.time()) for symbol in batch}

        def evaluate(series, cfg, btc):
            score = scores.get(owner[id(series)], 0)
            return Signal(score, score > 0, 100, 1, [])

        def wait(_):
            if self.store.snapshot().get("scan_progress", {}).get("done") == len(symbols):
                stop.set()
            return stop.is_set()
        with patch("coinbot.engine.evaluate", side_effect=evaluate), \
                patch.object(stop, "wait", side_effect=wait):
            scan_market(engine, stop, self.market)
        state = self.store.snapshot()
        self.assertEqual(list(state["positions"]), ["TEST12USDT"])
        self.assertEqual(state["signals"]["TEST00USDT"]["action"], "position_limit")
        self.assertEqual(state["pending"], {})
