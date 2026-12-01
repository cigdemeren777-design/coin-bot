"""Atomic account snapshots and append-only audit events in SQLite."""
from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3
import shutil
from .audit import AuditWriter


class Store:
    def __init__(self, path, starting_cash=1000):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS account (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, time REAL NOT NULL, kind TEXT NOT NULL, body TEXT NOT NULL);
            """)
            db.executescript("""
                CREATE TABLE IF NOT EXISTS settings_versions (
                    version TEXT PRIMARY KEY, body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS decisions (
                    signal_id TEXT PRIMARY KEY,
                    settings_version TEXT NOT NULL REFERENCES settings_versions(version),
                    body TEXT NOT NULL);
            """)
            for table in ("events", "settings_versions", "decisions"):
                for operation in ("UPDATE", "DELETE"):
                    db.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{operation.lower()} "
                               f"BEFORE {operation} ON {table} BEGIN "
                               "SELECT RAISE(ABORT, 'audit records are immutable'); END")
            initial = dict(mode="paper", starting_cash=starting_cash, cash=starting_cash,
                           positions={}, trades=[], cooldown={}, processed={}, signals={},
                           quotes={}, paused=False, health={"status": "starting", "heartbeat": 0})
            db.execute("INSERT OR IGNORE INTO account VALUES (1,?)", (json.dumps(initial),))
            db.commit()

    def has_audit_space(self):
        """Reserve disk space for account updates and actionable signals."""
        return shutil.disk_usage(Path(self.path).parent).free >= 100 * 1024 * 1024

    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @contextmanager
    def transaction(self):
        db = self.connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            state = json.loads(db.execute("SELECT body FROM account WHERE id=1").fetchone()[0])
            event = AuditWriter(db)
            yield state, event
            db.execute("UPDATE account SET body=? WHERE id=1", (json.dumps(state, allow_nan=False),))
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def snapshot(self):
        with closing(self.connect()) as db:
            state = json.loads(db.execute("SELECT body FROM account WHERE id=1").fetchone()[0])
            events = db.execute("SELECT * FROM events ORDER BY id DESC LIMIT 30").fetchall()
            state["events"] = [dict(id=r["id"], time=r["time"], kind=r["kind"],
                                    body=json.loads(r["body"])) for r in events]
            return state
