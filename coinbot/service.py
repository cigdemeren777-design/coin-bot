import argparse
from dataclasses import asdict, replace
import fcntl
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path
import signal
import sqlite3
import threading
import time
from urllib.parse import parse_qs, urlsplit

from .config import Config
from .engine import PaperEngine, StaleSignalBars
from .market import BinancePublic
from .store import Store

LOG = logging.getLogger("coinbot")
PAGE = Path(__file__).with_name("dashboard.html")


# Queued signals are bought once the scan ends, or earlier if their candle is
# this old, so they are still decided inside their own five-minute window.
PENDING_FLUSH_AGE_MS = 240000


def flush_pending(scanner, market, force=False):
    state = scanner.store.snapshot()
    pending = state.get("pending") or {}
    if not pending:
        return
    if not force:
        candles = [state["signals"][s]["candle"] for s in pending if s in state["signals"]]
        if candles and time.time() * 1000 - min(candles) < PENDING_FLUSH_AGE_MS:
            return
    scanner.update_quotes(market.quotes(sorted(pending)), time.time())
    scanner.flush_pending(time.time())


def scan_market(engine, stop, market):
    from concurrent.futures import ThreadPoolExecutor
    while not stop.is_set():
        try:
            symbols = market.universe()
            with engine.store.transaction() as (state, event):
                state["universe"] = symbols
                state["scan_progress"] = {"done": 0, "total": len(symbols), "errors": 0}
                state["signals"] = {k:v for k,v in state["signals"].items() if k in symbols}
            errors = 0
            with ThreadPoolExecutor(max_workers=4) as pool:
                for start in range(0, len(symbols), 12):
                    if stop.is_set():
                        return
                    state = engine.store.snapshot()
                    cfg = replace(engine.cfg, **state.get("settings", {}))
                    scanner = PaperEngine(engine.store, cfg)
                    server_ms = market.server_time()
                    if abs(time.time()*1000-server_ms) > 5000:
                        raise ValueError("Clock out of sync")
                    btc = market.bars("BTCUSDT", server_ms)
                    batch = symbols[start:start+12]
                    futures = {s: pool.submit(market.bars, s, server_ms) for s in batch if s != "BTCUSDT"}
                    series = {"BTCUSDT": btc}
                    valid = []
                    for symbol in batch:
                        try:
                            bars = btc if symbol == "BTCUSDT" else futures[symbol].result()
                            if bars[-1].end != btc[-1].end:
                                raise ValueError("Mismatched candle")
                            series[symbol] = bars
                            valid.append(symbol)
                        except Exception as exc:
                            if "rate limit" in str(exc).lower():
                                raise
                            errors += 1
                    if valid:
                        quotes = market.quotes(valid)
                        scanner.update_quotes(quotes, time.time())
                        errors += len(valid) - len(quotes)
                        try:
                            scanner.process(series, time.time(), symbols=list(quotes), defer=True)
                        except StaleSignalBars:
                            errors += len(quotes)
                    flush_pending(scanner, market)
                    with engine.store.transaction() as (state, event):
                        state["scan_progress"] = {"done": min(start+12,len(symbols)), "total":len(symbols), "errors":errors}
                        state["health"]["last_scan"] = time.time()
                        state["health"].pop("scan_error", None)
                    stop.wait(2)
                flush_pending(scanner, market, force=True)
            stop.wait(10)
        except Exception as exc:
            LOG.warning("Universe scan failed: %s", exc)
            with engine.store.transaction() as (state, event):
                state["health"]["scan_error"] = str(exc)
            stop.wait(60)


def worker(engine, stop, market=None):
    market = market or BinancePublic()
    scanning = None
    engine.heartbeat("starting", time.time())
    while not stop.is_set():
        backoff = 5
        try:
            state = engine.store.snapshot()
            engine.cfg = replace(engine.cfg, **state.get("settings", {}))
            symbols = sorted(set(engine.cfg.symbols) | set(state["positions"]) | {"BTCUSDT"})
            quotes = market.quotes(symbols)
            engine.update_quotes(quotes, time.time())
            missing = sorted(set(symbols) - set(quotes))
            if not quotes:
                raise ValueError("No valid quotes")
            if scanning is None:
                scanning = threading.Thread(target=scan_market, args=(engine,stop,market), daemon=True)
                scanning.start()
            engine.heartbeat("running", time.time(), f"Missing quotes: {', '.join(missing)}" if missing else None)
        except Exception as exc:
            LOG.warning("Cycle failed: %s", exc)
            engine.heartbeat("degraded", time.time(), str(exc))
            backoff = 30
        stop.wait(backoff)
    if scanning:
        scanning.join(timeout=20)
    engine.heartbeat("stopped", time.time())


MIN_TOKEN_LENGTH = 16


