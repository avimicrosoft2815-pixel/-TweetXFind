"""query understanding."""

from __future__ import annotations

from tweetxfind.query import understand_query, text_matches_query


def test_basic_plan():
    plan = understand_query("election fraud 2026")
    assert plan.q_search == "election fraud 2026"
    assert "election" in plan.core_tokens
    assert "fraud" in plan.core_tokens
    assert "2026" not in plan.core_tokens  # digits dropped


def test_stopwords_removed():
    plan = understand_query("the war of the worlds")
    assert "the" not in plan.core_tokens
    assert "of" not in plan.core_tokens
    assert "war" in plan.core_tokens  # significance list keeps it; severity decides


def test_quoted_phrase():
    plan = understand_query('"climate emergency" policy')
    assert "climate emergency" in plan.phrases
    assert plan.is_phrase_query
    assert "policy" in plan.core_tokens


def test_whitespace_collapse():
    plan = understand_query("  multiple   spaces  ")
    assert plan.q_search == "multiple spaces"


def test_empty_query():
    plan = understand_query("   ")
    assert plan.q_search == ""
    assert plan.core_tokens == ()


def test_all_stopwords_fallback():
    plan = understand_query("the and or")
    # fallback keeps raw words so BM25 has input
    assert len(plan.core_tokens) >= 1


def test_dedup_tokens():
    plan = understand_query("modi modi modi visit")
    assert plan.core_tokens.count("modi") == 1


def test_text_matches_query():
    plan = understand_query("election fraud")
    assert text_matches_query("allegations of election fraud reported", plan)
    assert not text_matches_query("weather report for tomorrow", plan)


def test_text_matches_phrase():
    plan = understand_query('"climate emergency" now')
    assert text_matches_query("a climate emergency was declared", plan)
