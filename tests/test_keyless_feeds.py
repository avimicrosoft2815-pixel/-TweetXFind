"""GDELT and Mastodon channels: fixtures only, no network."""

from __future__ import annotations

import asyncio
from datetime import timedelta

import pytest

from tweetxfind import timeutil
from tweetxfind.channels import keyless_feeds as kf
from tweetxfind.channels.base import ChannelContext
from tweetxfind.circuit import breaker
from tweetxfind.query import understand_query


def _ctx(q="fixture", window="7d", depth=50, sink=None):
    out = []
    return ChannelContext(
        plan=understand_query(q), window=window, depth=depth, now_ist=timeutil.now_ist(),
        emit=sink or out.append,
    ), out


@pytest.fixture(autouse=True)
def _reset_breaker():
    breaker.reset()
    yield
    breaker.reset()


@pytest.fixture(autouse=True)
def _no_pacing(monkeypatch):
    monkeypatch.setattr(kf, "GDELT_PACER", type(kf.GDELT_PACER)(0))


def _gdelt_payload(seen_utc: str):
    return {"articles": [
        {"url": "https://a.example/one", "title": "Fixture story one", "seendate": seen_utc,
         "domain": "a.example", "language": "English"},
        {"url": "https://a.example/one", "title": "Fixture story one (dup)", "seendate": seen_utc,
         "domain": "a.example"},
        {"url": "https://b.example/two", "title": "Unrelated headline", "seendate": seen_utc,
         "domain": "b.example"},
    ]}


def test_gdelt_timespan_mapping():
    assert kf.gdelt_timespan("24h") == "24h"
    assert kf.gdelt_timespan("7d") == "7d"
    assert kf.gdelt_timespan("30d") == "3m"
    assert kf.gdelt_timespan("any") == "3m"


def test_gdelt_seendate_parsing():
    assert kf.parse_gdelt_seendate("20261221T080500Z").hour == 8
    assert kf.parse_gdelt_seendate("garbage") is None
    assert kf.parse_gdelt_seendate(None) is None


def test_gdelt_emits_deduped_matching_articles(monkeypatch):
    now = timeutil.now_ist()
    stamp = (now - timedelta(hours=2)).astimezone(kf.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    monkeypatch.setattr(kf, "_get_json", lambda url, params=None: _gdelt_payload(stamp))
    ctx, out = _ctx("fixture")
    n = asyncio.run(kf.GdeltNewsChannel().run(ctx))
    assert n == 1
    assert out[0].channel == "gdelt"
    assert out[0].url == "https://a.example/one"
    assert out[0].source == "GDELT News"


def test_gdelt_drops_items_outside_window(monkeypatch):
    old = (timeutil.now_ist() - timedelta(days=20)).astimezone(kf.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    monkeypatch.setattr(kf, "_get_json", lambda url, params=None: _gdelt_payload(old))
    ctx, out = _ctx("fixture", window="24h")
    assert asyncio.run(kf.GdeltNewsChannel().run(ctx)) == 0
    assert out == []


@pytest.mark.parametrize("status", ["rate_limited", "refused", "bad_response", "network", "http_error"])
def test_gdelt_failures_are_status_not_crash(monkeypatch, status):
    def boom(url, params=None):
        raise kf.FeedError(status, "fixture")
    monkeypatch.setattr(kf, "_get_json", boom)
    ctx, out = _ctx("fixture")
    assert asyncio.run(kf.GdeltNewsChannel().run(ctx)) == 0
    assert out == []


def test_gdelt_breaker_opens_after_repeated_errors(monkeypatch):
    def boom(url, params=None):
        raise kf.FeedError("rate_limited", "HTTP 429")
    monkeypatch.setattr(kf, "_get_json", boom)
    for _ in range(5):
        asyncio.run(kf.GdeltNewsChannel().run(_ctx("fixture")[0]))
    assert breaker.is_open("news:gdelt")
    calls = []
    monkeypatch.setattr(kf, "_get_json", lambda url, params=None: calls.append(url) or {})
    assert asyncio.run(kf.GdeltNewsChannel().run(_ctx("fixture")[0])) == 0
    assert calls == []  # open breaker: no network call at all


def test_gdelt_no_query_terms_makes_no_call(monkeypatch):
    calls = []
    monkeypatch.setattr(kf, "_get_json", lambda url, params=None: calls.append(url) or {})
    ctx, _ = _ctx("")
    assert asyncio.run(kf.GdeltNewsChannel().run(ctx)) == 0
    assert calls == []


def test_hashtags_are_slugs_and_capped():
    assert kf.hashtags_for(["Air", "Force!", "air", "x-ray", "beta", "gamma"]) == ["air", "force", "xray"]


def _status(url, content, when):
    return {"url": url, "content": content, "created_at": when,
            "account": {"acct": "fixture_user"}}


def test_mastodon_emits_public_statuses(monkeypatch):
    now = timeutil.now_ist()
    when = (now - timedelta(hours=1)).isoformat()
    payload = [
        _status("https://mastodon.social/@u/1", "<p>Fixture post about the topic</p>", when),
        _status("https://mastodon.social/@u/1", "<p>Fixture duplicate</p>", when),
        _status("https://mastodon.social/@u/2", "<p>Something else entirely</p>", when),
    ]
    monkeypatch.setattr(kf, "_get_json", lambda url, params=None: payload)
    monkeypatch.setattr(kf, "MASTODON_INSTANCES", ("mastodon.social",))
    ctx, out = _ctx("fixture")
    n = asyncio.run(kf.MastodonPublicChannel().run(ctx))
    assert n == 1
    assert out[0].channel == "mastodon"
    assert "Fixture post" in out[0].snippet
    assert "<p>" not in out[0].snippet


@pytest.mark.parametrize("status", ["refused", "rate_limited", "bad_response"])
def test_mastodon_failure_is_status(monkeypatch, status):
    def boom(url, params=None):
        raise kf.FeedError(status, "fixture")
    monkeypatch.setattr(kf, "_get_json", boom)
    monkeypatch.setattr(kf, "MASTODON_INSTANCES", ("mastodon.social",))
    ctx, out = _ctx("fixture")
    assert asyncio.run(kf.MastodonPublicChannel().run(ctx)) == 0
    assert out == []


def test_mastodon_no_tags_no_call(monkeypatch):
    calls = []
    monkeypatch.setattr(kf, "_get_json", lambda url, params=None: calls.append(url) or [])
    ctx, _ = _ctx("!!!")
    assert asyncio.run(kf.MastodonPublicChannel().run(ctx)) == 0
    assert calls == []


def test_both_channels_declare_no_key():
    assert kf.GdeltNewsChannel.requires_key is None
    assert kf.MastodonPublicChannel.requires_key is None
