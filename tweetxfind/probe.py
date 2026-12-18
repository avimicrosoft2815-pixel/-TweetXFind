"""Live diagnostic probes (opt-in, read-only) — the briefing's 3 probes.

Probe 1  per-backend + hydration baseline
Probe 2  end-to-end search (buffered)
Probe 3  mounting origins (RSS/sitemap reachability)

These hit real hosts and are NEVER run by the test suite or the server.
"""

from __future__ import annotations

import asyncio
import json
import time


async def probe_hydration() -> dict:
    """Tier latencies for a known-public status ID (read-only GETs)."""
    from . import hydration

    # A stable, widely-embedded public status id (any valid snowflake works;
    # failures are reported honestly rather than hidden).
    tid = "20"  # Twitter's own account first tweet id is 20
    rows = []
    for name, fn in (
        ("fxtwitter", hydration._tier1_fxtwitter),
        ("syndication", hydration._tier2_syndication),
        ("oembed", hydration._tier3_oembed),
    ):
        t0 = time.perf_counter()
        try:
            post = await asyncio.to_thread(fn, tid)
            ms = int((time.perf_counter() - t0) * 1000)
            rows.append(
                {
                    "tier": name,
                    "ms": ms,
                    "ok": post is not None,
                    "author": post.display_name if post else None,
                }
            )
        except Exception as exc:  # noqa: BLE001
            rows.append({"tier": name, "ok": False, "error": type(exc).__name__})
    return {"probe": "hydration", "results": rows}


async def probe_discovery(q: str = "technology") -> dict:
    """Per-backend baseline: which zero-key engines answer right now."""
    from . import engines

    rows = []
    for backend in engines.available_text_backends():
        t0 = time.perf_counter()
        res = await asyncio.to_thread(
            engines.search_backend, backend, q, max_results=10, page=1
        )
        ms = int((time.perf_counter() - t0) * 1000)
        rows.append(
            {
                "backend": backend,
                "ms": ms,
                "hits": len(res.hits),
                "empty": res.empty,
                "error": res.error,
                "captcha": res.captcha,
                "breaker_open": res.breaker_open,
            }
        )
    news = await asyncio.to_thread(engines.search_news, q, max_results=10)
    rows.append(
        {"backend": "ddgs.news", "hits": len(news.hits), "error": news.error}
    )
    return {"probe": "discovery", "query": q, "results": rows}


async def probe_mounts() -> dict:
    """Mounting origins reachability (single GET each, read-only)."""
    from .config import BBC_RSS_URL, GOOGLE_NEWS_RSS_URL, REUTERS_SITEMAP_URL

    import httpx

    rows = []
    async with httpx.AsyncClient(timeout=10.0, http2=False,
                                 follow_redirects=True) as client:
        for name, url in (
            ("bbc_rss", BBC_RSS_URL),
            ("reuters_sitemap", REUTERS_SITEMAP_URL),
            ("google_news_rss", GOOGLE_NEWS_RSS_URL),
        ):
            t0 = time.perf_counter()
            try:
                resp = await client.get(url)
                ms = int((time.perf_counter() - t0) * 1000)
                rows.append(
                    {
                        "target": name,
                        "status": resp.status_code,
                        "ms": ms,
                        "bytes": len(resp.content),
                    }
                )
            except Exception as exc:  # noqa: BLE001
                rows.append({"target": name, "error": type(exc).__name__})
    return {"probe": "mounts", "results": rows}


async def run_probes(which: str = "all") -> int:
    out = []
    if which in ("all", "hydration"):
        out.append(await probe_hydration())
    if which in ("all", "discovery"):
        out.append(await probe_discovery())
    if which in ("all", "mounts"):
        out.append(await probe_mounts())
    print(json.dumps(out, indent=2, default=str))
    return 0
