"""Hydration: 3-tier chain, token formula, batching, cache."""

from __future__ import annotations

import pytest

from tweetxfind import hydration


class FakeResp:
    def __init__(self, status_code=200, json_data=None):
        self.status_code = status_code
        self._json = json_data

    def json(self):
        if self._json is None:
            raise ValueError("no json")
        return self._json


def test_token_is_stripped():
    tok = hydration.syndication_token("1234567890123456789")
    assert "0" not in tok
    assert "." not in tok
    assert len(tok) > 0
    assert all(c in "0123456789abcdefghijklmnopqrstuvwxyz" for c in tok)


def test_token_deterministic():
    assert hydration.syndication_token("20") == hydration.syndication_token(20)


def test_tier1_success(fake_transport, memory_store):
    fake_transport({
        "api.fxtwitter.com": FakeResp(200, {
            "tweet": {
                "text": "hello world",
                "author": {"name": "Alice", "screen_name": "alice",
                           "avatar_url": "https://x.com/a.jpg"},
                "likes": 10, "retweets": 2, "replies": 1, "views": 100,
                "created_at": "2026-12-18T10:00:00.000Z",
            }
        }),
    })
    post = hydration.hydrate_one("123", use_cache=False)
    assert post is not None
    assert post.tier == 1
    assert post.text == "hello world"
    assert post.display_name == "Alice"
    assert post.likes == 10


def test_tier_fallback_to_2(fake_transport, memory_store):
    fake_transport({
        "api.fxtwitter.com": FakeResp(404, None),
        "cdn.syndication.twimg.com": FakeResp(200, {
            "text": "syndicated text",
            "user": {"name": "Bob", "screen_name": "bob"},
            "favorite_count": 5,
            "conversation_count": 3,
        }),
    })
    post = hydration.hydrate_one("456", use_cache=False)
    assert post is not None
    assert post.tier == 2
    assert post.text == "syndicated text"
    assert post.likes == 5


def test_tier_fallback_to_3(fake_transport, memory_store):
    fake_transport({
        "api.fxtwitter.com": FakeResp(500, None),
        "cdn.syndication.twimg.com": FakeResp(403, None),
        "publish.twitter.com": FakeResp(200, {
            "author_name": "Carol",
            "html": '<blockquote class="twitter-tweet"><p>oembed text here</p>&mdash; Carol</blockquote>',
        }),
    })
    post = hydration.hydrate_one("789", use_cache=False)
    assert post is not None
    assert post.tier == 3
    assert post.display_name == "Carol"
    assert "oembed text here" in (post.text or "")


def test_all_tiers_fail_returns_none(fake_transport, memory_store):
    fake_transport({
        "fxtwitter": FakeResp(404, None),
        "syndication": FakeResp(404, None),
        "oembed": FakeResp(404, None),
    })
    assert hydration.hydrate_one("999", use_cache=False) is None


def test_transport_exception_falls_through(fake_transport, memory_store):
    fake_transport({
        "fxtwitter": ConnectionError("boom"),
        "oembed": FakeResp(200, {"author_name": "D", "html": "<p>hi</p>"}),
    })
    post = hydration.hydrate_one("111", use_cache=False)
    assert post is not None and post.tier == 3


def test_cache_hit_skips_transport(fake_transport, memory_store, monkeypatch):
    memory_store.set_hydration(
        "555", {"tweet_id": "555", "text": "cached!", "tier": 1}, tier=1, ttl_s=60
    )
    calls = []

    def fn(url, timeout):
        calls.append(url)
        return FakeResp(404, None)

    fake_transport({"fxtwitter": fn, "syndication": fn, "oembed": fn})
    post = hydration.hydrate_one("555", use_cache=True)
    assert post is not None
    assert post.text == "cached!"
    assert calls == []  # no network


def test_batch_pause_zero(fake_transport, memory_store):
    fake_transport({
        "fxtwitter": FakeResp(200, {
            "tweet": {"text": "t", "author": {"name": "N", "screen_name": "n"}}
        }),
    })
    posts = hydration.hydrate_batch(["1", "2", "3"], pause_s=0)
    assert len(posts) == 3


def test_k_formatting_for_counts():
    assert hydration._to_int("1.2K") == 1200
    assert hydration._to_int("3M") == 3000000
    assert hydration._to_int("1,234") == 1234
    assert hydration._to_int(None) is None
    assert hydration._to_int("abc") is None


def test_strip_html():
    assert hydration._strip_html("<p>Hello <b>world</b></p>") == "Hello world"
    # single-pass unescape (correct HTML semantics — no double-decode)
    assert hydration._strip_html("&quot;") == '"'
    assert hydration._strip_html("<p>a &amp; b</p>") == "a & b"
