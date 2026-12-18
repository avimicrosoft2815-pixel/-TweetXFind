"""Circuit breaker: 2 CAPTCHA / 3 errors → open; empty never strikes."""

from __future__ import annotations

from tweetxfind.circuit import CircuitBreaker, looks_like_challenge


def test_closed_by_default():
    b = CircuitBreaker()
    assert b.allow("engine")
    assert b.state("engine") == "closed"


def test_three_errors_open():
    b = CircuitBreaker()
    assert not b.record_error("e", "x1")
    assert not b.record_error("e", "x2")
    assert b.record_error("e", "x3") is True
    assert not b.allow("e")
    assert b.state("e") == "open"


def test_two_captcha_open():
    b = CircuitBreaker()
    assert not b.record_captcha("e")
    assert b.record_captcha("e") is True
    assert not b.allow("e")


def test_success_resets_counters():
    b = CircuitBreaker()
    b.record_error("e")
    b.record_error("e")
    b.record_success("e")
    b.record_error("e")
    b.record_error("e")
    assert b.allow("e")  # success wiped the streak


def test_open_is_terminal_until_reset():
    b = CircuitBreaker()
    for _ in range(3):
        b.record_error("e")
    assert not b.allow("e")
    # further records don't matter
    b.record_success("e")
    assert not b.allow("e")
    b.reset("e")
    assert b.allow("e")


def test_isolation_between_backends():
    b = CircuitBreaker()
    for _ in range(3):
        b.record_error("bad")
    assert not b.allow("bad")
    assert b.allow("good")


def test_snapshot_and_detail():
    b = CircuitBreaker()
    b.record_error("x")
    b.record_captcha("y")
    snap = b.snapshot()
    assert snap["x"] == "closed" and snap["y"] == "closed"
    det = b.detail()
    assert det["x"]["errors"] == 1
    assert det["y"]["captcha_hits"] == 1


def test_looks_like_challenge():
    assert looks_like_challenge(429, "slow down") is not None
    assert looks_like_challenge(200, "please complete the captcha") is not None
    assert looks_like_challenge(403, "verify you are human") is not None
    assert looks_like_challenge(200, "normal page content") is None


def test_looks_like_challenge_429_without_marker_is_rate_limit():
    r = looks_like_challenge(429, "too many requests")
    assert r == "http 429"
