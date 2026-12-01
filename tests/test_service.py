from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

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
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.store, self.cfg))
        thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = "http://127.0.0.1:" + str(self.server.server_port)

    def test_dashboard_and_api(self):
        with urllib.request.urlopen(self.url) as r:
            self.assertIn("CoinBot", r.read().decode())
        with urllib.request.urlopen(self.url + "/api/state") as r:
            s = json.load(r)
            self.assertEqual(s["mode"], "paper")
            self.assertEqual(s["cash"], 1000)
            self.assertFalse(s["ready"])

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
        self.assertEqual(ctx.exception.code, 501)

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
