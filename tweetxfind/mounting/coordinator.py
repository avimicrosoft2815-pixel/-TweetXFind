"""Coordinator feed cache — Report 6, Solution C (P0 build item).

ONE asyncio task owns ALL external HTTP for mounting origins:
  * polls Reuters sitemap + BBC RSS every FEED_POLL_SECONDS (default 17s);
  * keeps raw XML + fetched_at in memory;
  * search channels pull from here (≈0 extra HTTP, ≈0ms latency) —
    the 429 failure class is structurally eliminated;
  * cold-cache access triggers a single on-demand refresh (lock-deduped).

This is also our continuity layer's feed-side half: the SQLite ledger in
store.py records what we *observed*; the coordinator records *when we last
successfully read each feed*.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass, field

from ..config import BBC_RSS_URL, FEED_POLL_SECONDS, REUTERS_SITEMAP_URL
from .behavioral_prober import probe_origin
from .stealth_client import StealthClient

log = logging.getLogger(__name__)


@dataclass
class FeedEntry:
    xml: str
    fetched_at: float
    ok: bool = True
    error: str | None = None


@dataclass
class Coordinator:
    """Singleton feed cache + poll loop."""

    poll_seconds: float = FEED_POLL_SECONDS
    feeds: dict[str, FeedEntry] = field(default_factory=dict)
    _clients: dict[str, StealthClient] = field(default_factory=dict)
    _task: asyncio.Task | None = None
    _refresh_locks: dict[str, asyncio.Lock] = field(default_factory=dict)
    _running: bool = False
    _origin_urls: dict[str, str] = field(
        default_factory=lambda: {
            "reuters": REUTERS_SITEMAP_URL,
            "bbc": BBC_RSS_URL,
        }
    )

    # -- client / lock accessors --------------------------------------------

    def _client_for(self, key: str) -> StealthClient:
        if key not in self._clients:
            url = self._origin_urls[key]
            origin = "/".join(url.split("/")[:3])
            self._clients[key] = StealthClient(origin)
        return self._clients[key]

    def _lock_for(self, key: str) -> asyncio.Lock:
        if key not in self._refresh_locks:
            self._refresh_locks[key] = asyncio.Lock()
        return self._refresh_locks[key]

    # -- public API ---------------------------------------------------------

    async def ensure_feed(self, key: str) -> str | None:
        """Return cached XML for *key*, refreshing if cold/missing.

        Deduped by lock: N concurrent cold readers = 1 origin fetch.
        """
        entry = self.feeds.get(key)
        if entry is not None and entry.ok and entry.xml:
            return entry.xml
        if key not in self._origin_urls:
            return None
        async with self._lock_for(key):
            entry = self.feeds.get(key)
            if entry is not None and entry.ok and entry.xml:
                return entry.xml
            await self._refresh_one(key)
            entry = self.feeds.get(key)
            return entry.xml if entry and entry.ok else None

    def status(self) -> dict[str, dict]:
        return {
            k: {
                "fetched_at": v.fetched_at,
                "age_s": round(time.time() - v.fetched_at, 1),
                "ok": v.ok,
                "bytes": len(v.xml) if v.xml else 0,
                "error": v.error,
            }
            for k, v in sorted(self.feeds.items())
        }

    # -- internals ----------------------------------------------------------

    async def _refresh_one(self, key: str) -> None:
        url = self._origin_urls[key]
        client = self._client_for(key)
        try:
            xml = await client.get_feed(url)
        except Exception as exc:  # noqa: BLE001
            xml = None
            log.warning("coordinator refresh %s failed: %s", key, exc)
        now = time.time()
        if xml:
            self.feeds[key] = FeedEntry(xml=xml, fetched_at=now, ok=True)
        else:
            prev = self.feeds.get(key)
            self.feeds[key] = FeedEntry(
                xml=prev.xml if prev else "",
                fetched_at=now,
                ok=False,
                error="fetch failed",
            )

    async def _loop(self) -> None:
        """Infinite self-healing poll loop (never busy-loops)."""
        self._running = True
        # Startup probe (detection only, once per origin).
        for key in list(self._origin_urls):
            try:
                await probe_origin(
                    "/".join(self._origin_urls[key].split("/")[:3])
                )
            except Exception as exc:  # noqa: BLE001
                log.debug("probe %s: %s", key, exc)
        while self._running:
            for key in list(self._origin_urls):
                if not self._running:
                    break
                try:
                    async with self._lock_for(key):
                        await self._refresh_one(key)
                except Exception as exc:  # noqa: BLE001 — self-healing
                    log.warning("coordinator poll %s error: %s", key, exc)
                # jitter between origins
                await asyncio.sleep(random.uniform(0.4, 1.2))
            # sleep with jitter; failure stretches via poll_seconds already
            await asyncio.sleep(self.poll_seconds + random.uniform(-1.5, 1.5))

    def start(self) -> None:
        """Start the background poll loop (idempotent)."""
        if self._task is None or self._task.done():
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                log.debug("coordinator.start() outside a loop — deferred")
                return
            self._task = loop.create_task(self._loop())

    async def stop(self) -> None:
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
            self._task = None
        for client in self._clients.values():
            try:
                await client.close()
            except Exception:  # noqa: BLE001
                pass
        self._clients.clear()


# Process-wide singleton.
coordinator = Coordinator()
