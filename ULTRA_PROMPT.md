# ULTRA PROMPT — TweetXFind (OSINT-ENGN-F1) Master Build Specification

> **This document is the governing spec for every agent and engineer working on this
> repository. Read it end-to-end before writing code. When this file and any other
> document disagree, THIS file wins. When this file and the source briefing disagree,
> the briefing's non-negotiable constraints (§0) win.**

---

## 0. NON-NEGOTIABLE CONSTRAINTS (violate nothing — these are policy, not preferences)

| # | Constraint | Rule |
|---|---|---|
| 1 | **Zero Login / Zero Cookies** | No personal accounts, session IDs, auth cookies, guest-token scraping, session-replay tools, or native X search. |
| 2 | **Zero External APIs / Zero API Keys** | No keyed search service, no keyed news API, no self-hosted search appliance, no third-party Reddit/X API — ever. Every channel ships with `requires_key = None`, enforced by an automated audit gate. |
| 3 | **Zero CAPTCHA / Anti-Bot Bypass** | Never solve, evade, or bypass CAPTCHAs, bot challenges, or login walls. Detect → circuit-break → drop. The ONLY sanctioned responses to a challenge are: stop calling that backend, record the trip, surface it in health output. |
| 4 | **No VPN / No Tor / No Docker** | Runs locally on a standard machine as a lightweight Python server. No infrastructure dependencies beyond Python 3.11+ and Node 20+ (build-time only for the UI). |
| 5 | **No company/organization names** | This project is under NDA. No company name, brand, or personnel name may appear in code, comments, docs, commit messages, UI strings, or filenames. Refer to the product only as **TweetXFind** and to the system only by its internal identifiers. |
| 6 | **No re-implementation of failed approaches** | The failed registry (§7) is closed. Any PR that re-introduces one of those approaches is rejected on sight. |
| 7 | **No server-side ingestion before click** | Discovery returns URLs/snippets/metadata only. Content of the target page is never fetched server-side. Click-through opens the source platform in a new tab. |

**Enforcement:** `tests/test_zero_api_audit.py` scans the entire source tree for
forbidden patterns and fails the build on any hit. This gate runs in CI.

---

## 1. PRODUCT DEFINITION

**TweetXFind** is a zero-API-key, zero-login, zero-CAPTCHA-bypass, open-web live
keyword search engine with a **single search bar** that performs two primitives:

### 1.1 Primitive A — keyword-to-search (Discovery)
A keyword (single or multi-word) fans out across independent open-web indexes and
public feeds **in parallel**, filtered to a strict IST (UTC+05:30) time window, and
streams results back **in exact fetch arrival order** over Server-Sent Events.

### 1.2 Primitive B — keyword-to-context (Hydration)
A bare discovered tweet URL is turned into a fully hydrated post — full text, author
display name + screen name, engagement metrics (likes / retweets / replies / views) —
**without any login, cookie, or API key**, using a 3-tier public-embed fallback chain.

### 1.3 Channels (exactly 7, all `requires_key = None`)

| # | Channel | Discovery mechanism |
|---|---|---|
| 1 | **X/Twitter** | Yahoo `site:x.com <q>` (page 1, timelimit retry `d`→`w`) ∪ Brave `site:twitter.com <q>` (pages 1–3), per-backend semaphores, circuit breakers, fast-drop dead engines → Snowflake/IST Stage-2 filter → 3-tier hydration |
| 2 | **Reddit** | `site:reddit.com <q>` open-web search (yahoo/brave/mojeek), strict date parsing, honest 0-hit tolerance |
| 3 | **Threads** | `site:threads.net <q>` open-web search |
| 4 | **DuckDuckGo News** | `ddgs.news()` public news index with its own semaphore + pacer |
| 5 | **BBC** | Google News RSS (`site:bbc.co.uk`) ∪ direct BBC RSS mounting (coordinator cache), keyword-filtered |
| 6 | **Reuters** | Google News RSS (`site:reuters.com`) ∪ direct Reuters news-sitemap mounting (coordinator cache), keyword-filtered |
| 7 | **Al Jazeera** | Google News RSS (`site:aljazeera.com`) |

