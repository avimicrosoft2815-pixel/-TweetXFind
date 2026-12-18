import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { openSearchStream, type SearchParams } from "./api";
import { SearchBar } from "./components/SearchBar";
import { WindowSelector } from "./components/WindowSelector";
import { ChannelToggles } from "./components/ChannelToggles";
import { ResultCard } from "./components/ResultCard";
import { StatsBar } from "./components/StatsBar";
import { HealthPanel } from "./components/HealthPanel";
import type {
  ChannelInfo,
  ChannelStatusEvent,
  DoneEvent,
  SearchResult,
  TimeWindow,
} from "./types";

const DEPTH = 100; // UI slider ceiling per spec (server cap 150)

export default function App() {
  const [channels, setChannels] = useState<ChannelInfo[]>([]);
  const [enabled, setEnabled] = useState<Set<string>>(new Set());
  const [window_, setWindow] = useState<TimeWindow>("24h");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [statuses, setStatuses] = useState<Record<string, string>>({});
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [done, setDone] = useState<DoneEvent | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [streaming, setStreaming] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [query, setQuery] = useState("");

  const abortRef = useRef<(() => void) | null>(null);
  const timerRef = useRef<number | null>(null);
  const listRef = useRef<HTMLDivElement>(null);

  // Load channel registry once
  useEffect(() => {
    fetch("/api/channels")
      .then((r) => r.json())
      .then((data: { channels: ChannelInfo[] }) => {
        setChannels(data.channels);
        setEnabled(new Set(data.channels.filter((c) => c.default_enabled).map((c) => c.name)));
      })
      .catch(() => setError("cannot reach backend"));
  }, []);

  const stopStream = useCallback(() => {
    abortRef.current?.();
    abortRef.current = null;
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    setStreaming(false);
  }, []);

  const startSearch = useCallback(
    (q: string) => {
      stopStream();
      setQuery(q);
      setResults([]);
      setStatuses({});
      setCounts({});
      setDone(null);
      setError(null);
      setElapsed(0);
      setStreaming(true);

      const t0 = performance.now();
      timerRef.current = window.setInterval(() => setElapsed(performance.now() - t0), 100);

      const params: SearchParams = {
        q,
        window: window_,
        depth: DEPTH,
        channels: Array.from(enabled),
      };

      const seen = new Set<string>();
      abortRef.current = openSearchStream(params, {
        onResult: (r) => {
          const key = r.canonical_url || r.url;
          if (seen.has(key)) return; // client-side dedup safety
          seen.add(key);
          setResults((prev) => [...prev, r]);
        },
        onStatus: (s: ChannelStatusEvent) => {
          setStatuses((prev) => ({ ...prev, [s.channel]: s.state }));
          if (typeof s.count === "number") {
            setCounts((prev) => ({ ...prev, [s.channel]: s.count as number }));
          }
        },
        onDone: (d) => {
          setDone(d);
          if (timerRef.current) {
            window.clearInterval(timerRef.current);
            timerRef.current = null;
          }
          setElapsed(d.elapsed_ms);
          setStreaming(false);
        },
        onError: (msg) => {
          setError(msg);
          setStreaming(false);
        },
        onClose: () => {
          setStreaming(false);
          if (timerRef.current) {
            window.clearInterval(timerRef.current);
            timerRef.current = null;
          }
        },
      });
    },
    [window_, enabled, stopStream],
  );

  useEffect(() => () => stopStream(), [stopStream]);

  const toggleChannel = useCallback((name: string) => {
    setEnabled((prev) => {
      const next = new Set(prev);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });
  }, []);

  const openBreakers = useMemo(
    () => Object.values(done?.breakers ?? {}).filter((v) => v === "open").length,
    [done],
  );

  return (
    <div className="app">
      <header className="top">
        <div className="brand">
          <span className="logo" aria-hidden="true" />
          <h1>
            TweetX<span className="accent">Find</span>
          </h1>
          <span className="tagline">open-web keyword intelligence</span>
        </div>
        <HealthPanel />
      </header>

      <section className="controls">
        <SearchBar onSearch={startSearch} loading={streaming} onStop={stopStream} />
        <WindowSelector value={window_} onChange={setWindow} disabled={streaming} />
        <ChannelToggles
          channels={channels}
          enabled={enabled}
          toggle={toggleChannel}
          counts={counts}
          states={statuses}
          disabled={streaming}
        />
      </section>

      <StatsBar
        total={results.length}
        done={done}
        elapsedMs={elapsed}
        streaming={streaming}
        openBreakers={openBreakers}
      />

      {error && (
        <div className="error-banner" role="alert">
          {error}
          <button onClick={() => setError(null)}>✕</button>
        </div>
      )}

      <main className="results" ref={listRef}>
        {results.length === 0 && !streaming && !error && (
          <div className="empty">
            <p className="empty-title">
              {query ? "no results in this window" : "type a keyword to search the open web"}
            </p>
            <p className="empty-sub">
              keyword-to-search discovery across 7 zero-key channels · keyword-to-context
              hydration for X posts · strict IST windows · arrival-order streaming
            </p>
          </div>
        )}
        {results.map((r) => (
          <ResultCard key={r.canonical_url + (r.tweet_id ?? "")} r={r} />
        ))}
        {streaming && results.length === 0 && (
          <div className="loading">
            <span className="spinner" /> querying independent indexes…
          </div>
        )}
      </main>

      <footer className="foot">
        <span>zero API keys · zero logins · zero CAPTCHA bypass · no VPN/Tor/Docker</span>
        <span className="sep">·</span>
        <span>times strict IST (UTC+05:30)</span>
        {done && (
          <>
            <span className="sep">·</span>
            <span>
              {done.total} results in {(done.elapsed_ms / 1000).toFixed(1)}s
            </span>
          </>
        )}
      </footer>
    </div>
  );
}
