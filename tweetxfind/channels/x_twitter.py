"""X/Twitter channel — the 3-stage zero-login pipeline (ULTRA_PROMPT §3).

Stage 1  multi-engine discovery (yahoo site:x.com p1 ∪ brave site:twitter.com
         p1..3, ddg/startpage fast-drop), per-backend semaphores + breakers.
Stage 2  TWEET_URL_RE → dedup → Snowflake → strict IST window (pre-hydration).
Stage 3  batched 3-tier hydration → full payload cards.

All ddgs calls run via asyncio.to_thread (ddgs is synchronous).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import timezone

from .. import engines, hydration, ratelimit, snowflake, timeutil
from ..circuit import breaker
from ..config import (
    X_BRAVE_MAX_PAGES,
    X_BRAVE_QUERY_PREFIX,
    X_FAST_DROP_BACKENDS,
    X_YAHOO_QUERY_PREFIX,
)
from ..models import Author, Engagement, SearchResult
from .base import BaseChannel, ChannelContext

log = logging.getLogger(__name__)

# Engine → query template. (Brave indexes site:twitter.com; Yahoo site:x.com —
# opposite domain behaviour, do NOT swap.)
_ENGINES: tuple[tuple[str, str], ...] = (
    ("yahoo", X_YAHOO_QUERY_PREFIX),
    ("brave", X_BRAVE_QUERY_PREFIX),
    ("duckduckgo", X_YAHOO_QUERY_PREFIX),
    ("duckduckgo", X_BRAVE_QUERY_PREFIX),
    ("startpage", X_YAHOO_QUERY_PREFIX),
    ("startpage", X_BRAVE_QUERY_PREFIX),
)

# Fast-drop engines die for the session on first empty/throttle.
_fast_dropped: set[str] = set()


class XChannel(BaseChannel):
    name = "x"
    label = "X/Twitter"
    source = "X/Twitter"
    requires_key = None

    async def run(self, ctx: ChannelContext) -> int:
        sem = ratelimit.x_channel_sem()
        async with sem:
            hits = await self._stage1_discover(ctx)
        filtered = self._stage2_filter(hits, ctx)
        if not filtered:
            return 0
        return await self._stage3_hydrate_and_emit(filtered, ctx)

    # -- Stage 1 -----------------------------------------------------------

    async def _stage1_discover(self, ctx: ChannelContext) -> list[dict]:
        seen_urls: set[str] = set()
        hits: list[dict] = []

        async def one_engine(engine: str, prefix: str) -> list[dict]:
            key = f"{engine}:{prefix}"
            if key in _fast_dropped:
                return []
            if not breaker.allow(f"text:{engine}"):
                return []
            sem = ratelimit.x_backend_sem(engine)
            async with sem:
                return await asyncio.to_thread(
                    self._sync_engine, engine, prefix, ctx, seen_urls
                )

        tasks = [one_engine(e, p) for e, p in _ENGINES]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if isinstance(r, Exception):
                log.warning("x engine task failed: %s", r)
                continue
            hits.extend(r)

        # Arrival order within an engine is preserved; engines interleave.
        return hits

    def _sync_engine(
        self, engine: str, prefix: str, ctx: ChannelContext, seen: set[str]
    ) -> list[dict]:
        q = f"{prefix} {ctx.plan.q_search}"
        out: list[dict] = []

        def take(res: engines.EngineResult, page: int) -> bool:
            """Absorb a page; return False if the engine should stop paging."""
            if res.breaker_open or res.error or res.captcha:
                if engine in X_FAST_DROP_BACKENDS:
                    _fast_dropped.add(f"{engine}:{prefix}")
                return False
            if res.empty:
                if engine in X_FAST_DROP_BACKENDS:
                    _fast_dropped.add(f"{engine}:{prefix}")
                return False
            new = 0
            for h in res.hits:
                href = str(h.get("href") or h.get("url") or "")
                if not href or href in seen:
                    continue
                seen.add(href)
                h = dict(h)
                h["_engine"] = engine
                h["_page"] = page
                out.append(h)
                new += 1
            return new > 0

        if engine == "yahoo":
            # Yahoo page-1 only (page >=2 is poisoned by ddgs) with d→w retry.
            res = engines.search_backend(
                "yahoo", q, max_results=20, page=1, timelimit="d"
            )
            if not take(res, 1) and res.empty:
                res = engines.search_backend(
                    "yahoo", q, max_results=20, page=1, timelimit="w"
                )
                take(res, 1)
            return out

        if engine == "brave":
            for page in range(1, X_BRAVE_MAX_PAGES + 1):
                res = engines.search_backend(
                    "brave", q, max_results=21, page=page, timelimit=None
                )
                if not take(res, page):
                    break
            return out

        # duckduckgo / startpage: single page, fast-drop handled in take()
        res = engines.search_backend(engine, q, max_results=20, page=1, timelimit=None)
        take(res, 1)
        return out

    # -- Stage 2 -----------------------------------------------------------

    def _stage2_filter(self, hits: list[dict], ctx: ChannelContext) -> list[dict]:
        seen_ids: set[str] = set()
        out: list[dict] = []
        for h in hits:
            url = str(h.get("href") or h.get("url") or "")
            cid = snowflake.canonicalize_tweet_url(url)
            if not cid:
                continue
            tid = snowflake.extract_tweet_id(cid)
            if not tid or tid in seen_ids:
                continue
            created = snowflake.tweet_id_to_utc(tid)
            if created is None:
                continue
            created_ist = timeutil.to_ist(created)
            if not timeutil.is_within_ist_window(
                created_ist, ctx.window, now=ctx.now_ist
            ):
                continue  # dropped BEFORE hydration — zero wasted calls
            seen_ids.add(tid)
            h = dict(h)
            h["_canonical"] = cid
            h["_tweet_id"] = tid
            h["_created_ist"] = created_ist
            out.append(h)
        return out

    # -- Stage 3 -----------------------------------------------------------

    async def _stage3_hydrate_and_emit(
        self, filtered: list[dict], ctx: ChannelContext
    ) -> int:
        ids = [h["_tweet_id"] for h in filtered]
        # hydrate_batch is sync+sleeping → run in a thread to keep SSE responsive.
        posts = await asyncio.to_thread(hydration.hydrate_batch, ids)

        emitted = 0
        for h in filtered:  # arrival order preserved
            tid = h["_tweet_id"]
            post = posts.get(tid)
            url = h["_canonical"]
            title = str(h.get("title") or "")
            snippet = str(h.get("body") or h.get("snippet") or "")
            result = SearchResult(
                url=url,
                canonical_url=url,
                title=title,
                snippet=snippet,
                channel=self.name,
                source=self.label,
                published_at=h["_created_ist"],
                published_raw=str(h.get("date") or "") or None,
                tweet_id=tid,
                hydrated=post is not None,
                engine=h.get("_engine"),
                text=post.text if post else None,
                author=(
                    Author(
                        display_name=post.display_name,
                        screen_name=post.screen_name,
                        avatar_url=post.avatar_url,
                    )
                    if post
                    else None
                ),
                engagement=(
                    Engagement(
                        likes=post.likes,
                        retweets=post.retweets,
                        replies=post.replies,
                        views=post.views,
                    )
                    if post
                    else None
                ),
            )
            ctx.emit(result)
            emitted += 1
        return emitted

    def reset_fast_drop(self) -> None:
        _fast_dropped.clear()
