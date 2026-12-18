"""Okapi BM25 relevance scorer → high / possible / low tiers.

Streaming design: IDF is computed from the *running* corpus (results already
seen in this search). Scoring is therefore deterministic given arrival order,
which is exactly the contract the SSE stream makes with the UI.
"""

from __future__ import annotations

import math
import re
from collections import Counter

K1 = 1.2
B = 0.75

# Tier thresholds on the normalised score (ULTRA_PROMPT.md §4.2)
HIGH_THRESHOLD = 0.55
POSSIBLE_THRESHOLD = 0.25
# Absolute floor: a raw score below this can never be "high".
HIGH_RAW_FLOOR = 1.0

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9'’-]*", re.IGNORECASE)


def tokenize(text: str) -> list[str]:
    return [t.lower().strip("'’-") for t in _TOKEN_RE.findall(text or "")]


class BM25Scorer:
    """Incremental BM25 over a growing corpus.

    Usage:
        scorer = BM25Scorer()
        for result in arrival_order:
            score = scorer.score_and_add(doc_text, query_tokens)
            tier  = scorer.tier(score)
    """

    def __init__(self, k1: float = K1, b: float = B) -> None:
        self.k1 = k1
        self.b = b
        self._doc_len: list[int] = []
        self._tf: list[Counter[str]] = []
        self._df: Counter[str] = Counter()
        self._avg_len: float = 0.0
        self._max_score: float = 0.0

    # -- corpus maintenance ------------------------------------------------

    def _add_doc(self, tokens: list[str]) -> int:
        idx = len(self._tf)
        tf = Counter(tokens)
        self._tf.append(tf)
        self._doc_len.append(len(tokens))
        for term in tf:
            self._df[term] += 1
        total = sum(self._doc_len)
        self._avg_len = total / len(self._doc_len) if self._doc_len else 0.0
        return idx

    @property
    def corpus_size(self) -> int:
        return len(self._tf)

    # -- scoring -----------------------------------------------------------

    def idf(self, term: str) -> float:
        n = len(self._tf)
        df = self._df.get(term, 0)
        # BM25+ style smooth idf, always positive.
        return math.log(1.0 + (n - df + 0.5) / (df + 0.5))

    def score(self, text: str, query_tokens: tuple[str, ...] | list[str]) -> float:
        """Score *text* against query_tokens WITHOUT adding it to the corpus."""
        tokens = tokenize(text)
        if not tokens or not query_tokens or not self._tf:
            return 0.0
        tf = Counter(tokens)
        doc_len = len(tokens)
        avg = self._avg_len or float(doc_len)
        score = 0.0
        for term in query_tokens:
            f = tf.get(term, 0)
            if f == 0:
                continue
            idf = self.idf(term)
            denom = f + self.k1 * (1.0 - self.b + self.b * doc_len / avg)
            score += idf * (f * (self.k1 + 1.0)) / denom
        return score

    def score_and_add(
        self, text: str, query_tokens: tuple[str, ...] | list[str]
    ) -> float:
        """Score the doc against a corpus that includes itself (arrival order).

        Using corpus+self for IDF means the very first result scores > 0
        (an empty corpus would otherwise zero everything), and later results
        see the growing corpus — deterministic given arrival order.
        """
        tokens = tokenize(text)
        if not tokens or not query_tokens:
            self._add_doc(tokens)
            return 0.0

        tf = Counter(tokens)
        doc_len = len(tokens)
        # Corpus-with-self statistics
        n = len(self._tf) + 1
        avg_pool = self._doc_len + [doc_len]
        avg = sum(avg_pool) / len(avg_pool)

        score = 0.0
        for term in query_tokens:
            f = tf.get(term, 0)
            if f == 0:
                continue
            df = self._df.get(term, 0) + 1  # self contains the term
            idf = math.log(1.0 + (n - df + 0.5) / (df + 0.5))
            denom = f + self.k1 * (1.0 - self.b + self.b * doc_len / avg)
            score += idf * (f * (self.k1 + 1.0)) / denom

        self._add_doc(tokens)
        if score > self._max_score:
            self._max_score = score
        return score

    def tier(self, score: float) -> str:
        """Map a raw score to high / possible / low.

        Normalisation: score / (score + 1) squashes to (0, 1); we additionally
        scale by the running max so early results aren't auto-graded down.
        """
        if score <= 0:
            return "low"
        norm = score / (score + 1.0)
        if self._max_score > 0:
            rel = score / self._max_score
            norm = max(norm, rel * 0.5)
        if norm >= HIGH_THRESHOLD and score >= HIGH_RAW_FLOOR:
            return "high"
        if norm >= POSSIBLE_THRESHOLD:
            return "possible"
        return "low"


def tier_for(score: float, max_score: float) -> str:
    """Pure tier function (used by tests and offline re-scoring)."""
    if score <= 0:
        return "low"
    norm = score / (score + 1.0)
    if max_score > 0:
        norm = max(norm, (score / max_score) * 0.5)
    if norm >= HIGH_THRESHOLD and score >= HIGH_RAW_FLOOR:
        return "high"
    if norm >= POSSIBLE_THRESHOLD:
        return "possible"
    return "low"
