"""Stable identities for settings, strategy inputs and paper decisions."""
from dataclasses import asdict
import hashlib
import json

STRATEGY_VERSION = "momentum-5m-v1"
DATA_VERSION = "binance-spot-ohlcv-v1"


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def settings_snapshot(cfg):
    body = asdict(cfg)
    return fingerprint(body), body


def decision_identity(symbol, candle):
    # Settings changes must not allow the same strategy/bar to buy twice.
    return fingerprint([STRATEGY_VERSION, symbol, candle, "BUY"])


class AuditWriter:
    """Uses the account transaction: audit records and cash commit together."""
    def __init__(self, db):
        self.db = db

    def __call__(self, kind, body):
        import time
        self.db.execute("INSERT INTO events(time,kind,body) VALUES (?,?,?)",
                        (time.time(), kind, canonical(body)))

    def settings(self, cfg):
        version, body = settings_snapshot(cfg)
        self.db.execute("INSERT OR IGNORE INTO settings_versions VALUES (?,?)",
                        (version, canonical(body)))
        return version

    def decision(self, body):
        cursor = self.db.execute(
            "INSERT OR IGNORE INTO decisions(signal_id,settings_version,body) VALUES (?,?,?)",
            (body["signal_id"], body["settings_version"], canonical(body)))
        return cursor.rowcount == 1
