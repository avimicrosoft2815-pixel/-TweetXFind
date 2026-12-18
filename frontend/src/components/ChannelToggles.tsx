import type { ChannelInfo } from "../types";

interface Props {
  channels: ChannelInfo[];
  enabled: Set<string>;
  toggle: (name: string) => void;
  counts: Record<string, number>;
  states: Record<string, string>;
  disabled?: boolean;
}

export function ChannelToggles({ channels, enabled, toggle, counts, states, disabled }: Props) {
  if (channels.length === 0) return null;
  return (
    <div className="channels" aria-label="Channel selection">
      {channels.map((c) => {
        const on = enabled.has(c.name);
        const st = states[c.name];
        const count = counts[c.name] ?? 0;
        return (
          <button
            key={c.name}
            type="button"
            className={`channel-pill ${on ? "on" : ""} ${st === "error" ? "err" : ""}`}
            onClick={() => toggle(c.name)}
            disabled={disabled}
            title={`${c.label} — requires_key: ${c.requires_key === null ? "none (zero-key)" : "keyed"}`}
          >
            <span className="dot" data-state={st ?? (on ? "idle" : "off")} />
            {c.label}
            {count > 0 && <span className="count">{count}</span>}
            {st === "error" && <span className="err-mark" title="channel error">!</span>}
          </button>
        );
      })}
    </div>
  );
}
