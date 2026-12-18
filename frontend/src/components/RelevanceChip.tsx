import type { Relevance } from "../types";

const LABELS: Record<Relevance, string> = {
  high: "high relevance",
  possible: "possible",
  low: "low",
};

export function RelevanceChip({ level, score }: { level: Relevance; score: number }) {
  return (
    <span
      className={`chip relevance rel-${level}`}
      title={`BM25 score ${score.toFixed(3)}`}
    >
      {LABELS[level]}
    </span>
  );
}
