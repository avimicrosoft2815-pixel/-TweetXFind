"""Channels: news RSS parsing, open-web site filtering, registry audit."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from tweetxfind import timeutil
from tweetxfind.channels import all_channels, channel_by_name, channel_names, registry_audit
from tweetxfind.channels.base import ChannelContext
from tweetxfind.channels.news import (
    AlJazeeraChannel,
    DDGNewsChannel,
    GoogleNewsDomainChannel,
    parse_rss_items,
)
from tweetxfind.channels.openweb import RedditChannel, ThreadsChannel
from tweetxfind.query import understand_query


def _ctx(q="test", window="24h", depth=50, sink=None):
    return ChannelContext(
        plan=understand_query(q),
        window=window,
        depth=depth,
        now_ist=timeutil.now_ist(),
        emit=sink if sink else (lambda r: None),
    )


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

def test_registry_seven_channels():
    names = channel_names()
    assert set(names) == {"x", "reddit", "threads", "ddg_news", "bbc", "reuters", "aljazeera", "gdelt", "mastodon"}


def test_registry_audit_clean():
    assert registry_audit() == []


def test_every_channel_requires_no_key():
    for ch in all_channels():
        assert ch.requires_key is None
        assert ch.describe()["requires_key"] is None


def test_channel_lookup():
    assert channel_by_name("x") is not None
    assert channel_by_name("nope") is None


# ---------------------------------------------------------------------------
# RSS parsing
# ---------------------------------------------------------------------------

_RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel><title>Feed</title>
<item><title>Story one</title><link>https://bbc.co.uk/news/1</link>
<pubDate>Fri, 18 Dec 2026 08:00:00 +0000</pubDate></item>
<item><title>Story two</title><link>https://bbc.co.uk/news/2</link>
<pubDate>Thu, 17 Dec 2026 08:00:00 +0000</pubDate></item>
</channel></rss>"""


def test_parse_rss_items():
    items = parse_rss_items(_RSS)
    assert len(items) == 2
    assert items[0]["title"] == "Story one"
    assert items[0]["url"] == "https://bbc.co.uk/news/1"
    assert items[0]["date"] is not None


def test_parse_rss_cdata():
    xml = """<rss><channel><item>
    <title><![CDATA[Big &amp; Important story]]></title>
    <link>https://example.com/x</link>
    <pubDate>Fri, 18 Dec 2026 08:00:00 +0000</pubDate>
    </item></channel></rss>"""
    items = parse_rss_items(xml)
    assert items and "Important" in items[0]["title"]


def test_parse_rss_garbage():
    assert parse_rss_items("") == []
    assert parse_rss_items("not xml at all") == []


def test_parse_rss_limit():
    xml = "<rss><channel>" + "".join(
        f"<item><title>t{i}</title><link>https://e.com/{i}</link></item>"
        for i in range(50)
    ) + "</channel></rss>"
    assert len(parse_rss_items(xml, limit=10)) == 10


# ---------------------------------------------------------------------------
# Google News domain channel (mocked transport via monkeypatch of fetch)
# ---------------------------------------------------------------------------

def test_gn_channel_filters_window(monkeypatch):
    now = datetime.now(timezone.utc)
    fresh = (now - timedelta(hours=2)).strftime("%a, %d %b %Y %H:%M:%S +0000")
    stale = (now - timedelta(days=40)).strftime("%a, %d %b %Y %H:%M:%S +0000")
    xml = f"""<rss><channel>
    <item><title>fresh technology story</title><link>https://www.aljazeera.com/a</link><pubDate>{fresh}</pubDate></item>
    <item><title>stale technology story</title><link>https://www.aljazeera.com/b</link><pubDate>{stale}</pubDate></item>
    <item><title>no date technology story</title><link>https://www.aljazeera.com/c</link></item>
    </channel></rss>"""

    async def fake_fetch(self, url, params):
        return xml

    monkeypatch.setattr(GoogleNewsDomainChannel, "_fetch_rss", fake_fetch)
    results = []
    ch = AlJazeeraChannel()
    n = asyncio.run(ch.run(_ctx(q="technology", sink=results.append)))
    assert n == 1
    assert results[0].url == "https://www.aljazeera.com/a"
    assert results[0].channel == "aljazeera"


def test_gn_channel_any_window_keeps_dated(monkeypatch):
    now = datetime.now(timezone.utc)
    stale = (now - timedelta(days=40)).strftime("%a, %d %b %Y %H:%M:%S +0000")
    xml = f"""<rss><channel>
    <item><title>old technology story</title><link>https://www.aljazeera.com/b</link><pubDate>{stale}</pubDate></item>
    </channel></rss>"""

    async def fake_fetch(self, url, params):
        return xml

    monkeypatch.setattr(GoogleNewsDomainChannel, "_fetch_rss", fake_fetch)
    results = []
    ch = AlJazeeraChannel()
    n = asyncio.run(ch.run(_ctx(q="technology", window="any", sink=results.append)))
    assert n == 1


def test_gn_channel_query_must_match(monkeypatch):
    now = datetime.now(timezone.utc)
    fresh = (now - timedelta(hours=1)).strftime("%a, %d %b %Y %H:%M:%S +0000")
    xml = f"""<rss><channel>
    <item><title>totally unrelated cooking recipe</title><link>https://www.aljazeera.com/z</link><pubDate>{fresh}</pubDate></item>
    </channel></rss>"""

    async def fake_fetch(self, url, params):
        return xml

    monkeypatch.setattr(GoogleNewsDomainChannel, "_fetch_rss", fake_fetch)
    results = []
    ch = AlJazeeraChannel()
    n = asyncio.run(ch.run(_ctx(q="quantum computing", sink=results.append)))
    assert n == 0


