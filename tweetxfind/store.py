"""SQLite store: hydration TTL cache + cross-retrieval result ledger.

Report-3 implication: no external tool holds a heartbeat for us. If we need
continuity between retrievals, WE build the ledger — this is it.

WAL mode, one connection per thread, short transactions. Zero external deps.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS hydration_cache (
    tweet_id   TEXT PRIMARY KEY,
    payload    TEXT NOT NULL,
    tier       INTEGER NOT NULL,
    fetched_at REAL NOT NULL,
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS result_ledger (
    url         TEXT PRIMARY KEY,
    channel     TEXT NOT NULL,
    tweet_id    TEXT,
    title       TEXT,
    severity    TEXT,
    first_seen  REAL NOT NULL,
    last_seen   REAL NOT NULL,
    times_seen  INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS searches (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    q           TEXT NOT NULL,
    window      TEXT NOT NULL,
    depth       INTEGER NOT NULL,
    started_at  REAL NOT NULL,
    finished_at REAL,
    result_count INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_ledger_channel ON result_ledger(channel);
CREATE INDEX IF NOT EXISTS idx_hydration_expires ON hydration_cache(expires_at);
"""


class Store:
    """Thread-safe SQLite wrapper (one connection per thread)."""

    def __init__(self, path: str | Path) -> None:
        self._path = str(path)
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._write_lock = threading.Lock()
        self._init_schema()

    # -- connection --------------------------------------------------------

    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self._path, timeout=10.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA foreign_keys=ON")
            self._local.conn = conn
        return conn

    def _init_schema(self) -> None:
        with self._write_lock:
            self._conn().executescript(_SCHEMA)
            self._conn().commit()

    def close(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            conn.close()
            self._local.conn = None

    # -- hydration cache ---------------------------------------------------

    def get_hydration(self, tweet_id: str) -> dict[str, Any] | None:
        row = self._conn().execute(
            "SELECT payload, expires_at FROM hydration_cache WHERE tweet_id = ?",
            (str(tweet_id),),
        ).fetchone()
        if row is None:
            return None
        if row["expires_at"] < time.time():
            self._conn().execute(
                "DELETE FROM hydration_cache WHERE tweet_id = ?", (str(tweet_id),)
            )
            self._conn().commit()
            return None
        try:
            return json.loads(row["payload"])
        except json.JSONDecodeError:
            return None

    def set_hydration(
        self, tweet_id: str, payload: dict[str, Any], tier: int, ttl_s: int
    ) -> None:
        now = time.time()
        with self._write_lock:
            self._conn().execute(
                """
                INSERT INTO hydration_cache (tweet_id, payload, tier, fetched_at, expires_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(tweet_id) DO UPDATE SET
                    payload = excluded.payload,
                    tier = excluded.tier,
                    fetched_at = excluded.fetched_at,
                    expires_at = excluded.expires_at
                """,
                (str(tweet_id), json.dumps(payload, ensure_ascii=False), tier, now, now + ttl_s),
            )
            self._conn().commit()

    # -- ledger (continuity layer) -----------------------------------------

    def record_result(
        self,
        *,
        url: str,
        channel: str,
        tweet_id: str | None = None,
        title: str | None = None,
        severity: str | None = None,
    ) -> None:
        now = time.time()
        with self._write_lock:
            self._conn().execute(
                """
                INSERT INTO result_ledger (url, channel, tweet_id, title, severity,
                                           first_seen, last_seen, times_seen)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(url) DO UPDATE SET
                    last_seen = excluded.last_seen,
                    times_seen = times_seen + 1,
                    severity = COALESCE(excluded.severity, severity)
                """,
                (url, channel, tweet_id, title, severity, now, now),
            )
            self._conn().commit()

    def ledger_stats(self) -> dict[str, Any]:
        conn = self._conn()
        total = conn.execute("SELECT COUNT(*) c FROM result_ledger").fetchone()["c"]
        by_channel = {
            r["channel"]: r["c"]
            for r in conn.execute(
                "SELECT channel, COUNT(*) c FROM result_ledger GROUP BY channel"
            )
        }
        recurring = conn.execute(
            "SELECT COUNT(*) c FROM result_ledger WHERE times_seen > 1"
        ).fetchone()["c"]
        return {"total": total, "by_channel": by_channel, "recurring": recurring}

    # -- search log --------------------------------------------------------

    def begin_search(self, q: str, window: str, depth: int) -> int:
        with self._write_lock:
            cur = self._conn().execute(
                "INSERT INTO searches (q, window, depth, started_at) VALUES (?, ?, ?, ?)",
                (q, window, depth, time.time()),
            )
            self._conn().commit()
            return int(cur.lastrowid or 0)

    def finish_search(self, search_id: int, result_count: int) -> None:
        with self._write_lock:
            self._conn().execute(
                "UPDATE searches SET finished_at = ?, result_count = ? WHERE id = ?",
                (time.time(), result_count, search_id),
            )
            self._conn().commit()

    def stats(self) -> dict[str, Any]:
        conn = self._conn()
        hydration = conn.execute(
            "SELECT COUNT(*) c FROM hydration_cache WHERE expires_at > ?",
            (time.time(),),
        ).fetchone()["c"]
        searches = conn.execute("SELECT COUNT(*) c FROM searches").fetchone()["c"]
        last = conn.execute(
            "SELECT q, started_at, result_count FROM searches ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return {
            "hydration_cached": hydration,
            "searches_logged": searches,
            "ledger": self.ledger_stats(),
            "last_search": dict(last) if last else None,
            "path": self._path,
            "utc_now": datetime.now(timezone.utc).isoformat(),
        }

    def vacuum(self) -> None:
        with self._write_lock:
            self._conn().execute("VACUUM")


_store: Store | None = None
_store_lock = threading.Lock()


def get_store(path: str | Path | None = None) -> Store:
    """Process-wide singleton store."""
    global _store
    with _store_lock:
        if _store is None:
            from .config import STORE_PATH

            _store = Store(path or STORE_PATH)
        return _store


def reset_store_for_tests() -> None:
    global _store
    with _store_lock:
        if _store is not None:
            _store.close()
        _store = None
