import type { Severity } from "../types";

const LABELS: Record<Severity, string> = {
  SEVERE: "SEVERE",
  CRITICAL: "CRITICAL",
  WARNING: "WARNING",
  INFO: "INFO",
};

export function SeverityChip({ level }: { level: Severity }) {
  return (
    <span className={`chip severity sev-${level.toLowerCase()}`} title={`Swarm severity: ${level}`}>
      {LABELS[level]}
    </span>
  );
}