### 1.4 Product contract (the search bar)

- Single input, single- or multi-word keyword → `understand_query()` → `q_search + core_tokens`.
- Time-window selector: **Past 24 Hours / 7 Days / 10 Days / 30 Days / Any Time** — strict IST, applied **before** any hydration call for X.
- Results stream via SSE in arrival order; each card carries:
  - 4-level swarm severity chip: **SEVERE · CRITICAL · WARNING · INFO**
  - BM25 relevance chip: **high · possible · low**
  - channel badge, published time (IST), source link
  - for hydrated X posts: full text, author, engagement metrics
- Click a card → **new tab** to the original source. No server-side page ingestion.
- Depth control up to 100/node (server hard ceiling 150).
- Zero regression: nothing in this build may break the alerting/corpus/console
  surfaces of prior generations (they live behind the same server; new code is additive).

---

## 2. SYSTEM ARCHITECTURE

```
                         ┌────────────────────────────────────────────────┐
                         │                 BROWSER UI                     │
                         │  SearchBar · WindowSelector · ChannelToggles    │
                         │  ArrivalOrderStream · SeverityChip · BM25Chip   │
                         └───────────────┬────────────────────────────────┘
                                         │ GET /api/search/stream  (SSE)
                                         │ GET /api/search         (JSON)
                                         │ GET /api/health · /api/channels · /api/stats
                                         ▼
┌───────────────────────────────────────────────────────────────────────────────┐
│ FastAPI SERVER (uvicorn, single process, 0.0.0.0)                             │
│                                                                               │
│  stream.py — Orchestrator                                                     │
│   ├─ understand_query()  →  q_search + core_tokens                            │
│   ├─ asyncio.Task per channel  →  shared arrival-order Queue                  │
│   ├─ per-channel isolation (one failure never kills the stream)               │
│   └─ SSE framing: status / result / done / error events                       │
│                                                                               │
│  scoring ── severity.py (4-level)  ·  bm25.py (high/possible/low)             │
│  gates   ── circuit.py (2 CAPTCHA or 3 errors → drop for session)             │
│            ratelimit.py (per-backend semaphores + pacers)                     │
│  time    ── timeutil.py (strict IST parsing, window filter)                   │
│            snowflake.py (tweet ID → exact creation time, zero network cost)   │
│  state   ── store.py (SQLite WAL: hydration TTL cache + result ledger)        │
└───────────────┬───────────────────────────────────────────────────────────────┘
                │
   ┌────────────┴─────────────┬──────────────────────┬───────────────────────┐
   ▼                          ▼                      ▼                       ▼
 x_twitter.py            reddit.py / threads.py   ddg_news.py          news_mounting
 Stage 1 discovery       open-web site: search   ddgs.news()          google_news_rss
  (yahoo ∪ brave,        via yahoo/brave/        own semaphore        direct mounting
   semaphores,            mojeek, breaker,        + 0.5s pacer         (coordinator
   fast-drop)             date parse                                 feed cache —
   Stage 2 filter                                             Solution C: ONE fetch
    (regex → snowflake                                        loop, workers pull
     → IST window)                                            raw XML over memory)
   Stage 3 hydration
    (batched 3-tier,
     TTL cache)
   │                          │                      │                       │
   └──────────────────────────┴──────────────────────┴───────────────────────┘
                                        │
                                        ▼
                     ┌──────────────────────────────────────────┐
                     │ OPEN WEB (no keys, no login, no bypass)  │
                     │  ddgs engines · Google News RSS ·         │
                     │  BBC RSS · Reuters sitemap ·              │
                     │  FxTwitter · X Syndication CDN · oEmbed   │
                     └──────────────────────────────────────────┘
```

### 2.1 Repository layout (target state)

