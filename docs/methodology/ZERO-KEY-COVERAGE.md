# Zero-key coverage: methodology, decisions and limits

## Request
Find every public post that contains a chosen name, in a chosen region, over one
week, split into age buckets (0 to 24h, 24 to 48h, 48 to 72h, up to 7 days), with
real-time results including zero-view and zero-follower posts.

## What was found
- Full coverage of public posts requires the official X API. Keyword search
  covers the last 7 days on the standard tier. Full-archive search is pay-per-use
  or Enterprise. Pay-per-use is priced per post read (published at $0.005 per read
  from 6 February 2026). Cost grows with the number of posts read, so a full
  week of coverage for a busy keyword has no fixed ceiling.
- Scraping X is not an option in this design. The X terms of service prohibit
  scraping without written consent, and the robots.txt file disallows crawling for
  general user agents. Case law on scraping public pages (hiQ v. LinkedIn, X Corp.
  v. Bright Data) was reviewed only from secondary summaries and is not legal advice.
- No zero-key source provides complete, real-time coverage of X. Zero-key sources
  are search indexes and news or forum pages that index public pages with a delay
  and with partial coverage.

## Decision
- The user chose the zero-key path and declined the paid X API.
- Scope is limited to public, zero-key sources. No X API key, no login, no
  CAPTCHA bypass, no VPN, Tor or proxy rotation, and no scraping of X.
- Age buckets are computed from each result's published time in IST:
  0-24h, 24-48h, 48-72h, 3-7d, plus older, undated and future buckets for
  transparency. Undated results are never placed in a dated bucket.
- The search window choices are 24h, 48h, 72h, 7 days, 10 days, 30 days and any.
- Watch mode re-runs the same keyword every 2 minutes in the browser and adds only
  results whose canonical URL has not been seen in the current session.

## Limits (stated plainly)
- Coverage is partial. A result that exists on X but is not indexed by any
  zero-key source will not appear.
- Results are not real-time. Each check returns what the indexed sources expose
  at that moment, and sources are cached for about 20 minutes.
- Zero-view and zero-follower posts are only returned when a public source exposes
  them. Engagement numbers are not guaranteed.
- Search requests and results are logged locally for the operator. Results are
  cached in memory for 20 minutes.
- Sources can rate-limit or block requests. The app backs off and pauses a source
  when repeated failures occur.

## What was not done
- No benchmark of recall against the X API was run.
- No live retrieval test across all sources was recorded as a result.
- No legal review was performed.

## Re-run guidance
Use watch mode for ongoing monitoring. For a complete one-week archive of a busy
keyword, the only route that supports full coverage is the paid X API, which needs
the user's own key and budget approval.
