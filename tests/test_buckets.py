"""Age buckets (0-24h, 24-48h, 48-72h, 3-7d, older) and the 48h/72h windows."""

from __future__ import annotations

from datetime import timedelta

import pytest

from tweetxfind import timeutil
from tweetxfind.config import TIME_WINDOWS
from tweetxfind.models import SearchRequest


NOW = timeutil.now_ist()


@pytest.mark.parametrize("hours,label", [
    (1, "0-24h"),
    (23.9, "0-24h"),
    (24, "24-48h"),
    (30, "24-48h"),
    (48, "48-72h"),
    (71, "48-72h"),
    (72, "3-7d"),
    (150, "3-7d"),
    (24 * 7, "older"),
    (24 * 60, "older"),
])
def test_age_bucket_segments(hours, label):
    published = NOW - timedelta(hours=hours)
    assert timeutil.age_bucket(published, now=NOW) == label


def test_undated_bucket():
    assert timeutil.age_bucket(None, now=NOW) == "undated"


def test_future_is_kept_visible():
    assert timeutil.age_bucket(NOW + timedelta(hours=2), now=NOW) == "future"


def test_new_windows_registered():
    assert TIME_WINDOWS["48h"] == 48
    assert TIME_WINDOWS["72h"] == 72


def test_new_windows_accepted_by_request():
    assert SearchRequest(q="x", window="48h").window == "48h"
    assert SearchRequest(q="x", window="72h").window == "72h"


def test_window_membership_48h():
    inside = NOW - timedelta(hours=40)
    outside = NOW - timedelta(hours=60)
    assert timeutil.is_within_ist_window(inside, "48h", now=NOW)
    assert not timeutil.is_within_ist_window(outside, "48h", now=NOW)
