"""timeutil: strict IST parsing + window filtering."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tweetxfind import timeutil


def test_ist_offset():
    ist = timeutil.now_ist()
    assert ist.utcoffset() == timedelta(hours=5, minutes=30)


def test_parse_iso8601_z():
    dt = timeutil.parse_published_ist("2026-12-18T10:00:00Z")
    assert dt is not None
    assert dt.utcoffset() == timedelta(hours=5, minutes=30)
    # 10:00 UTC → 15:30 IST
    assert dt.hour == 15 and dt.minute == 30


def test_parse_rfc2822():
    dt = timeutil.parse_published_ist("Fri, 18 Dec 2026 08:00:00 +0000")
    assert dt is not None
    assert dt.hour == 13  # 08:00 UTC → 13:30 IST
    assert dt.minute == 30


def test_parse_relative():
    dt = timeutil.parse_published_ist("3 hours ago")
    assert dt is not None
    diff = timeutil.now_ist() - dt
    assert timedelta(hours=2, minutes=50) < diff < timedelta(hours=3, minutes=10)


def test_parse_url_date():
    dt = timeutil.parse_published_ist("https://example.com/2026/12/17/story.html")
    assert dt is not None
    assert dt.year == 2026 and dt.month == 12 and dt.day == 17


def test_parse_garbage_returns_none():
    assert timeutil.parse_published_ist("not a date at all") is None
    assert timeutil.parse_published_ist("") is None
    assert timeutil.parse_published_ist(None) is None


def test_window_filter_drops_unknown_dates():
    # Unknown date must NOT pass a bounded window (accuracy over stale leaks)
    assert not timeutil.is_within_ist_window(None, "24h")
    assert not timeutil.is_within_ist_window(None, "30d")
    # ...but 'any' accepts known dates only (still requires a date)
    assert not timeutil.is_within_ist_window(None, "any")
    assert timeutil.is_within_ist_window(timeutil.now_ist(), "any")


def test_window_boundaries():
    now = timeutil.now_ist()
    inside = now - timedelta(hours=23)
    outside = now - timedelta(hours=25)
    assert timeutil.is_within_ist_window(inside, "24h", now=now)
    assert not timeutil.is_within_ist_window(outside, "24h", now=now)
    assert timeutil.is_within_ist_window(outside, "7d", now=now)
    assert timeutil.is_within_ist_window(now - timedelta(days=9), "10d", now=now)
    assert not timeutil.is_within_ist_window(now - timedelta(days=11), "10d", now=now)


def test_future_dates_allowed_small_skew():
    now = timeutil.now_ist()
    slight_future = now + timedelta(minutes=2)
    assert timeutil.is_within_ist_window(slight_future, "24h", now=now)


def test_naive_datetime_assumed_utc():
    naive = datetime(2026, 12, 18, 12, 0, 0)
    dt = timeutil.to_ist(naive)
    assert dt.hour == 17 and dt.minute == 30


def test_unknown_window_raises():
    import pytest

    with pytest.raises(ValueError):
        timeutil.window_delta_hours("1y")
