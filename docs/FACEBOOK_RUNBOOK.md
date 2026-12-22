# ENGN-F1 Facebook channel: runbook

Status: the code is in `tweetxfind/facebook_pages.py` and is tested. It is NOT in the product search yet.
The product's default channels stay zero-key until the owner decides to amend that rule (see the full report).
This runbook is for running the Facebook Page channel directly, on your own machine, once Meta has approved the app.

Source documents used: Meta Pages API (search pages), Page Public Content Access reference, Page Public Metadata
Access reference, Content Library docs, and the third party summaries listed in the full report, Appendix C.

## 1. What must be true before a search returns posts

| Requirement | Where it is set | How to check |
|---|---|---|
| Meta developer app exists | developers.facebook.com, App Dashboard | App appears in the dashboard |
| Business Verification approved | Meta Business settings | Verification status shows approved |
| Page Public Content Access approved | App Dashboard, Feature / App Review | Feature shows approved, not pending |
| System user token exists | Business settings, System users | Token works on `/me` |
| Token set on your machine only | Environment variable, this session only | `echo` the length, never the value |

If PPCA is not approved, a live app sees only Pages whose admin also has a role on the app. Searches then
return `not_approved` or no posts. That is expected, not a code fault.

## 2. Set the token for one Command Prompt session (Windows)

Do not save the token in a file, the repository, or a screenshot.

```
set FACEBOOK_ACCESS_TOKEN=PASTE_YOUR_TOKEN_HERE
set FACEBOOK_GRAPH_VERSION=v27.0
```

The token lives only in that window. Close the window to remove it.

## 3. Run one search from the project folder

```
py -c "from tweetxfind.facebook_pages import search_pages; r = search_pages('fixture', window='7d'); print(r.status, r.detail, r.graph_version); [print(p['created_at'], p['page_name'], p['url']) for p in r.posts]"
```

Replace `fixture` with your query. Use one or two words.

## 4. Read the status

| Status | Meaning | What to do |
|---|---|---|
| `not_configured` | `FACEBOOK_ACCESS_TOKEN` is not set in this window | Run the `set` line in section 2 |
| `not_approved` | Meta returned a permission error (codes 10, 200, 299) | Check PPCA and App Review status |
| `token_invalid` | Code 190: expired or revoked token | Create a new system user token |
| `rate_limited` | Codes 4, 17, 32, 613, 80001, or HTTP 429 | Wait. Do not retry in a loop |
| `error` | Any other Graph error, or a network failure | Read the detail; paste it back |
| `empty` | Call worked, no matching posts in the window | Widen the window or change the query |
| `ok` | Posts found | Check the URLs in the output |

The result also prints `graph_version`. It should match the version you set in section 2.

## 5. Rules for running it

- Run searches by hand. Do not put the channel in a loop.
- Stop on `rate_limited`. Do not add retries, proxies, or other routes.
- Clear the token after use (close the window).

## 6. Tests (no token, no network)

```
py -m pytest tests/test_facebook_pages.py -q
```

Expected: all tests pass.

## 7. If you want the channel in the product UI

That is a separate, owner-level decision. It changes the zero-key rule. The code change is small, but do not
make it until the owner has written the decision down (full report, Part 8.1).
