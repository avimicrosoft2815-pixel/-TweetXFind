# TweetXFind — Architecture

## 1. Overview

TweetXFind is a zero-key open-web keyword search engine. A single search bar
drives two primitives:

1. **keyword-to-search** — discovery of posts/replies/articles by keyword
   across 7 independent channels.
2. **keyword-to-context** — hydration of X posts (full text, author,
   engagement) without login.

Design constraints (hard rules, enforced by the audit gate):

- No API keys, no logins, no cookies, no guest tokens.
- No CAPTCHA/anti-bot bypass: detect → circuit-break → drop.
- No VPN/Tor/Docker. Plain local HTTP.
- Click-through only: the server never ingests source content until the user
  clicks through to the source in a new tab.

## 2. Process model

One process: `uvicorn` serving FastAPI. The SPA (`frontend/dist`) is served
as static files by the same app (SPA fallback for non-`/api` routes). The
feed coordinator runs as an asyncio task inside the app lifespan.

```
uvicorn (tweetxfind.server:app)
├── FastAPI routes (/api/*, static SPA)
├── asyncio tasks: coordinator._loop (feed polling)
└── per-request: SearchRun (parallel channel tasks → arrival-order queue)
```

## 3. Request pipeline

```
SearchRequest (q, window, depth, channels)
  → SearchRun.stream()
    → for each enabled channel: asyncio task → ChannelContext.emit(result)
      → arrival-order asyncio.Queue
        → _emit(): dedup → severity → BM25 → ledger → SSE frame
          → status(result)/done
```

- **Arrival order is sacred.** Results are emitted in the order channels
  produce them; never re-sorted. BM25 IDF is computed against the running
  corpus (deterministic given arrival order).
- **Channel isolation.** A crashing channel emits an `error` status; the
  stream continues.
- **Depth.** UI ceiling 100/node; server ceiling 150. Channels stop after
  `depth` emitted results.
- **Dedup.** By canonical URL (query/fragment stripped, lowercased host).

## 4. X/Twitter channel (3 stages)

- **Stage 1 — discovery.** `site:x.com` keyword queries routed across
  independent ddgs backends (yahoo → brave → mojeek …), each with its own
  circuit-breaker key and per-backend semaphore. Empty results never strike
  breakers.
- **Stage 2 — Snowflake→IST pre-filter.** Tweet IDs decode to UTC timestamps
  (`snowflake.py`); out-of-window tweets are dropped *before* hydration,
  saving the expensive Stage 3 calls. Plausibility bounds reject junk IDs
  (pre-2011 decodes, >1 day in the future).
- **Stage 3 — tiered hydration** (`hydration.py`), batches of 5, 0.25s pause:
  1. FxTwitter (rich JSON: text, author, engagement),
  2. X Syndication CDN with base-36 token,
  3. oEmbed,
  4. snippet fallback (search-result text).
  Results cached in SQLite with a 20-minute TTL. No top-6 cap.

## 5. Open-web channels

- **Reddit / Threads** — `site:` queries through the same engine router
  (independent indexes; one dead backend never blocks the others).
- **DDG News** — news-vertical search with time bounds.
- **BBC / Reuters / Al Jazeera** — direct RSS mounts through the mounting
  layer (Report 6 Solution C): `stealth_client` (honest UA pool, warm-up,
  403→re-warm, 429→Retry-After), `behavioral_prober` (bot-biased adaptive
  delays), `coordinator` (singleton feed cache; cold fetch is lock-deduped
  so N concurrent searches share one HTTP call), `telemetry_ingress`
  (RSS→items, redirect sentinel), `stream_mounter` (self-healing worker).

## 6. Resilience

- **Circuit breaker** (`circuit.py`): per-backend; 2 CAPTCHAs or 3 errors
  drops the backend for the session. `POST /api/breakers/reset` re-arms.
- **Rate limiting** (`ratelimit.py`): per-backend token buckets + global
  concurrency caps.
- **Health** (`health.py`): side-effect-free report — requires_key audit,
  zero-key policy, breaker states, store stats, coordinator freshness.

## 7. Storage

SQLite (WAL mode) via `store.py`:

- `hydration_cache` — tweet_id → hydrated payload, 20-min TTL.
- `result_ledger` — every emitted result (channel, URL, severity, relevance)
  for continuity/stats.
- `searches` — search log (query, window, depth, counts, elapsed).

## 8. Time

All window filtering is strict IST (UTC+05:30) via `timeutil.py`:
`24h / 7d / 10d / 30d / any`. Naive datetimes are assumed IST. X Stage 2
uses snowflake-decoded UTC converted to IST.

## 9. Scoring

- **Severity** (`severity.py`): 4 levels. False-positive guards: bare "war"
  never matches; single-source CRITICAL requires ≥2 high-impact hits, else
  WARNING.
- **BM25** (`bm25.py`): k1=1.2, b=0.75; corpus = running arrival-order
  corpus including self (first result scores > 0). Tiers: high / possible /
  low by normalized score.

## 10. Frontend

React 18 + TypeScript + Vite. SSE consumed via `fetch` + `ReadableStream`
(EventSource can't abort mid-stream). Components: `SearchBar`,
`WindowSelector`, `ChannelToggles`, `ResultCard`, `StatsBar`, `HealthPanel`,
severity/relevance chips. Dev server proxies `/api` → `:8000`; production
build is served by FastAPI.

## 11. Testing

`pytest` suite (153 tests) is fully mocked — no network access. Test seams:
`engines.set_search_fn`, `hydration.set_transport`, in-memory SQLite store,
in-place breaker reset. The zero-API audit runs both as a standalone script
(`scripts/audit_zero_api.py`) and as a pytest module
(`tests/test_zero_api_audit.py`).

## 12. Known live-run ceilings (zero-API reality)

- ~6–7 hydrated tweets per 24h window under zero-API (hydration tier
  availability).
- Reddit/Threads `site:` channels may return 0 hits depending on index
  coverage — by design they degrade gracefully (empty ≠ error).
- Yahoo is the only productive engine for `site:x.com` page 1 (7 results/page
  hard cap); Brave indexes `site:twitter.com`, not `site:x.com`.
- DDG/Startpage circuit-break fast (0 hits) → dropped, never bypassed.
