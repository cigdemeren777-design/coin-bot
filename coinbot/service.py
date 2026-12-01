import argparse
from dataclasses import asdict, replace
import fcntl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import signal
import threading
import time
from urllib.parse import parse_qs, urlsplit

from .config import Config
from .engine import PaperEngine
from .market import BinancePublic
from .store import Store

LOG = logging.getLogger("coinbot")
PAGE = Path(__file__).with_name("dashboard.html")


def worker(engine, stop, market=None):
    market = market or BinancePublic()
    next_scan, backoff = 0, 5
    engine.heartbeat("starting", time.time())
    while not stop.is_set():
        try:
            state = engine.store.snapshot()
            engine.cfg = replace(engine.cfg, **state.get("settings", {}))
            symbols = sorted(set(engine.cfg.symbols) | set(state["positions"]) | {"BTCUSDT"})
            quotes = market.quotes(symbols)
            engine.update_quotes(quotes, time.time())
            scanned = False
            if time.monotonic() >= next_scan:
                server_ms = market.server_time()
                if abs(time.time() * 1000 - server_ms) > 5000:
                    raise ValueError("Server clock differs from Binance by more than 5 seconds")
                series = {s: market.bars(s, server_ms) for s in symbols}
                # Refresh after candle requests; a slow API cannot cause stale fills.
                engine.update_quotes(market.quotes(symbols), time.time())
                engine.process(series, time.time())
                next_scan = time.monotonic() + 60
                scanned = True
            engine.heartbeat("running", time.time(), scan=scanned)
            backoff = 5
        except Exception as exc:
            LOG.warning("Cycle failed: %s", exc)
            engine.heartbeat("degraded", time.time(), str(exc))
            backoff = min(backoff * 2, 120)
            next_scan = 0
        stop.wait(backoff)
    engine.heartbeat("stopped", time.time())


def make_handler(store, cfg, chart_market=None):
    chart_market = chart_market or BinancePublic()
    chart_cache, chart_lock = {}, threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path != "/api/settings":
                self.send_error(404)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 2048:
                    raise ValueError("Geçersiz istek boyutu")
                values = json.loads(self.rfile.read(length))
                limits = {"stake": (5,100000), "max_positions": (1,20), "threshold": (50,100),
                          "daily_loss": (0,100000), "max_minutes": (5,10080), "cooldown_minutes": (0,1440)}
                if not isinstance(values, dict) or set(values) - (set(limits) | {"auto_buy"}):
                    raise ValueError("Geçersiz ayar")
                for key, value in values.items():
                    if key == "auto_buy":
                        if type(value) is not bool:
                            raise ValueError("Otomatik alım açık veya kapalı olmalı")
                    elif type(value) not in (float, int) or not limits[key][0] <= value <= limits[key][1]:
                        raise ValueError("Ayar izin verilen aralıkta değil: " + key)
                    elif key in ("max_positions", "threshold", "max_minutes", "cooldown_minutes") and value != int(value):
                        raise ValueError("Tam sayı gerekli: " + key)
                with store.transaction() as (state, event):
                    merged = {**state.get("settings", {}), **values}
                    replace(cfg, **merged)
                    state["settings"] = merged
                    event("SETTINGS_UPDATED", values)
                self.chart_response({"ok": True, "settings": merged})
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                self.chart_response({"error": str(exc)}, 400)

        def do_GET(self):
            if urlsplit(self.path).path == "/api/chart":
                params = parse_qs(urlsplit(self.path).query)
                symbol = params.get("symbol", [""])[0]
                interval = params.get("interval", ["5m"])[0]
                allowed = set(cfg.symbols) | set(store.snapshot()["positions"])
                if symbol not in allowed or interval not in ("1m", "5m", "15m", "1h", "4h", "1d", "1w", "1M"):
                    self.chart_response({"error": "Geçersiz parite veya zaman dilimi"}, 400)
                    return
                try:
                    key = (symbol, interval)
                    with chart_lock:
                        cached = chart_cache.get(key)
                        if cached and time.time() - cached["fetched_at"] < 30:
                            data = cached
                        else:
                            data = chart_market.chart(symbol, interval)
                            chart_cache[key] = data
                    self.chart_response(data)
                except Exception as exc:
                    LOG.warning("Chart data failed: %s", exc)
                    self.chart_response({"error": "Grafik verisi alınamadı. Biraz sonra tekrar deneyin."}, 502)
                return
            if self.path == "/static/lightweight-charts.js":
                body = PAGE.with_name("static").joinpath("lightweight-charts.js").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/javascript; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path not in ("/", "/api/state", "/healthz", "/readyz"):
                self.send_error(404)
                return
            status = 200
            if self.path == "/":
                body, content_type = PAGE.read_bytes(), "text/html; charset=utf-8"
            else:
                state = store.snapshot()
                now = time.time()
                healthy = state["health"].get("status") == "running" and 0 <= now - state["health"]["heartbeat"] < 30
                if self.path in ("/healthz", "/readyz"):
                    # Liveness is HTTP-process health; readiness includes the market worker.
                    status = 200 if self.path == "/healthz" or healthy else 503
                    data = {"ok": status == 200, "mode": "paper", "worker": state["health"]}
                else:
                    state["config"] = asdict(replace(cfg, **state.get("settings", {})))
                    state["server_time"] = now
                    state["ready"] = healthy
                    # Never value stale positions as current equity.
                    fresh = all(0 <= now - state["quotes"].get(s, {}).get("observed", 0) <= cfg.max_quote_age
                                for s in state["positions"])
                    state["equity"] = state["cash"] + sum(
                        p["qty"] * state["quotes"][s]["bid"] * (1 - cfg.slippage) * (1 - cfg.fee)
                        for s, p in state["positions"].items()) if fresh else None
                    data = state
                body = json.dumps(data, allow_nan=False).encode()
                content_type = "application/json; charset=utf-8"
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def chart_response(self, data, status=200):
            body = json.dumps(data, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            LOG.debug(fmt, *args)
    return Handler


def main():
    parser = argparse.ArgumentParser(description="Read-only API and server-side paper engine")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "3000")))
    parser.add_argument("--db", default=os.getenv("COINBOT_DB", "data/coinbot.sqlite3"))
    parser.add_argument("--pause", choices=("on", "off"), help="Persistently pause/resume new paper buys; existing exits still run")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = Config.from_env()
    store = Store(args.db, cfg.starting_cash)
    engine = PaperEngine(store, cfg)
    if args.pause:
        engine.pause(args.pause == "on")
        print("New paper buys paused" if args.pause == "on" else "New paper buys resumed")
        return
    # One worker per account, including across processes and restarts.
    with open(str(args.db) + ".lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("Another worker already owns this database")
        stop = threading.Event()
        http = ThreadingHTTPServer((args.host, args.port), make_handler(store, cfg))
        thread = threading.Thread(target=worker, args=(engine, stop), daemon=True)
        thread.start()
        def shutdown(*_):
            stop.set()
            threading.Thread(target=http.shutdown, daemon=True).start()
        signal.signal(signal.SIGTERM, shutdown)
        signal.signal(signal.SIGINT, shutdown)
        LOG.info("Paper service: http://%s:%s (real orders unavailable)", args.host, args.port)
        try:
            http.serve_forever()
        finally:
            stop.set()
            thread.join(timeout=45)
            http.server_close()


if __name__ == "__main__":
    main()
