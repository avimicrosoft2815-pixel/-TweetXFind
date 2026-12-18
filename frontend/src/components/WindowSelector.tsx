import type { TimeWindow } from "../types";

const WINDOWS: { id: TimeWindow; label: string }[] = [
  { id: "24h", label: "Past 24 Hours" },
  { id: "48h", label: "Past 48 Hours" },
  { id: "72h", label: "Past 72 Hours" },
  { id: "7d", label: "7 Days" },
  { id: "10d", label: "10 Days" },
  { id: "30d", label: "30 Days" },
  { id: "any", label: "Any Time" },
];

interface Props {
  value: TimeWindow;
  onChange: (w: TimeWindow) => void;
  disabled?: boolean;
}

export function WindowSelector({ value, onChange, disabled }: Props) {
  return (
    <div className="windows" role="radiogroup" aria-label="Time window (IST)">
      {WINDOWS.map((w) => (
        <button
          key={w.id}
          type="button"
          role="radio"
          aria-checked={value === w.id}
          className={`window-pill ${value === w.id ? "active" : ""}`}
          onClick={() => onChange(w.id)}
          disabled={disabled}
          title="All times filtered strictly in IST (UTC+05:30)"
        >
          {w.label}
        </button>
      ))}
      <span className="tz-badge" title="Strict India Standard Time window filtering">
        IST
      </span>
    </div>
  );
}
