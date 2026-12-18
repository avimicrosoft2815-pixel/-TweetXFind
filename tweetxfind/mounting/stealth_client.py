"""Durable browser-like HTTP client for mounting origins (Report 4, layer 2).

One client per origin for the node's lifetime:
  * http2=False — HTTP/2 TLS fingerprints are a bot signal;
  * UA rotated from a pool of 4, never twice in a row;
  * Sec-Fetch-* headers, two header modes (document vs feed);
  * warm_up(): robots.txt → homepage with human-like sleeps;
  * 403/401 → re-warm + rotate UA; 429 → sleep Retry-After → None; timeout → None.
"""

from __future__ import annotations

import asyncio
import logging
import random
from urllib.parse import urlparse

import httpx

from ..config import STEALTH_UA_POOL

log = logging.getLogger(__name__)


class StealthClient:
    """Session-reusing httpx client bound to one origin."""

    def __init__(self, origin: str, *, timeout: float = 12.0) -> None:
        self.origin = origin.rstrip("/")
        parsed = urlparse(self.origin)
        self._base = f"{parsed.scheme}://{parsed.netloc}"
        self._timeout = timeout
        self._ua_index = random.randrange(len(STEALTH_UA_POOL))
        self._last_ua: str | None = None
        self._warmed = False
        self._client: httpx.AsyncClient | None = None

    # -- UA handling -------------------------------------------------------

    def _next_ua(self) -> str:
        if len(STEALTH_UA_POOL) == 1:
            return STEALTH_UA_POOL[0]
        idx = self._ua_index
        while idx == self._ua_index:  # never twice in a row
            idx = random.randrange(len(STEALTH_UA_POOL))
        self._ua_index = idx
        return STEALTH_UA_POOL[idx]

    def rotate_ua(self) -> None:
        self._last_ua = self._next_ua()

    # -- client lifecycle ---------------------------------------------------

    def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            if self._last_ua is None:
                self._last_ua = STEALTH_UA_POOL[self._ua_index]
            self._client = httpx.AsyncClient(
                timeout=self._timeout,
                http2=False,               # HTTP/2 fingerprint = bot signal
                follow_redirects=True,
                headers=self._headers(document=True),
            )
        return self._client

    def _headers(self, *, document: bool) -> dict[str, str]:
        ua = self._last_ua or STEALTH_UA_POOL[0]
        h = {
            "User-Agent": ua,
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
                if document
                else "application/rss+xml,application/xml,text/xml,*/*;q=0.8"
            ),
            "Accept-Language": "en-US,en;q=0.9",
        }
        if document:
            h.update(
                {
                    "Sec-Fetch-Dest": "document",
                    "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Site": "none",
                    "Sec-Fetch-User": "?1",
                    "Upgrade-Insecure-Requests": "1",
                }
            )
        else:
            h.update(
                {
                    "Sec-Fetch-Dest": "empty",
                    "Sec-Fetch-Mode": "cors",
                    "Sec-Fetch-Site": "same-origin",
                    "Referer": f"{self._base}/",
                }
            )
        return h

    async def warm_up(self) -> None:
        """robots.txt → homepage with human-like sleeps (0.35–1.1s)."""
        client = self._ensure_client()
        for path in ("/robots.txt", "/"):
            try:
                await client.get(
                    f"{self._base}{path}", headers=self._headers(document=True)
                )
            except Exception as exc:  # noqa: BLE001 — warm-up is best-effort
                log.debug("warm_up %s%s failed: %s", self._base, path, exc)
            await asyncio.sleep(random.uniform(0.35, 1.1))
        self._warmed = True

    # -- fetching -----------------------------------------------------------

    async def get_feed(self, url: str) -> str | None:
        """Fetch a feed/document with response-code discipline. Never raises."""
        if not self._warmed:
            await self.warm_up()
        client = self._ensure_client()
        try:
            resp = await client.get(url, headers=self._headers(document=False))
        except Exception as exc:  # noqa: BLE001
            log.debug("get_feed %s failed: %s", url, exc)
            return None

        if resp.status_code == 200:
            return resp.text

        if resp.status_code in (403, 401):
            log.warning("bot signal http %s from %s — re-warming", resp.status_code, self._base)
            self._warmed = False
            self.rotate_ua()
            await self.warm_up()
            return None

        if resp.status_code == 429:
            retry_after = resp.headers.get("Retry-After", "")
            try:
                base = float(retry_after)
            except (TypeError, ValueError):
                base = 5.0
            await asyncio.sleep(base + random.uniform(0.5, 2.0))
            return None

        return None

    async def close(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
        self._client = None
        self._warmed = False