def make_handler(store, cfg, chart_market=None, admin_token=None):
    """admin_token guards every write endpoint; without one, writes are refused."""
    chart_market = chart_market or BinancePublic()
    chart_cache, chart_lock = {}, threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path not in {"/api/settings", "/api/paper/sell", "/api/paper/buy"}:
                self.send_error(404)
                return
            if not admin_token:
                self.chart_response({"error": "Panelden değişiklik kapalı: sunucuda "
                                     "COINBOT_ADMIN_TOKEN ayarlanmamış.", "auth": "unconfigured"}, 503)
                return
            supplied = self.headers.get("Authorization", "")
            if not hmac.compare_digest(supplied.encode(), ("Bearer " + admin_token).encode()):
                self.chart_response({"error": "Erişim anahtarı geçersiz.", "auth": "required"}, 401)
                return
            try:
                origin = self.headers.get("Origin")
                if (self.headers.get("Sec-Fetch-Site") in {"cross-site", "same-site"}
                        or (origin is not None and origin not in {
                            f"http://{self.headers.get('Host')}",
                            f"https://{self.headers.get('Host')}"})):
                    self.chart_response({"error": "İstek panelin adresinden gelmeli."}, 403)
                    return
                if self.headers.get_content_type() != "application/json":
                    self.chart_response({"error": "JSON içerik gerekli."}, 415)
                    return
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 2048:
                    raise ValueError("Geçersiz istek boyutu")
                values = json.loads(self.rfile.read(length))
                if self.path == "/api/paper/buy":
                    if (not isinstance(values, dict)
                            or not isinstance(values.get("symbol"), str)
                            or type(values.get("candle")) is not int):
                        raise ValueError("Geçersiz alım isteği.")
                    symbol, candle = values["symbol"], values["candle"]
                    signal = store.snapshot()["signals"].get(symbol)
                    if not signal or not signal["signal"] or signal["candle"] != candle:
                        self.chart_response({"error": "Bu alım sinyali artık geçerli değil."}, 409)
                        return
                    try:
                        quote = chart_market.quotes([symbol]).get(symbol)
                    except RuntimeError:
                        self.chart_response({"error": "Güncel fiyat alınamadı."}, 503)
                        return
                    try:
                        PaperEngine(store, cfg).buy(symbol, candle, quote)
                    except ValueError as exc:
                        self.chart_response({"error": str(exc)}, 409)
                    else:
                        self.chart_response({"ok": True})
                    return
                if self.path == "/api/paper/sell":
                    if (not isinstance(values, dict)
                            or not isinstance(values.get("symbol"), str)
                            or type(values.get("opened")) not in (int, float)):
                        raise ValueError("Geçersiz satış isteği.")
                    try:
                        symbol, opened = values["symbol"], values["opened"]
                        position = store.snapshot()["positions"].get(symbol)
                        if not position or position["opened"] != opened:
                            raise ValueError("Bu açık işlem artık mevcut değil.")
                        try:
                            quote = chart_market.quotes([symbol]).get(symbol)
                        except RuntimeError:
                            self.chart_response({"error": "Güncel fiyat alınamadı."}, 503)
                            return
                        PaperEngine(store, cfg).sell(symbol, opened, time.time(), quote)
                    except ValueError as exc:
                        self.chart_response({"error": str(exc)}, 409)
                    else:
                        self.chart_response({"ok": True})
                    return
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
                    effective = replace(cfg, **merged)
                    previous = replace(cfg, **state.get("settings", {}))
                    for position in state["positions"].values():
                        position.setdefault("max_minutes", previous.max_minutes)
                    state["settings"] = merged
                    version = event.settings(effective)
                    event("SETTINGS_UPDATED", {"changes": values, "settings_version": version})
                self.chart_response({"ok": True, "settings": merged})
            except sqlite3.OperationalError:
                LOG.exception("Paper state write failed")
                self.chart_response({"error": "Veritabanı şu anda yazılamıyor. Tekrar dene."}, 503)
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                self.chart_response({"error": str(exc)}, 400)

        def do_GET(self):
            if urlsplit(self.path).path == "/api/chart":
                params = parse_qs(urlsplit(self.path).query)
                symbol = params.get("symbol", [""])[0]
                interval = params.get("interval", ["5m"])[0]
                snapshot = store.snapshot()
                allowed = set(snapshot.get("universe", cfg.symbols)) | set(snapshot["positions"])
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
                    state["config"]["symbols"] = state.get("universe", list(cfg.symbols))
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
    admin_token = os.getenv("COINBOT_ADMIN_TOKEN", "").strip() or None
    if admin_token and len(admin_token) < MIN_TOKEN_LENGTH:
        parser.error(f"COINBOT_ADMIN_TOKEN must be at least {MIN_TOKEN_LENGTH} characters")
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
        if not admin_token:
            LOG.warning("COINBOT_ADMIN_TOKEN is not set: settings, buy and sell endpoints are disabled")
        http = ThreadingHTTPServer((args.host, args.port), make_handler(store, cfg, admin_token=admin_token))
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
