"""Severity engine: 4 levels + the two false-positive guards."""

from __future__ import annotations

from tweetxfind.severity import assess_severity


def test_default_info():
    v = assess_severity("new smartphone released with better battery")
    assert v.level == "INFO"


def test_war_bare_token_never_matches():
    """Guard 1: 'trade war' / 'cold war' style bare 'war' must not fire."""
    v = assess_severity("trade war talk pushes markets lower")
    assert v.level in ("INFO", "WARNING")
    assert "warfare" not in v.hits
    assert "armed conflict" not in v.hits


def test_warfare_matches_high_impact():
    v = assess_severity("intense warfare along the border this week")
    assert v.high_impact_hits >= 1


def test_single_high_impact_downgrades_critical():
    """Guard 2: single-source CRITICAL needs >= 2 high-impact hits."""
    v = assess_severity("armed conflict reported near the border", single_source=True)
    # only one high-impact pattern → not CRITICAL
    assert v.level in ("WARNING", "INFO")
    assert v.level != "CRITICAL"


def test_two_high_impacts_reach_critical():
    v = assess_severity(
        "armed conflict escalates as invasion forces cross the border",
        single_source=True,
    )
    assert v.high_impact_hits >= 2
    assert v.level == "CRITICAL"


def test_severe_patterns():
    v = assess_severity("mass casualty event after building collapse")
    assert v.level == "SEVERE"


def test_severe_bypasses_two_hit_rule():
    v = assess_severity("nuclear strike threat issued", single_source=True)
    assert v.level == "SEVERE"


def test_warning_patterns():
    v = assess_severity("workers stage strike action over wages")
    assert v.level == "WARNING"


def test_empty_text():
    v = assess_severity("")
    assert v.level == "INFO"


def test_earthquake_magnitude():
    v = assess_severity("magnitude 7.2 earthquake strikes the region")
    assert v.high_impact_hits >= 1
