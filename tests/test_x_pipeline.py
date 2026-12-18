"""X pipeline: Stage 1 routing, Stage 2 filter, Stage 3 hydration."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from tweetxfind import snowflake, timeutil
from tweetxfind.channels.x_twitter import XChannel, _fast_dropped
from tweetxfind.channels.base import ChannelContext
from tweetxfind.query import understand_query


def _fresh_id(age_hours: float = 1.0) -> str:
    ms = int((datetime.now(timezone.utc) - timedelta(hours=age_hours)).timestamp() * 1000)
    return str(((ms - snowflake.SNOWFLAKE_EPOCH_MS) << 22) | 5678)


def _old_id(age_days: float = 10.0) -> str:
    ms = int((datetime.now(timezone.utc) - timedelta(days=age_days)).timestamp() * 1000)
    return str(((ms - snowflake.SNOWFLAKE_EPOCH_MS) << 22) | 5678)


def _ctx(window="24h", depth=50, emit=None):
    results = []
    sink = emit if emit is not None else results.append
    return ChannelContext(
        plan=understand_query("test query"),
        window=window,
        depth=depth,
        now_ist=timeutil.now_ist(),
        emit=sink,
    ), results


@pytest.fixture(autouse=True)
def clean_fast_drop():
    _fast_dropped.clear()
    yield
    _fast_dropped.clear()


def test_stage2_filters_old_and_dedups(fake_search_factory, fresh_breaker, memory_store):
    fresh = _fresh_id(2)
    old = _old_id(10)
    fake_search_factory({
        "yahoo": [
            {"href": f"https://x.com/a/status/{fresh}", "title": "fresh", "body": "b"},
            {"href": f"https://x.com/b/status/{old}", "title": "old", "body": "b"},
            {"href": f"https://twitter.com/a/status/{fresh}", "title": "dup", "body": "b"},
            {"href": "https://x.com/search?q=x", "title": "not a tweet"},
        ],
        "brave": [],
        "duckduckgo": [],
        "startpage": [],
    })
    ch = XChannel()
    ctx, results = _ctx()
    n = asyncio.run(ch.run(ctx))
    assert n == 1
    assert results[0].tweet_id == fresh
    assert results[0].canonical_url == f"https://x.com/a/status/{fresh}"


def test_stage2_window_any_keeps_old(fake_search_factory, fresh_breaker, memory_store):
    old = _old_id(40)
    fake_search_factory({
        "yahoo": [{"href": f"https://x.com/a/status/{old}", "title": "old"}],
        "brave": [], "duckduckgo": [], "startpage": [],
    })
    ch = XChannel()
    ctx, results = _ctx(window="any")
    n = asyncio.run(ch.run(ctx))
    assert n == 1


def test_fast_drop_on_empty(fake_search_factory, fresh_breaker, memory_store):
    """DDG empty → marked dead for session (not an error, just dropped)."""
    fresh = _fresh_id(1)
    fake_search_factory({
        "yahoo": [{"href": f"https://x.com/a/status/{fresh}", "title": "f"}],
        "brave": [],
        "duckduckgo": [],   # empty → fast drop
        "startpage": [],
    })
    ch = XChannel()
    ctx, results = _ctx()
    asyncio.run(ch.run(ctx))
    assert any(k.startswith("duckduckgo:") for k in _fast_dropped)


def test_brave_pages_stop_on_empty(fake_search_factory, fresh_breaker, memory_store, call_log=None):
    calls = {"brave": 0}
    fresh = _fresh_id(1)

    def brave_map(query, kwargs):
        calls["brave"] += 1
        # page 1 has a hit; later pages empty → loop must stop after page 2
        if kwargs.get("page", 1) == 1:
            return [{"href": f"https://twitter.com/a/status/{fresh}", "title": "f"}]
        return []

    fake_search_factory({
        "yahoo": [],
        "brave": brave_map,
        "duckduckgo": [],
        "startpage": [],
    })
    ch = XChannel()
    ctx, results = _ctx()
    asyncio.run(ch.run(ctx))
    # pages requested: 1 (hit) → 2 (empty) → stop. Never reaches 3.
    assert calls["brave"] == 2


def test_yahoo_retries_week_when_day_empty(fake_search_factory, fresh_breaker, memory_store):
    fresh = _fresh_id(5)  # 5 days old: fails 24h d-search? No—yahoo d is engine-side
    calls = []

    def yahoo_map(query, kwargs):
        calls.append(kwargs.get("timelimit"))
        if kwargs.get("timelimit") == "d":
            return []
        return [{"href": f"https://x.com/a/status/{fresh}", "title": "f"}]

    fake_search_factory({
        "yahoo": yahoo_map,
        "brave": [], "duckduckgo": [], "startpage": [],
    })
    ch = XChannel()
    ctx, results = _ctx(window="any")
    asyncio.run(ch.run(ctx))
    assert calls == ["d", "w"]
    assert len(results) == 1


def test_stage3_hydration_wired(fake_search_factory, fake_transport, fresh_breaker, memory_store):
    fresh = _fresh_id(1)
    fake_search_factory({
        "yahoo": [{"href": f"https://x.com/a/status/{fresh}", "title": "f"}],
        "brave": [], "duckduckgo": [], "startpage": [],
    })

    class R:
        status_code = 200
        def json(self):
            return {"tweet": {"text": "hydrated!", "author": {"name": "A", "screen_name": "a"},
                              "likes": 3, "retweets": 1, "replies": 0, "views": 9}}

    fake_transport({"fxtwitter": R()})
    ch = XChannel()
    ctx, results = _ctx()
    n = asyncio.run(ch.run(ctx))
    assert n == 1
    assert results[0].hydrated is True
    assert results[0].text == "hydrated!"
    assert results[0].author.display_name == "A"
    assert results[0].engagement.likes == 3


def test_hydration_failure_still_emits_snippet(fake_search_factory, fake_transport, fresh_breaker, memory_store):
    fresh = _fresh_id(1)
    fake_search_factory({
        "yahoo": [{"href": f"https://x.com/a/status/{fresh}", "title": "headline", "body": "snippet text"}],
        "brave": [], "duckduckgo": [], "startpage": [],
    })

    class R404:
        status_code = 404
        def json(self):
            raise ValueError("no")

    fake_transport({"fxtwitter": R404(), "syndication": R404(), "oembed": R404()})
    ch = XChannel()
    ctx, results = _ctx()
    n = asyncio.run(ch.run(ctx))
    assert n == 1
    assert results[0].hydrated is False
    assert results[0].snippet == "snippet text"
