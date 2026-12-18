"""Strict IST (UTC+05:30) time-window utilities.

Design rules (from the briefing's cross-cutting bug fixes):
  * No silent 'all' fallback — an unparseable date is *unknown*, never "old
    enough to pass" and never "recent enough to pass". Unknown dates are
    dropped by the window filter (accuracy over stale leaks).
  * Parsing handles ISO-8601, RFC-2822, common relative strings, and URL
    date segments. X tweets are NOT parsed here — they use snowflake.py.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

IST = timezone(timedelta(hours=5, minutes=30), name="IST")
UTC = timezone.utc

_RELATIVE_RE = re.compile(
    r"^\s*(?:about\s+|approx(?:imately)?\s+)?"
    r"(\d+)\s+(second|sec|minute|min|hour|hr|day|week|month|year)s?\s+ago\s*$",
    re.IGNORECASE,
)
_URL_DATE_RE = re.compile(r"/(20\d{2})/(\d{1,2})/(\d{1,2})/")
_NUMERIC_RE = re.compile(r"^\d{10,13}$")

_REL_UNIT_SECONDS = {
    "second": 1, "sec": 1,
    "minute": 60, "min": 60,
    "hour": 3600, "hr": 3600,
    "day": 86400,
    "week": 604800,
    "month": 2592000,
    "year": 31536000,
}


def now_ist() -> datetime:
    """Current time as an IST-aware datetime."""
    return datetime.now(IST)


def to_ist(dt: datetime) -> datetime:
    """Return *dt* as an IST-aware datetime (assumes naive input is UTC)."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(IST)


def parse_published_ist(value: str | datetime | None) -> datetime | None:
    """Parse a publication date into an IST-aware datetime, or None if unknown.

    Never raises on garbage: unparseable input returns None (the caller's
    window filter then drops the item).
    """
    if value is None:
        return None
    if isinstance(value, datetime):
        return to_ist(value)
    s = str(value).strip()
    if not s:
        return None

    # Epoch seconds / millis as bare digits
    if _NUMERIC_RE.match(s):
        n = int(s)
        if n > 10**12:          # milliseconds
            n //= 1000
        try:
            return datetime.fromtimestamp(n, tz=UTC).astimezone(IST)
        except (OverflowError, OSError, ValueError):
            return None

    # ISO-8601 (incl. trailing Z)
    iso = s.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(iso)
        return to_ist(dt)
    except ValueError:
        pass

    # RFC-2822 ("Mon, 18 Dec 2026 10:30:00 +0000")
    try:
        dt = parsedate_to_datetime(s)
        if dt is not None:
            return to_ist(dt)
    except (TypeError, ValueError, IndexError):
        pass

    # Relative ("3 hours ago", "about 2 days ago")
    m = _RELATIVE_RE.match(s)
    if m:
        n = int(m.group(1))
        unit = m.group(2).lower()
        seconds = n * _REL_UNIT_SECONDS[unit]
        return (datetime.now(UTC) - timedelta(seconds=seconds)).astimezone(IST)

    # URL date segment ("/2026/12/18/")
    m = _URL_DATE_RE.search(s)
    if m:
        try:
            dt = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), tzinfo=UTC)
            return dt.astimezone(IST)
        except ValueError:
            pass

    return None


def window_delta_hours(window: str) -> int | None:
    """Hours for a window name; None means 'any time'."""
    from .config import TIME_WINDOWS

    if window not in TIME_WINDOWS:
        raise ValueError(f"unknown window: {window!r}")
    return TIME_WINDOWS[window]


def is_within_ist_window(
    published: datetime | None,
    window: str,
    *,
    now: datetime | None = None,
) -> bool:
    """True if *published* falls inside the IST window ending at *now*.

    *published=None* (unknown date) → False unless window == 'any'.
    """
    hours = window_delta_hours(window)
    if hours is None:
        return published is not None
    if published is None:
        return False
    now = now or datetime.now(IST)
    now = to_ist(now)
    pub = to_ist(published)
    return now - timedelta(hours=hours) <= pub <= now + timedelta(minutes=5)


#: Exclusive age segments (hours), newest first. Used for the done payload.
AGE_BUCKETS: tuple[tuple[str, int, int | None], ...] = (
    ("0-24h", 0, 24),
    ("24-48h", 24, 48),
    ("48-72h", 48, 72),
    ("3-7d", 72, 24 * 7),
    ("older", 24 * 7, None),
)


def age_bucket(published: datetime | None, *, now: datetime | None = None) -> str:
    """Return the age-segment label for *published* (IST-aware); 'undated' if unknown."""
    if published is None:
        return "undated"
    now = to_ist(now or datetime.now(IST))
    age_h = (now - to_ist(published)).total_seconds() / 3600.0
    for label, lo, hi in AGE_BUCKETS:
        if age_h >= lo and (hi is None or age_h < hi):
            return label
    return "future"  # published after 'now' (clock skew); kept visible, never hidden
