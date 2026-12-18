"""BM25 scorer: tiers, streaming determinism, floors."""

from __future__ import annotations

from tweetxfind.bm25 import BM25Scorer, tier_for, tokenize


def test_tokenize():
    assert tokenize("Hello, World! hello") == ["hello", "world", "hello"]


def test_zero_score_for_empty():
    s = BM25Scorer()
    assert s.score("anything", ["x"]) == 0.0  # empty corpus


def test_matching_beats_non_matching():
    s = BM25Scorer()
    docs = [
        "election fraud allegations surface in several states",
        "banana bread recipe for the weekend",
        "fraud investigators examine election irregularities",
        "sunny weather today",
    ]
    q = ["election", "fraud"]
    scores = [s.score_and_add(d, q) for d in docs]
    assert scores[0] > scores[1]
    assert scores[2] > scores[3]


def test_tier_ordering():
    s = BM25Scorer()
    q = ["election", "fraud"]
    high_doc = "election fraud election fraud evidence"
    mid_doc = "election officials discuss fraud concerns"
    low_doc = "completely unrelated gardening content"
    sh = s.score_and_add(high_doc, q)
    sm = s.score_and_add(mid_doc, q)
    sl = s.score_and_add(low_doc, q)
    th, tm, tl = s.tier(sh), s.tier(sm), s.tier(sl)
    order = {"low": 0, "possible": 1, "high": 2}
    assert order[th] >= order[tm] >= order[tl]
    assert tl == "low"


def test_zero_score_is_low():
    s = BM25Scorer()
    s.score_and_add("some corpus doc", ["a", "b"])
    assert s.tier(0.0) == "low"


def test_pure_tier_function_floor():
    # raw score below HIGH_RAW_FLOOR never becomes high even if normalised high
    assert tier_for(0.5, 0.5) != "high"
    assert tier_for(0.0, 10.0) == "low"


def test_deterministic_given_arrival_order():
    def run(order):
        s = BM25Scorer()
        q = ["market", "crash"]
        return [round(s.score_and_add(d, q), 6) for d in order]

    docs_a = ["market crash fears", "quiet day at market", "crash on highway"]
    docs_b = list(reversed(docs_a))
    assert run(docs_a) == run(docs_a)  # deterministic
    assert run(docs_a) != run(docs_b)  # order-sensitive by design


def test_streaming_matches_batch_shape():
    """Streaming scorer never crashes on unicode/emoji/short docs."""
    s = BM25Scorer()
    q = ["ai", "regulation"]
    for doc in ["", "🚀 ai regulation", "ai", "regulation of ai systems in the eu ai regulation"]:
        s.score_and_add(doc, q)
    assert s.corpus_size == 4
