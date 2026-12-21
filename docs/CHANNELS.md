# ENGN-F1 — Channel Contracts

Every channel ships with the same contract:

- `requires_key = None` (audited — `registry_audit()` must return `[]`)
- circuit breaker + per-backend semaphore
- strict IST time parsing
- severity + BM25 scoring (applied centrally by the orchestrator)
- arrival-order SSE emission
- click-through redirect (no server ingestion)

## Registry

| Name | Label | Source | Mechanism |
|---|---|---|---|
| `x` | X / Twitter | x.com | 3-stage: discovery → snowflake pre-filter → tiered hydration |
| `reddit` | Reddit | reddit.com | `site:` queries via engine router |
| `threads` | Threads | threads.net | `site:` queries via engine router |
| `ddg_news` | DDG News | duckduckgo.com | news-vertical search |
| `bbc` | BBC | bbc.com | direct RSS mount (coordinator feed cache) |
| `reuters` | Reuters | reuters.com | direct RSS mount (coordinator feed cache) |
| `aljazeera` | Al Jazeera | aljazeera.com | direct RSS mount (coordinator feed cache) |

## Adding a channel

1. Subclass `BaseChannel` in `tweetxfind/channels/`; set `requires_key = None`.
2. Implement `async def run(self, ctx: ChannelContext) -> int` — emit
   `SearchResult`s via `ctx.emit(...)`, respect `ctx.depth` and
   `ctx.window`, return the emitted count.
3. Register in `tweetxfind/channels/__init__.py` (`_build()`).
4. Add tests in `tests/test_channels.py` (mocked engines/transport only).
5. Run `make audit && make test` — both must pass.

Never add a keyed option without explicit human sign-off.

## Engine router (ddgs backends)

Backends: `yahoo`, `brave`, `mojeek`, `startpage`, `duckduckgo`, `bing`.
Each has an independent breaker key (`text:<backend>`) and semaphore.
Contract: explicit `backend=` always; sync calls wrapped in
`asyncio.to_thread`; catch `DDGSException`; empty results do NOT strike
breakers. CAPTCHA → breaker → drop (never bypass).

## Hydration tiers (X Stage 3)

1. **FxTwitter** — richest payload (text, author, engagement).
2. **X Syndication CDN** — base-36 token.
3. **oEmbed** — minimal but reliable.
4. **Snippet fallback** — search-result text.

Batches of 5, 0.25s pause between batches, 20-minute SQLite TTL cache,
no top-6 cap. Out-of-window tweets are dropped in Stage 2 (snowflake
pre-filter) before any hydration call is made.

## GDELT DOC 2.0 (`gdelt`)

- Source: `https://api.gdeltproject.org/api/v2/doc/doc`, mode `ArtList`, JSON. No key, no login.
- Coverage: news from many languages. The window is capped at three months by GDELT.
- Limits: one request every 5 seconds (`GDELT_MIN_INTERVAL_S`). At most 250 records per call (`GDELT_MAX_RECORDS`).
- Statuses: `rate_limited` (429), `refused` (401 or 403), `bad_response` (non-JSON body, which GDELT returns for a rejected query), `network`, `http_error`. Each one opens the breaker after repeated errors and never crashes the stream.
- Dates: `seendate` is UTC (`YYYYMMDDTHHMMSSZ`), converted to IST before the window filter.

## Mastodon public timelines (`mastodon`)

- Source: `GET /api/v1/timelines/tag/{tag}` on each instance in `MASTODON_INSTANCES` (default `mastodon.social`).
- Coverage: hashtag timelines only. Each query token becomes a tag, up to 3 tags (`MASTODON_MAX_TAGS`), with up to 40 statuses each (`MASTODON_LIMIT`).
- Keyless only where the instance allows unauthenticated public timelines. An instance that refuses returns `refused` and is skipped. Nothing is retried around the refusal.
- Content is HTML and is stripped to text before matching and display.

Both channels are covered by `tests/test_keyless_feeds.py`, which uses fixtures and makes no network call. The live endpoints were not reachable from the build sandbox, so live behaviour is not verified here.
