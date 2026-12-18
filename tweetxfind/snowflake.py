"""X/Twitter Snowflake ID decoding — exact creation time at zero network cost.

A snowflake is 64 bits: (timestamp_ms - EPOCH) << 22 | ...
The timestamp portion decodes to the tweet's UTC creation millisecond,
which lets Stage 2 enforce the exact IST window BEFORE any hydration call.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

SNOWFLAKE_EPOCH_MS = 1288834974657

# Canonical status URL: x.com|twitter.com/<handle>/status/<id>[?...]
# Non-status routes are excluded by requiring the handle/status structure.
TWEET_URL_RE = re.compile(
    r"https?://(?:www\.|mobile\.)?(?:x|twitter)\.com/"
    r"([A-Za-z0-9_]{1,15})"
    r"/status/"
    r"(\d{5,25})"
    r"(?:\?[^\s#]*)?",
    re.IGNORECASE,
)

# Path fragments that look like /status/ but are not tweets.
_NON_STATUS_MARKERS = ("/i/", "/intent/", "/search/", "/explore/", "/home/",
                       "/share/", "/hashtag/", "/messages/", "/compose/")


def tweet_id_to_utc(tweet_id: int | str) -> datetime | None:
    """Decode a snowflake tweet ID to an aware UTC datetime (millisecond precision).

    Returns None for IDs that decode to an impossible timestamp (pre-2010 or
    more than 1 day in the future) — guards against false-positive numeric IDs.
    """
    try:
        tid = int(tweet_id)
    except (TypeError, ValueError):
        return None
    if tid <= 0:
        return None
    ms = (tid >> 22) + SNOWFLAKE_EPOCH_MS
    try:
        dt = datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None
    # Plausibility: snowflake epoch is 2010-11-04; IDs decoding before
    # 2011-01-01 are junk (sub-second offsets at the epoch), and anything
    # more than 1 day in the future is a false-positive numeric ID.
    if dt < datetime(2011, 1, 1, tzinfo=timezone.utc) or dt > (
        datetime.now(timezone.utc) + timedelta(days=1)
    ):
        return None
    return dt


def extract_tweet_id(url: str) -> str | None:
    """Return the tweet ID from a status URL, or None if it isn't one."""
    m = TWEET_URL_RE.search(url or "")
    if not m:
        return None
    # Reject non-status routes even if the regex somehow matched.
    lower = url.lower()
    if any(marker in lower for marker in _NON_STATUS_MARKERS):
        return None
    return m.group(2)


def canonicalize_tweet_url(url: str) -> str | None:
    """Normalise any status URL to https://x.com/<handle>/status/<id>."""
    m = TWEET_URL_RE.search(url or "")
    if not m:
        return None
    lower = url.lower()
    if any(marker in lower for marker in _NON_STATUS_MARKERS):
        return None
    handle, tid = m.group(1), m.group(2)
    return f"https://x.com/{handle}/status/{tid}"
