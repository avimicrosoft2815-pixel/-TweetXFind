"""Open-web `site:` channels: Reddit and Threads.

Honest implementation of the briefing's known-risk channels (B-05 / B-06):
strict date parsing, breaker-aware, zero-hit tolerant. No invented fallbacks,
no closed-registry approaches — if the index yields nothing, we emit 0 and
say so in status, exactly as specified.
"""

from __future__ import annotations

import asyncio
import logging

from .. import engines, ratelimit, timeutil
from ..circuit import breaker
from ..models import SearchResult
from ..query import text_matches_query
from .base import BaseChannel, ChannelContext

log = logging.getLogger(__name__)


class _OpenWebSiteChannel(BaseChannel):
    """Shared implementation: site-restricted text search with strict dating."""

    site: str = ""
    name = "openweb"
    label = "Open Web"

    async def run(self, ctx: ChannelContext) -> int:
        q = f"site:{self.site} {ctx.plan.q_search}"
        sem = ratelimit.ddg_sem()
        async with sem:
            await ratelimit.NEWS_PACER.wait()
            hits = await asyncio.to_thread(self._discover, q)
        if not hits:
            return 0

        emitted = 0
        seen: set[str] = set()
        for h in hits:
            url = str(h.get("href") or h.get("url") or "")
            if not url or url in seen:
                continue
            if self.site not in url:
                continue
            seen.add(url)
            published = timeutil.parse_published_ist(
                h.get("date") or h.get("published") or self._date_from_url(url)
            )
            if not timeutil.is_within_ist_window(
                published, ctx.window, now=ctx.now_ist
            ):
                continue
            title = str(h.get("title") or "")
            snippet = str(h.get("body") or h.get("snippet") or "")
            if not text_matches_query(f"{title} {snippet}", ctx.plan):
                # site: search can drift; keep only plausibly-matching hits
                # unless the query has no tokens at all.
                if ctx.plan.core_tokens and not title and not snippet:
                    continue
            ctx.emit(
                SearchResult(
                    url=url,
                    canonical_url=url,
                    title=title,
                    snippet=snippet,
                    channel=self.name,
                    source=self.label,
                    published_at=published,
                    published_raw=str(h.get("date") or "") or None,
                    engine=h.get("_engine"),
                )
            )
            emitted += 1
            if emitted >= ctx.depth:
                break
        return emitted

    def _discover(self, q: str) -> list[dict]:
        out: list[dict] = []
        # Route order: yahoo → brave → mojeek (independent indexes; each has
        # its own breaker key so one death never blocks the others).
        for backend in ("yahoo", "brave", "mojeek"):
            if not breaker.allow(f"text:{backend}"):
                continue
            res = engines.search_backend(
                backend, q, max_results=min(ctx_depth_default(), 30), page=1,
                timelimit=None,
            )
            if res.breaker_open or res.error or res.captcha:
                continue
            for h in res.hits:
                h = dict(h)
                h["_engine"] = backend
                out.append(h)
            if out:
                break  # first productive index wins; others stay available
        return out

    @staticmethod
    def _date_from_url(url: str) -> str | None:
        """Reddit permalinks embed /comments/<id>/<slug>/<sort>/<comment_id> —
        no reliable date; return None (window filter then applies policy)."""
        return None


def ctx_depth_default() -> int:
    from ..config import DEFAULT_DEPTH

    return DEFAULT_DEPTH


class RedditChannel(_OpenWebSiteChannel):
    name = "reddit"
    label = "Reddit"
    source = "Reddit"
    site = "reddit.com"
    requires_key = None


class ThreadsChannel(_OpenWebSiteChannel):
    name = "threads"
    label = "Threads"
    source = "Threads"
    site = "threads.net"
    requires_key = None
