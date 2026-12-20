import { useEffect, useState } from "react";
import { fetchHealth } from "../api";
import type { HealthReport } from "../types";

export function HealthPanel() {
  const [report, setReport] = useState<HealthReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    let alive = true;
    const load = () =>
      fetchHealth()
        .then((h) => {
          if (alive) {
            setReport(h);
            setError(null);
          }
        })
        .catch((e: Error) => {
          if (alive) setError(e.message);
        });
    load();
    const id = setInterval(load, 30_000);
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, []);

  const status = error ? "unreachable" : report?.status ?? "…";
  const cls = status === "ok" ? "ok" : status === "degraded" ? "warn" : "down";

  return (
    <div className="health">
      <button
        className={`health-dot ${cls}`}
        onClick={() => setOpen(!open)}
        title={error ? `health check failed: ${error}` : "System health"}
      >
        {status}
      </button>
      {open && report && (
        <div className="health-pop">
          <div className="hp-row">
            <b>{report.product}</b> v{report.version} · up {Math.floor(report.uptime_s / 60)}m
          </div>
          <div className="hp-row policy">
            requires_key: <code>null</code> — all {report.channels.length} channels zero-key
          </div>
          <ul className="hp-checks">
            {report.checks.map((c) => (
              <li key={c.name} data-status={c.status}>
                <span className="ck">{c.status === "pass" ? "✓" : c.status === "warn" ? "!" : "✗"}</span>
                {c.name}: {c.detail}
              </li>
            ))}
          </ul>
          <div className="hp-breakers">
            breakers:{" "}
            {Object.keys(report.breakers).length === 0
              ? "none"
              : Object.entries(report.breakers)
                  .map(([k, v]) => `${k}=${v}`)
                  .join(", ")}
          </div>
        </div>
      )}
      {open && error && (
        <div className="health-pop">
          <div className="hp-row">health check failed</div>
          <div className="hp-row policy">
            <code>{error}</code>
          </div>
          <div className="hp-row">
            Search still works if this message is the only problem. Open <code>/api/health</code> in
            the browser address bar to see the raw response.
          </div>
        </div>
      )}
    </div>
  );
}