def test_gn_fetch_failure_returns_zero(monkeypatch):
    async def fake_fetch(self, url, params):
        return None

    monkeypatch.setattr(GoogleNewsDomainChannel, "_fetch_rss", fake_fetch)
    ch = AlJazeeraChannel()
    assert asyncio.run(ch.run(_ctx())) == 0


# ---------------------------------------------------------------------------
# DDG News channel
# ---------------------------------------------------------------------------

def test_ddg_news_channel(fake_search_factory, fresh_breaker, memory_store):
    now = datetime.now(timezone.utc)
    fresh = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    stale = (now - timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
    fake_search_factory({
        "news": [
            {"url": "https://example.com/fresh", "title": "tech news fresh", "date": fresh},
            {"url": "https://example.com/stale", "title": "tech news stale", "date": stale},
            {"url": "https://example.com/nodate", "title": "tech news nodate"},
        ]
    })
    results = []
    ch = DDGNewsChannel()
    n = asyncio.run(ch.run(_ctx(q="tech news", sink=results.append)))
    assert n == 1
    assert results[0].url == "https://example.com/fresh"


def test_ddg_news_channel_down(fake_search_factory, fresh_breaker, memory_store):
    class Boom(Exception):
        pass

    fake_search_factory({"news": Boom("network down")})
    ch = DDGNewsChannel()
    assert asyncio.run(ch.run(_ctx())) == 0  # isolated failure, no raise


# ---------------------------------------------------------------------------
# Open-web site channels
# ---------------------------------------------------------------------------

def test_reddit_channel_site_filter(fake_search_factory, fresh_breaker, memory_store):
    now = datetime.now(timezone.utc)
    fresh = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    fake_search_factory({
        "yahoo": [
            {"href": "https://www.reddit.com/r/technology/comments/abc/title/",
             "title": "interesting tech discussion", "date": fresh},
            {"href": "https://other.com/x", "title": "wrong site", "date": fresh},
        ],
        "brave": [],
        "mojeek": [],
    })
    results = []
    ch = RedditChannel()
    n = asyncio.run(ch.run(_ctx(q="tech", sink=results.append)))
    assert n == 1
    assert "reddit.com" in results[0].url


def test_threads_channel(fake_search_factory, fresh_breaker, memory_store):
    now = datetime.now(timezone.utc)
    fresh = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    fake_search_factory({
        "yahoo": [
            {"href": "https://www.threads.net/@user/post/Cx123",
             "title": "threads post about tech", "date": fresh},
        ],
        "brave": [],
        "mojeek": [],
    })
    results = []
    ch = ThreadsChannel()
    n = asyncio.run(ch.run(_ctx(q="tech", sink=results.append)))
    assert n == 1


def test_reddit_channel_all_engines_down(fake_search_factory, fresh_breaker, memory_store):
    class Boom(Exception):
        pass

    fake_search_factory({"yahoo": Boom("x"), "brave": Boom("x"), "mojeek": Boom("x")})
    ch = RedditChannel()
    assert asyncio.run(ch.run(_ctx())) == 0


# ---------------------------------------------------------------------------
# Regression: every registered channel runs without constructor/runtime errors
# (caught a BBCGoogleNews(site=...) TypeError in live SSE verification).
# ---------------------------------------------------------------------------

def test_all_registered_channels_run_clean(
    monkeypatch, fake_search_factory, fake_transport, fresh_breaker, memory_store
):
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    fresh = (now - timedelta(hours=2)).strftime("%a, %d %b %Y %H:%M:%S +0000")
    xml = f"""<rss><channel>
    <item><title>technology breakthrough story</title><link>https://www.bbc.co.uk/news/1</link><pubDate>{fresh}</pubDate></item>
    <item><title>technology markets update</title><link>https://www.reuters.com/a/1</link><pubDate>{fresh}</pubDate></item>
    </channel></rss>"""

    async def fake_fetch(self, url, params):
        return xml

    monkeypatch.setattr(GoogleNewsDomainChannel, "_fetch_rss", fake_fetch)

    from tweetxfind.mounting.coordinator import coordinator

    async def fake_ensure_feed(key):
        return xml

    monkeypatch.setattr(coordinator, "ensure_feed", fake_ensure_feed)

    # X discovery hits (fresh snowflake so Stage 2 keeps them)
    from tweetxfind import snowflake

    ms = int(now.timestamp() * 1000)
    tid = str(((ms - snowflake.SNOWFLAKE_EPOCH_MS) << 22) | 4242)
    fake_search_factory({
        "yahoo": [
            {"url": f"https://x.com/someone/status/{tid}", "title": "technology post",
             "body": "technology post body", "published": None},
            {"url": "https://www.reddit.com/r/tech/comments/1/x", "title": "technology thread",
             "body": "technology discussion", "published": None},
            {"url": "https://www.threads.net/@u/post/1", "title": "technology thread",
             "body": "technology discussion", "published": None},
        ],
        "brave": [],
        "mojeek": [],
        "startpage": [],
        "duckduckgo": [],
        "bing": [],
    })

    # Hydration tier 1 (FxTwitter) succeeds
    fake_transport({
        "fxtwitter": type("R", (), {
            "status_code": 200,
            "text": "",
            "json": lambda self: {
                "tweet": {
                    "text": "technology post body",
                    "author": {"screen_name": "someone", "name": "Someone"},
                    "likes": 5, "retweets": 2, "replies": 1, "views": 100,
                }
            },
        })(),
    })

    for ch in all_channels():
        results = []
        n = asyncio.run(ch.run(_ctx(q="technology", sink=results.append)))
        assert isinstance(n, int), f"{ch.name} returned non-int"
        assert n == len(results), f"{ch.name}: count mismatch"
