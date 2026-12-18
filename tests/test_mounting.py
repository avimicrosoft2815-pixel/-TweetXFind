"""Mounting layer: prober classification, coordinator cache, ingress parsers."""

from __future__ import annotations

import asyncio
import time

from tweetxfind.mounting.behavioral_prober import compute_adaptive_delay
from tweetxfind.mounting.coordinator import Coordinator, FeedEntry
from tweetxfind.mounting.telemetry_ingress import fetch_bbc, fetch_reuters, sitemap_to_items


# ---------------------------------------------------------------------------
# Prober delay maths
# ---------------------------------------------------------------------------

def test_adaptive_delay_bot_protected_bias_slow():
    # bot-protected, no retry-after → MIN + 0.7*(MAX-MIN)
    d = compute_adaptive_delay(True, None, min_s=2.5, max_s=5.0)
    assert abs(d - (2.5 + 0.7 * 2.5)) < 1e-9


def test_adaptive_delay_retry_after_wins():
    assert compute_adaptive_delay(True, 8.0, min_s=2.5, max_s=5.0) == 8.0


def test_adaptive_delay_normal_midpoint():
    d = compute_adaptive_delay(False, None, min_s=2.5, max_s=5.0)
    assert abs(d - 3.75) < 1e-9


# ---------------------------------------------------------------------------
# Coordinator cache
# ---------------------------------------------------------------------------

def test_coordinator_cache_hit_avoids_fetch():
    async def run():
        c = Coordinator(poll_seconds=999)
        c.feeds["bbc"] = FeedEntry(xml="<rss/>", fetched_at=time.time(), ok=True)
        xml = await c.ensure_feed("bbc")
        assert xml == "<rss/>"
        # no client was ever created (no origin HTTP)
        assert c._clients == {}
    asyncio.run(run())


def test_coordinator_unknown_key():
    async def run():
        c = Coordinator()
        assert await c.ensure_feed("nope") is None
    asyncio.run(run())


def test_coordinator_status_shape():
    c = Coordinator()
    c.feeds["reuters"] = FeedEntry(xml="<urlset/>", fetched_at=time.time(), ok=True)
    st = c.status()
    assert "reuters" in st
    assert st["reuters"]["ok"] is True
    assert st["reuters"]["bytes"] == len("<urlset/>")
    assert st["reuters"]["age_s"] >= 0


def test_coordinator_cold_ensure_does_not_raise():
    """Cold cache with a transport failure must return None, not raise."""
    async def run():
        c = Coordinator()

        class FakeClient:
            async def get_feed(self, url):
                return None
            async def close(self):
                pass

        c._clients["bbc"] = FakeClient()
        xml = await c.ensure_feed("bbc")
        assert xml is None
        assert c.feeds["bbc"].ok is False
    asyncio.run(run())


# ---------------------------------------------------------------------------
# Ingress parsers
# ---------------------------------------------------------------------------

def test_fetch_bbc_items():
    xml = """<rss version="2.0"><channel>
    <item><title>World story</title><link>https://feeds.bbci.co.uk/news/world/1</link>
    <pubDate>Fri, 18 Dec 2026 08:00:00 +0000</pubDate></item>
    </channel></rss>"""
    items = fetch_bbc(xml)
    assert len(items) == 1
    assert items[0].title == "World story"
    assert items[0].url.endswith("/1")


def test_fetch_reuters_sitemap():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"
            xmlns:news="http://www.google.com/schemas/sitemap-news/0.2">
    <url><loc>https://www.reuters.com/world/us/story-one/</loc>
    <news:news><news:title>Reuters story one</news:title>
    <news:publication_date>2026-12-18T08:00:00Z</news:publication_date>
    </news:news></url>
    </urlset>"""
    items = fetch_reuters(xml)
    assert len(items) == 1
    assert items[0].url.startswith("https://www.reuters.com/")
    assert "story one" in items[0].title.lower()


def test_sitemap_index_returns_follow_sentinel():
    xml = """<?xml version="1.0"?>
    <sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    <sitemap><loc>https://www.reuters.com/arc/outboundfeeds/news-sitemap-index/?outputType=xml</loc></sitemap>
    </sitemapindex>"""
    result = sitemap_to_items(xml)
    assert hasattr(result, "url")  # _FollowRedirect sentinel


def test_sitemap_garbage():
    assert fetch_reuters("") == []
    assert fetch_reuters("<<<not xml") == []
    assert fetch_bbc("<<<not xml") == []


def test_cdata_titles():
    xml = """<urlset><url><loc>https://www.reuters.com/a</loc>
    <news:news><news:title><![CDATA[Big story: "quotes" & more]]></news:title></news:news>
    </url></urlset>"""
    items = fetch_reuters(xml)
    assert items and "Big story" in items[0].title
