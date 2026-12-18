# TweetXFind

**Zero-API-key, zero-login open-web keyword search** — a single search bar that
discovers posts, replies, and articles across the open web by keyword, with no
external dependency on the host: no API keys, no logins, no cookies, no
CAPTCHA bypass, no VPN/Tor/Docker. One lightweight local Python server.

Two primitives:

- **keyword-to-search** — discovery across 7 independent zero-key channels
  (X/Twitter, Reddit, Threads, DDG News, BBC, Reuters, Al Jazeera) using
  independent search indexes and direct RSS mounts.
- **keyword-to-context** — tweet hydration: Stage 2 Snowflake→IST pre-filter,
  then Stage 3 tiered hydration (FxTwitter → X Syndication CDN base-36 token
  → oEmbed → snippet fallback), batches of 5, 0.25s pause, 20-minute TTL
  cache, no top-6 cap.

Results stream in **arrival order** over SSE with strict **IST** time windows
(24h / 7d / 10d / 30d / Any), 4-level severity (SEVERE / CRITICAL / WARNING /
INFO), and BM25 relevance tiers (high / possible / low). Click-through opens
the source in a new tab — the server never ingests content until you click.

---

## Quickstart

```bash
# 1. Backend deps (Python 3.11+)
pip install -e ".[dev]"

# 2. Frontend deps + build (Node 18+)
cd frontend && npm install && npm run build && cd ..

# 3. Run (API + SPA on http://localhost:8000)
make run
```

Open http://localhost:8000, type a keyword, hit search. Results stream in as
they arrive.

### Development mode

```bash
# terminal 1 — API
make dev

# terminal 2 — Vite dev server (proxies /api → :8000)
cd frontend && npm run dev   # http://localhost:5173
```

### CLI

```bash
python -m tweetxfind.cli serve --port 8000
python -m tweetxfind.cli search "election fraud" --window 24h --depth 50
python -m tweetxfind.cli health
python -m tweetxfind.cli probe          # 3 read-only live probes (opt-in)
```

---

## Quality gates

```bash
make test       # pytest suite (153 tests, fully mocked — no network)
make audit      # zero-API / zero-login source audit → exit 0
make typecheck  # python compileall + tsc --noEmit
make build      # vite production build
```

---

## API

| Endpoint | Method | Description |
|---|---|---|
| `/api/search/stream` | GET | SSE stream: `status → result* → done` (arrival order, `Connection: close` on EOF) |
| `/api/search` | GET | Buffered JSON search (same pipeline, one response) |
| `/api/health` | GET | Health report incl. `requires_key: null` audit + breaker states |
| `/api/channels` | GET | Channel registry + audit + breaker snapshot |
| `/api/stats` | GET | Store + coordinator stats |
| `/api/breakers/reset` | POST | Reset one (or all) circuit breakers |
| `/` | GET | Built SPA (or a JSON placeholder until you run `make build`) |

### SSE example

```bash
curl -N "http://localhost:8000/api/search/stream?q=election%20fraud&window=24h&depth=100"
```

Events: `status` (channel started/done/error), `result` (one SearchResult JSON
per line), `done` (totals, per-channel counts, elapsed, breaker snapshot).

---

## Architecture

```
┌────────────────────────────── React + Vite + TS SPA ──────────────────────────────┐
│  SearchBar · WindowSelector · ChannelToggles · ResultCard · StatsBar · HealthPanel │
└───────────────────────────────┬───────────────────────────────────────────────────┘
                                │ SSE (arrival order)
┌───────────────────────────────▼───────────────────────────────────────────────────┐
│  FastAPI server (tweetxfind/server.py) — lifespan starts the feed coordinator     │
│  /api/search/stream · /api/search · /api/health · /api/channels · /api/stats       │
└───────────────────────────────┬───────────────────────────────────────────────────┘
                                │
┌───────────────────────────────▼───────────────────────────────────────────────────┐
│  SearchRun orchestrator (stream.py) — parallel channels → arrival-order queue     │
│  severity + BM25 + ledger on emit · dedup by canonical URL                        │
└───┬─────────┬─────────┬─────────┬─────────┬─────────┬─────────┬─────────┬─────────┘
    │         │         │         │         │         │         │         │
   X/Twitter Reddit  Threads  DDG News   BBC    Reuters  Al Jazeera
  (3-stage) (site:) (site:) (news)  (mount) (mount) (mount)
    │         │         │         │         │         │         │
    └────┬────┴────┬────┴─────────┴────┬────┴────┬────┴────┬────┴────┬────┘
         │         │                   │         │         │         │
    engines.py  (ddgs backends:        │    mounting layer (Report 6 Solution C)
    yahoo/brave/mojeek/startpage/     │    stealth_client · behavioral_prober
    duckduckgo/bing — each with its   │    coordinator (feed cache, lock-dedup)
    own circuit breaker + semaphore)  │    telemetry_ingress · stream_mounter
                                      │
                        hydration.py (X Stage 3: FxTwitter → syndication CDN
                        → oEmbed → snippet; batches of 5; 20-min TTL cache)
                                      │
                        store.py (SQLite WAL: hydration cache, result ledger,
                        search log) · circuit.py · ratelimit.py · severity.py
                        bm25.py · snowflake.py · timeutil.py (strict IST)
```

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full design and
[`docs/CHANNELS.md`](docs/CHANNELS.md) for per-channel contracts.

---

## Policy (non-negotiable)

- **Zero API keys.** Every channel declares `requires_key = None`; the audit
  gate (`scripts/audit_zero_api.py`, also enforced in CI and in the pytest
  suite) fails the build if a keyed dependency appears.
- **Zero logins.** No cookies, no session IDs, no guest tokens, no scrapers
  that require authentication.
- **Zero CAPTCHA bypass.** Challenge detected → circuit-break → drop the
  backend for the session (2 CAPTCHAs or 3 errors). Never bypassed.
- **No VPN / Tor / Docker.** Plain local HTTP with honest browser headers.
- **Click-through only.** The server never ingests page content; clicking a
  result opens the source in a new tab.

---

## Configuration

Copy `.env.example` to `.env` if you want to tune operational knobs
(host/port, data dir, depth, hydration TTL, feed poll interval). There are no
credentials to configure — by design.

## License

Proprietary. All rights reserved.
