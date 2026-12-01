"""Atomic account snapshots and append-only audit events in SQLite."""
from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3
import time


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
            initial = dict(mode="paper", starting_cash=starting_cash, cash=starting_cash,
                           positions={}, trades=[], cooldown={}, processed={}, signals={},
                           quotes={}, paused=False, health={"status": "starting", "heartbeat": 0})
            db.execute("INSERT OR IGNORE INTO account VALUES (1,?)", (json.dumps(initial),))
            db.commit()

    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    @contextmanager
    def transaction(self):
        db = self.connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            state = json.loads(db.execute("SELECT body FROM account WHERE id=1").fetchone()[0])
            def event(kind, body):
                db.execute("INSERT INTO events(time,kind,body) VALUES (?,?,?)",
                           (time.time(), kind, json.dumps(body, allow_nan=False)))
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
