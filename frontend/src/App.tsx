import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { openSearchStream, type SearchParams } from "./api";
import { SearchBar } from "./components/SearchBar";
import { WindowSelector } from "./components/WindowSelector";
import { ChannelToggles } from "./components/ChannelToggles";
import { ResultCard } from "./components/ResultCard";
import { StatsBar } from "./components/StatsBar";
import { HealthPanel } from "./components/HealthPanel";
import type { ChannelInfo, ChannelStatusEvent, DoneEvent, SearchResult, TimeWindow } from "./types";

const DEPTH = 100; // UI slider ceiling per spec (server cap 150)
const WATCH_INTERVAL_MS = 120_000; // re-check every 2 minutes while watching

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
  const [watching, setWatching] = useState(false);
  const [lastCheck, setLastCheck] = useState<string | null>(null);
  const [newInLastCheck, setNewInLastCheck] = useState(0);

  const abortRef = useRef<(() => void) | null>(null);
  const timerRef = useRef<number | null>(null);
  const seenRef = useRef<Set<string>>(new Set());
  const streamingRef = useRef(false);
  const queryRef = useRef("");
  const startRef = useRef<(q: string, append: boolean) => void>(() => {});

  useEffect(() => {
    fetch("/api/channels")
      .then((r) => r.json())
      .then((data: { channels: ChannelInfo[] }) => {
        setChannels(data.channels);
        setEnabled(new Set(data.channels.filter((c) => c.default_enabled).map((c) => c.name)));
      })
      .catch(() => setError("cannot reach backend"));
  }, []);

  useEffect(() => {
    streamingRef.current = streaming;
  }, [streaming]);

  const stopStream = useCallback(() => {
    abortRef.current?.();
    abortRef.current = null;
    if (timerRef.current) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    setStreaming(false);
  }, []);

  // append=false: fresh search, clears the list. append=true: re-check, keeps the list
  // and adds only results whose canonical URL has not been seen before.
  const startSearch = useCallback(
    (q: string, append: boolean) => {
      stopStream();
      queryRef.current = q;
      setQuery(q);
      setError(null);
      setStreaming(true);
      setDone(null);
      setStatuses({});
      setCounts({});
      setElapsed(0);
      if (!append) {
        setResults([]);
        seenRef.current = new Set();
      }
      setNewInLastCheck(0);

      const t0 = performance.now();
      timerRef.current = window.setInterval(() => setElapsed(performance.now() - t0), 100);

      const params: SearchParams = {
        q,
        window: window_,
        depth: DEPTH,
        channels: Array.from(enabled),
      };

      abortRef.current = openSearchStream(params, {
        onResult: (r) => {
          const key = r.canonical_url || r.url;
          if (seenRef.current.has(key)) return;
          seenRef.current.add(key);
          setResults((prev) => [...prev, r]);
          if (append) setNewInLastCheck((n) => n + 1);
        },
        onStatus: (s: ChannelStatusEvent) => {
          setStatuses((prev) => ({ ...prev, [s.channel]: s.state }));
          if (typeof s.count === "number") {
            setCounts((prev) => ({ ...prev, [s.channel]: s.count as number }));
          }
        },
        onDone: (d) => {
          setDone(d);
          setElapsed(d.elapsed_ms);
          setStreaming(false);
          setLastCheck(new Date().toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata" }) + " IST");
          if (timerRef.current) {
            window.clearInterval(timerRef.current);
            timerRef.current = null;
          }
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

  // Keep refs pointing at the latest callback so the watch timer never uses a stale closure.
  useEffect(() => {
    startRef.current = startSearch;
  }, [startSearch]);

  // Re-check timer (only while watching and a query exists).
  useEffect(() => {
    if (!watching) return;
    const id = window.setInterval(() => {
      if (!streamingRef.current && queryRef.current) {
        startRef.current(queryRef.current, true);
      }
    }, WATCH_INTERVAL_MS);
    return () => window.clearInterval(id);
  }, [watching]);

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
        <SearchBar
          onSearch={(q) => startSearch(q, false)}
          loading={streaming}
          onStop={stopStream}
        />
        <WindowSelector value={window_} onChange={setWindow} disabled={streaming} />
        <ChannelToggles
          channels={channels}
          enabled={enabled}
          toggle={toggleChannel}
          counts={counts}
          states={statuses}
          disabled={streaming}
        />
        <div className="watch-row">
          <button
            type="button"
            className={`watch-toggle ${watching ? "on" : ""}`}
            onClick={() => setWatching((w) => !w)}
            disabled={!query}
            title="Re-check the same keyword every 2 minutes and add only new results"
          >
            {watching ? "watching every 2 min" : "watch for new results"}
          </button>
          <span className="watch-status">
            {lastCheck ? `last check ${lastCheck}` : "run a search first"}
            {lastCheck && watching ? ` · ${newInLastCheck} new in last check` : ""}
          </span>
        </div>
      </section>

      <StatsBar
        total={results.length}
        done={done}
        elapsedMs={elapsed}
        streaming={streaming}
        openBreakers={openBreakers}
        buckets={done?.buckets ?? {}}
      />

      {error && (
        <div className="error-banner" role="alert">
          {error}
          <button onClick={() => setError(null)}>✕</button>
        </div>
      )}

      <main className="results">
        {results.length === 0 && !streaming && !error && (
          <div className="empty">
            <p className="empty-title">
              {query ? "no results in this window" : "type a keyword to search the open web"}
            </p>
            <p className="empty-sub">
              keyword search across 7 zero key sources · strict IST windows · results stream in
              as they arrive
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