```
TweetXFind/
├── ULTRA_PROMPT.md              ← this file (governing spec)
├── README.md                    ← public quickstart + feature overview
├── pyproject.toml               ← package metadata + console script `tweetxfind`
├── requirements.txt             ← pinned runtime deps
├── .env.example                 ← documented environment variables (all optional)
├── Makefile                     ← setup / test / audit / build / run gates
├── tweetxfind/                  ← Python package (the product)
│   ├── __init__.py              ← version
│   ├── config.py                ← settings + zero-key enforcement constants
│   ├── models.py                ← pydantic: SearchResult, SearchRequest, events
│   ├── timeutil.py              ← IST windows, strict date parsing
│   ├── snowflake.py             ← tweet ID → datetime
│   ├── query.py                 ← understand_query()
│   ├── bm25.py                  ← BM25 scorer → high/possible/low
│   ├── severity.py              ← 4-level severity engine
│   ├── circuit.py               ← per-backend circuit breakers
│   ├── ratelimit.py             ← named semaphores + pacers
│   ├── store.py                 ← SQLite: hydration cache + ledger + searches
│   ├── engines.py               ← ddgs wrapper (injectable for tests)
│   ├── hydration.py             ← 3-tier X hydration (injectable transport)
│   ├── stream.py                ← orchestrator + SSE event builder
│   ├── health.py                ← side-effect-free doctor
│   ├── server.py                ← FastAPI app + static frontend mount
│   ├── cli.py                   ← `tweetxfind serve|search|health|probe`
│   ├── channels/
│   │   ├── __init__.py          ← registry (name → channel, requires_key audit)
│   │   ├── base.py              ← BaseChannel contract
│   │   ├── x_twitter.py         ← Stage 1/2/3 pipeline
│   │   ├── reddit.py
│   │   ├── threads.py
│   │   ├── ddg_news.py
│   │   ├── bbc.py
│   │   ├── reuters.py
│   │   └── aljazeera.py
│   └── mounting/
│       ├── __init__.py
│       ├── behavioral_prober.py ← warm-up sequence, bot-signal detection
│       ├── stealth_client.py    ← durable browser-like httpx client
│       ├── telemetry_ingress.py ← format-specific fetchers (Reuters/BBC)
│       ├── stream_mounter.py    ← self-healing infinite poll loop
│       └── coordinator.py       ← single fetch loop + in-memory feed cache
├── frontend/                    ← Vite + React + TypeScript SPA
│   ├── package.json
│   ├── vite.config.ts
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx
│       ├── api.ts               ← SSE client (fetch + ReadableStream + abort)
│       ├── types.ts
│       ├── styles.css           ← dark OSINT dashboard theme
│       └── components/
│           ├── SearchBar.tsx
│           ├── WindowSelector.tsx
│           ├── ChannelToggles.tsx
│           ├── ResultCard.tsx
│           ├── SeverityChip.tsx
│           ├── RelevanceChip.tsx
│           ├── StatsBar.tsx
│           └── HealthPanel.tsx
├── tests/                       ← pytest suite, fully mocked HTTP (no live calls)
│   ├── conftest.py
│   ├── test_timeutil.py
│   ├── test_snowflake.py
│   ├── test_query.py
│   ├── test_bm25.py
│   ├── test_severity.py
│   ├── test_circuit.py
│   ├── test_ratelimit.py
│   ├── test_store.py
│   ├── test_engines.py
│   ├── test_hydration.py
│   ├── test_x_pipeline.py
│   ├── test_channels.py
│   ├── test_mounting.py
│   ├── test_stream.py
│   ├── test_api.py
│   └── test_zero_api_audit.py   ← the policy gate
├── scripts/
│   ├── probe_live.py            ← the 3 diagnostic probes (opt-in, live hosts)
│   └── audit_zero_api.py        ← standalone audit (also used by CI)
├── docs/
│   ├── ARCHITECTURE.md          ← deep-dive with data-flow walkthroughs
│   ├── API.md                   ← HTTP + SSE contract with examples
│   ├── OPERATIONS.md            ← deployment, systemd, reverse-proxy SSE notes
│   └── SECURITY.md              ← threat model + what we deliberately do NOT do
└── .github/workflows/ci.yml     ← pytest + audit + frontend build
```

---

## 3. THE X/TWITTER PIPELINE (exact behavior — implement to this)

### Stage 1 — Multi-Engine Discovery (parallel union)

