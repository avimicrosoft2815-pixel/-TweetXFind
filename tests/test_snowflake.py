"""snowflake: tweet ID → exact UTC time + URL hygiene."""

from __future__ import annotations

from datetime import datetime, timezone

from tweetxfind import snowflake


def _snowflake_at(dt) -> int:
    ms = int(dt.timestamp() * 1000)
    return ((ms - snowflake.SNOWFLAKE_EPOCH_MS) << 22) | 4242


def test_known_id_decodes():
    from datetime import datetime, timezone

    target = datetime(2026, 6, 15, 12, 0, 0, tzinfo=timezone.utc)
    tid = _snowflake_at(target)
    got = snowflake.tweet_id_to_utc(tid)
    assert got is not None
    assert abs((got - target).total_seconds()) < 1


def test_millis_precision():
    from datetime import datetime, timezone

    target = datetime(2026, 1, 1, tzinfo=timezone.utc)
    tid = _snowflake_at(target)
    a = snowflake.tweet_id_to_utc(str(tid))
    b = snowflake.tweet_id_to_utc(tid)
    assert a == b


def test_junk_ids_rejected():
    assert snowflake.tweet_id_to_utc(1) is None      # decodes to epoch (2010)
    assert snowflake.tweet_id_to_utc(20) is None     # Nov 2010 junk
    assert snowflake.tweet_id_to_utc("abc") is None
    assert snowflake.tweet_id_to_utc(-5) is None


def test_future_rejected():
    # An ID that would decode to far future is rejected
    import time

    future_ms = int((time.time() + 30 * 86400) * 1000)
    tid = (future_ms - snowflake.SNOWFLAKE_EPOCH_MS) << 22
    assert snowflake.tweet_id_to_utc(tid) is None


def test_extract_tweet_id():
    url = "https://x.com/elonmusk/status/1234567890123456789"
    assert snowflake.extract_tweet_id(url) == "1234567890123456789"
    url2 = "https://twitter.com/foo/status/9876543210987654321?src=xyz"
    assert snowflake.extract_tweet_id(url2) == "9876543210987654321"


def test_non_status_routes_rejected():
    assert snowflake.extract_tweet_id("https://x.com/search?q=hi") is None
    assert snowflake.extract_tweet_id("https://x.com/i/status/123456789") is None
    assert snowflake.extract_tweet_id("https://x.com/intent/tweet?text=x") is None
    assert snowflake.extract_tweet_id("https://x.com/home") is None
    assert snowflake.extract_tweet_id("https://example.com/status/12345") is None


def test_canonicalize():
    url = "https://twitter.com/foo/status/1234567890123456789?s=21"
    assert (
        snowflake.canonicalize_tweet_url(url)
        == "https://x.com/foo/status/1234567890123456789"
    )
    assert snowflake.canonicalize_tweet_url("https://x.com/foo") is None


def test_window_integration():
    """A freshly-created ID passes 24h; an old one fails (pre-hydration)."""
    from tweetxfind import timeutil

    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    fresh_id = ((now_ms - snowflake.SNOWFLAKE_EPOCH_MS) << 22) | 1234
    old_ms = now_ms - 5 * 86400 * 1000
    old_id = ((old_ms - snowflake.SNOWFLAKE_EPOCH_MS) << 22) | 1234

    fresh = snowflake.tweet_id_to_utc(fresh_id)
    old = snowflake.tweet_id_to_utc(old_id)
    assert timeutil.is_within_ist_window(timeutil.to_ist(fresh), "24h")
    assert not timeutil.is_within_ist_window(timeutil.to_ist(old), "24h")
