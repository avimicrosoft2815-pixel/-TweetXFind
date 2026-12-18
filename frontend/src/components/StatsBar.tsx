import type { DoneEvent } from "../types";

const BUCKET_ORDER = ["0-24h", "24-48h", "48-72h", "3-7d", "older", "undated", "future"];

interface Props {
  total: number;
  done: DoneEvent | null;
  elapsedMs: number;
  streaming: boolean;
  openBreakers: number;
  buckets: Record<string, number>;
}

export function StatsBar({ total, done, elapsedMs, streaming, openBreakers, buckets }: Props) {
  const hydrated = done?.hydrated ?? 0;
  return (
    <div className="stats" aria-live="polite">
      <span className="stat">
        <b>{total}</b> results
      </span>
      <span className="stat">
        <b>{(elapsedMs / 1000).toFixed(1)}s</b> {streaming ? "streaming…" : "elapsed"}
      </span>
      {hydrated > 0 && (
        <span className="stat">
          <b>{hydrated}</b> hydrated
        </span>
      )}
      {done && (
        <span className="stat muted">
          breakers: {Object.keys(done.breakers).length === 0 ? "none" : Object.entries(done.breakers).filter(([, v]) => v === "open").length + " open"}
        </span>
      )}
      {openBreakers > 0 && (
        <span className="stat warn" title="No response or challenge detected. The source is paused for this session. It is never bypassed.">
          {openBreakers} source{openBreakers > 1 ? "s" : ""} paused this session
        </span>
      )}
      {BUCKET_ORDER.filter((k) => (buckets[k] ?? 0) > 0).map((k) => (
        <span key={k} className="stat bucket" title={`Results published in the ${k} age segment (IST)`}>
          {k} <b>{buckets[k]}</b>
        </span>
      ))}
      <span className="stat policy" title="No API keys · no logins · no CAPTCHA bypass">
        zero-key · zero-login
      </span>
    </div>
  );
}