| Engine | Query form | Pages | Rules |
|---|---|---|---|
| **yahoo** | `site:x.com <q>` | 1 | `timelimit='d'`; if empty, retry once with `timelimit='w'` (Stage 2 still enforces exact window). Yahoo page ≥2 is poisoned by ddgs → **never request page > 1**. |
| **brave** | `site:twitter.com <q>` | 1..3 (`X_BRAVE_MAX_PAGES`, default 3) | Stop early on empty page, all-duplicate page, or error. Brave indexes `site:twitter.com` but 0 on `site:x.com` — never swap the operator. |
| **duckduckgo** | `site:x.com <q>` ∪ `site:twitter.com <q>` | 1 | **Fast-drop**: first empty/throttle → mark dead for session. |
| **startpage** | `site:x.com <q>` ∪ `site:twitter.com <q>` | 1 | **Fast-drop** as above. |

- **Per-backend semaphores** (`_X_BACKEND_SEMS`): each engine key gets its own
  `asyncio.Semaphore` so a slow engine never blocks a healthy one. All X discovery
  runs under a dedicated X-channel semaphore, isolated from news/social pacers.
- **Circuit breaker per engine** (`x:yahoo`, `x:brave`, …): 2 CAPTCHA markers or
  3 errors → open for the session. **Empty results are NOT errors and never strike.**
- CAPTCHA/challenge markers: HTTP 429/503 + body containing `captcha`,
  `unusual traffic`, `sorry/index`, `g-recaptcha`, `verify you are human`, `anubis`.
  Response → record trip → drop backend → **never bypass**.
- `ddgs` calls are synchronous → always execute via `asyncio.to_thread`.

### Stage 2 — URL Hygiene, Dedup, Window (BEFORE any hydration call)

1. `TWEET_URL_RE` extracts `(handle, tweet_id)` from `x.com|twitter.com/<handle>/status/<id>`.
2. Non-status routes excluded: `/i/`, `/intent/`, `/search/`, `/explore/`, `/home/`, `/share/`, `/hashtag/`, `/messages/`.
3. Canonicalize to `https://x.com/<handle>/status/<id>`.
4. Dedup by `tweet_id` (first arrival wins — preserves arrival order).
5. Snowflake decode → exact UTC creation time (zero network cost).
6. Strict IST window filter — **out-of-window tweets are dropped here, before hydration**.

### Stage 3 — Batched 3-Tier Hydration

- Batches of **5** tweet IDs, **0.25 s** pause between batches, **20-minute TTL**
  cache in `store.py` (a repeat search never re-hydrates a warm tweet).
- Every surviving tweet is hydrated — **no top-N cap**.

| Tier | Endpoint | Timeout | Yields |
|---|---|---|---|
| 1 | `https://api.fxtwitter.com/status/{id}` | 3.5 s | full text, author, engagement |
| 2 | `https://cdn.syndication.twimg.com/tweet-result?id={id}&token={token}` | 3.5 s | full payload; `token` = base-36 of `((id / 1e15) × π)` with `0` and `.` stripped |
| 3 | `https://publish.twitter.com/oembed?url=https://twitter.com/i/web/status/{id}` | 3.0 s | author display name + HTML blockquote (text stripped) |
| 4 | discovery snippet | — | graceful fallback; `hydrated: false` |

- Per-tier failures fall through to the next tier; all tiers failing → snippet fallback.
- A hydration failure is recorded against the **hydration tier**, not against discovery
  engines (breaker separation).

---

## 4. SCORING ENGINES

### 4.1 Severity (4 levels)

- Pattern sets in `severity.py`, evaluated against `title + snippet + hydrated text`.
- Levels: `SEVERE > CRITICAL > WARNING > INFO` (default `INFO`).
- False-positive guards (hard requirements):
  - The bare token `war` NEVER matches. Only `warfare`, `armed conflict`,
    `war of`, `civil war`, `world war` etc. match.
  - Single-source CRITICAL requires **≥ 2 distinct high-impact pattern hits**;
    otherwise downgrade to `WARNING`. (`trade war` must not produce CRITICAL.)
- Purely local, deterministic, zero network.

### 4.2 BM25 relevance (3 tiers)

- Okapi BM25, `k1 = 1.2`, `b = 0.75`, IDF from the running result corpus
  (arrival-order streaming ⇒ IDF updates as results arrive; scoring is
  deterministic given arrival order).
- Document text = `title + snippet + hydrated text`, tokenized with the same
  `core_tokens` pipeline as the query.
- Tiers by normalized score: `high ≥ 0.55`, `possible ≥ 0.25`, else `low`
  (with an absolute floor: raw score < 1.0 ⇒ never `high`).

---

## 5. MOUNTING LAYER (BBC/Reuters direct feeds — Report 4/6 patterns)

Four layers, exactly as specified in the briefing:

1. **BehavioralProber** — one-shot at startup: `robots.txt → homepage → telemetry URL`
   with `random.uniform(0.2, 0.8)` s sleeps. Detects bot signals (CF-RAY header,
   `datadome` in first 500 bytes, 401/403/429, Retry-After) → sets
   `is_bot_protected`, `detected_rate_limit`. Bot-protected without Retry-After →
   adaptive delay biased 70 % to the slow end: `MIN + 0.7 × (MAX − MIN)`.
2. **StealthClient** — one durable `httpx.AsyncClient` per origin for the node's
   lifetime: `http2=False` (HTTP/2 TLS fingerprint is a bot signal), UA rotated from
   a pool of 4 (Chrome 125 / Safari 17.4 / Firefox 126 / Edge 125 — never twice in a
   row), `Sec-Fetch-*` headers, two header modes (document vs feed/XHR),
   `warm_up()`, `Referer: https://www.<origin>/` on feed fetches. 403/401 → warn +
   re-warm + rotate UA; 429 → sleep `Retry-After + random(0.5, 2.0)` s → `None`;
   timeout → `None`.
3. **TelemetryIngress** — `fetch_reuters()` (news-sitemap → RSS 2.0 converter,
   regex-first for CDATA titles, ElementTree fallback, follows first child of a
   `<sitemapindex>`), `fetch_bbc()` (plain RSS 2.0), dispatcher by target.
4. **StreamMounter** — infinite self-healing loop: never terminates unless
   `running=False`; on failure sleeps **1.5 × normal delay**; never busy-loops;
   warm-up once, session reused.

**Coordinator feed cache (Report 6, Solution C — P0):**
- ONE asyncio task owns ALL external HTTP for mounting targets: polls Reuters +
  BBC every `FEED_POLL_SECONDS` (default 17 s) → raw XML in an in-memory cache
  with timestamps.
- Search channels pull from the coordinator (≈0 extra HTTP, ≈0 ms latency)
  instead of hitting origins → the 429 failure class is structurally eliminated.
- Channels never fetch mounting origins directly when the coordinator is warm;
  a cold cache triggers a single on-demand coordinator refresh (deduped by lock).

---

## 6. SERVER, SSE, AND API CONTRACT

### 6.1 SSE endpoint

```
GET /api/search/stream?q=<keyword>&window=24h|7d|10d|30d|any&depth=100&channels=x,reddit,...
```

Event types (each `event:` + `data:` JSON):

| Event | Payload | When |
|---|---|---|
| `status` | `{channel, state: started\|done\|error\|breaker_open, detail?}` | channel lifecycle |
| `result` | full `SearchResult` JSON | arrival order, one per result |
| `done` | `{total, counts, elapsed_ms, breakers}` | all channels finished |
| `error` | `{channel?, error}` | stream-level failure |

- Response headers: `Content-Type: text/event-stream`, `Cache-Control: no-cache`,
  `Connection: close`, `X-Accel-Buffering: no`.
- `Connection: close` on EOF (the historical hang bug — do not regress).
- Client abort (`disconnect`) cancels all channel tasks cleanly.

### 6.2 JSON + ops endpoints

- `GET /api/search?...` → same pipeline, buffered JSON (for scripting/integrations).
- `GET /api/health` → side-effect-free doctor: version, uptime, channel registry
  (`requires_key` all null), breaker states, store stats, config summary.
  **No network calls, no subprocesses, no auth-triggering probes.**
- `GET /api/channels` → channel metadata + breaker states.
- `GET /api/stats` → store counters (hydrations cached, searches, ledger rows).
- `GET /` → built SPA; SPA fallback for unknown non-`/api` paths.

### 6.3 Error discipline

- One channel's exception → `status: error` event + stream continues.
- Never raise out of the SSE generator after the first byte.
- All timeouts bounded; no unbounded awaits.

---

## 7. CLOSED FAILURE REGISTRY (do not retry — ever)

**X/Twitter:** session/cookie replay · guest-token scraping · single-engine DDG +
top-6 cap · Brave+Google `after:` operator mixing · nonexistent ddgs backends ·
Google no-JS SERP (`gbv=1`) · ddgs Yahoo pages 2–5 (poisoned tokens) · Bing public
RSS (ignores `site:`) · Nitter/XCancel mirrors · local search appliances (Docker) ·
keyed search APIs (any) · third-party Reddit/X link harvesters · "unlimited mode"
(cap removal without fixing upstream).

**Reddit:** `search.rss` (404) · `search/.json` + incognito HTML (403) ·
third-party Reddit APIs (429/403, shutdown) · DDG `site:reddit.com` while throttled.

**News:** GDELT (429/JSON errors) · keyed news APIs · "all time" window broadening
(year-old articles inside 24 h).

**Cross-cutting:** any CAPTCHA solve/evasion · any login/cookie dependency ·
any VPN/Tor/Docker runtime dependency.

---

## 8. HARD RULES ENCODED INTO EVERY COMPONENT

1. `requires_key = None` on every channel — enforced by the audit gate
   (`API_KEY|mediacloud|serper|searxng|pullpush|twscrape|nitter|xcancel|auth_token|
   guest-token|oauth_token` must return 0 hits outside `tests/` fixtures and this file).
2. Never add a login, cookie, session ID, or guest token.
3. CAPTCHA/challenge detected → circuit-break → **never** bypass.
4. No VPN/Tor/Docker dependencies.
5. Health checks side-effect-free (static config / `--version` / localhost only).
6. Pre-hydration time filtering always (Snowflake for X; strict parse for news).
7. Per-channel isolation + per-backend semaphores everywhere.
8. Additive only — prior-generation surfaces keep working.
9. Continuity is OURS to build: the SQLite ledger records every observed result
   (first_seen/last_seen/count) so cross-retrieval state exists. No external tool
   holds a heartbeat for us.
10. Arrival order is sacred: results are emitted exactly as they complete
    filtering/hydration, never re-sorted server-side.

---

## 9. QUALITY GATES (every one must pass before any claim of completion)

```bash
make setup        # venv + pip install -e . + frontend deps
make test         # pytest — full mocked suite, zero live network
make audit        # zero-API / zero-login / zero-bypass source audit
make typecheck    # frontend: tsc --noEmit ; backend: compileall
make build        # vite build → frontend/dist (served by FastAPI)
make run          # uvicorn tweetxfind.server:app --host 0.0.0.0 --port 8000
```

- [ ] `pytest` green (all tests, no network).
- [ ] `scripts/audit_zero_api.py` exits 0 (zero forbidden patterns).
- [ ] `tsc --noEmit` clean; `vite build` succeeds.
- [ ] `python -m compileall tweetxfind` succeeds.
- [ ] `GET /api/health` returns 200 with all `requires_key: null`.
- [ ] SSE stream emits `status → result* → done` framing on a mocked run.
- [ ] No company/personnel names anywhere in the tree.
- [ ] README quickstart works from a clean clone.

---

## 10. DEFINITION OF DONE (this build)

1. Full backend package implemented per §2–§6.
2. Full frontend SPA implemented per §1.4, built and served by the backend.
3. Test suite covering every module with mocked transports.
4. Audit gate + CI workflow.
5. Docs: README, ARCHITECTURE, API, OPERATIONS, SECURITY.
6. Server boots on `0.0.0.0`, health green, SSE functional.
7. All §9 gates pass.

---

*Governing spec · TweetXFind · internal identifiers only · NDA: no organization
names anywhere in this repository.*
