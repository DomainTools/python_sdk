# Auto-pagination

## How it works

```
api.iris_investigate("example.com", all_results=True)
         │
         ▼
  CursorPaginatedResults created (lazy, no HTTP yet)
         │
         ▼
  .data() or iteration triggered
         │
         ▼
  HTTP request: page 1
         │
         ├── all_results=False ──► return page 1 as-is (default)
         │
         └── all_results=True
                  │
                  ▼
           response has has_more_results=true?
                  │
                  ├── NO  ──► merge pages, return
                  │
                  └── YES
                       │
                       ├── pages_fetched >= max_pages (default 1000)
                       │       └── log warning, merge pages, return
                       │
                       └── HTTP request: next page (cursor/offset advanced)
                                └── loop back ──────────────────────────┘


Cursor-based (iris_investigate):       Offset-based (iris_detect_*):
  advance via response.position          advance via offset += count
  stop when has_more_results=false       stop when count < limit
  or position repeats                    or offset >= total_count
```

Auto-pagination is supported on two endpoint groups:

- **Iris Investigate**: `iris_investigate`
- **Iris Detect list methods**: `iris_detect_monitors`, `iris_detect_new_domains`,
  `iris_detect_watched_domains`, `iris_detect_ignored_domains`

All other endpoints return a single page and are unaffected.

## Default behavior

Auto-pagination is **opt-in**. By default these endpoints return the first page only,
identical to pre-v3 behavior. Pass `all_results=True` to fetch all pages automatically.

```python
from domaintools import API

api = API("user", "key")

# Default: first page only (safe, backward-compatible)
results = api.iris_detect_new_domains(monitor_id="abc123")

# Opt in to auto-pagination
results = api.iris_detect_new_domains(monitor_id="abc123", all_results=True)

for item in results:          # streams one page at a time, memory-efficient
    print(item["domain"])

# Or fetch everything into memory at once
data = results.data()         # dict with all items merged
print(data["watchlist_domains"])
```

## Choosing an access pattern

| Access pattern | Memory footprint | When to use |
|---|---|---|
| `for item in results:` | One page at a time | Most cases: flat stream of items across all pages |
| `results.iter_pages()` | One page at a time | Need page boundaries: batch writes, per-page logging |
| `async for page in results.aiter_pages():` | One page at a time | Same as above, async |
| `results.data()` | All pages accumulated | Dict access, `len(results)`, CLI output |

**`for item in results:`** gives you a flat stream of items across all pages:

```python
results = api.iris_investigate("example.com", all_results=True)
for item in results:
    print(item["domain"])   # individual domain dict, one at a time
```

**`iter_pages()`** gives you one `Results` object per page — use it when you need
to know page boundaries or process a full batch before fetching the next:

```python
results = api.iris_investigate("example.com", all_results=True)
for page in results.iter_pages():
    batch = list(page)
    print(f"processing {len(batch)} items")
    # write batch to disk, then next page is fetched
```

Both have the same memory footprint — only one page is held at a time.

**`data()`** accumulates all pages into a single merged dict. Use it when you need
dict-style access across the full result set, but be aware it holds everything in memory:

```python
data = results.data()
print(data["response"]["results"])   # all items in one list
```

> **Note on `.response()`**: `.response()` returns `data()["response"]` for a single
> page only. It is not page-aware and will not trigger pagination. Use the patterns
> above instead when paginating.

## Page-by-page access

```python
# Sync
for page in results.iter_pages():
    for item in page:          # one page's worth of items
        print(item["domain"])  # process each item; previous pages are not held in memory

# Async
async for page in results.aiter_pages():
    for item in page:
        print(item["domain"])
```

Each `page` is a plain `Results` object; it supports iteration, `page.data()`,
and all standard result methods.

## Opt-in: fetch all pages

Pass `all_results=True` to fetch every page automatically. Without it, only the first
page is returned.

```python
# All pages, streamed item by item
results = api.iris_investigate("example.com", all_results=True)
for item in results:
    process(item)

# All pages, accumulated into memory
data = api.iris_investigate("example.com", all_results=True).data()
```

Manual pagination loops work the same as before (default behavior is unchanged):

```python
# Manual pagination loop
position = None
while True:
    page = api.iris_investigate("example.com", position=position)
    response = page.data()["response"]   # load once; do not also iterate page
    for item in response.get("results", []):
        process(item)
    if not response.get("has_more_results"):
        break
    position = response["position"]
```

## Limit the number of pages

`max_pages` caps how many pages are fetched. When the cap is hit, a warning is logged
and the pages fetched so far are returned as a merged result.

```python
results = api.iris_detect_new_domains(monitor_id="abc123", all_results=True, max_pages=10)
print(results.pages_fetched)   # int: how many pages were actually fetched
```

## Observability

`results.pages_fetched` is set after the result is loaded:

```python
data = results.data()
print(f"Fetched {results.pages_fetched} page(s)")
```

## CLI

The five auto-paginating commands accept two new flags:

| Flag | Default | Description |
|---|---|---|
| `--all-results` / `--first-page-only` | `--first-page-only` | Fetch all pages or stop after page 1 |
| `--max-pages INT` | 1000 | Stop after this many pages |

```bash
# Default: first page only
domaintools iris-detect-new-domains --monitor-id abc123

# Opt in to all pages
domaintools iris-detect-new-domains --monitor-id abc123 --all-results

# All pages, capped at 5
domaintools iris-investigate --domains example.com --all-results --max-pages 5
```

## Iris Investigate specifics

Iris Investigate uses cursor-based pagination via the `position` field:

- Pages advance via `response.position` + `response.has_more_results`.
- The server caps results at 10,000 total and returns `limit_exceeded` when hit.
- The IrisQL branch (`irisql=` kwarg) is also auto-paginated; `position` is sent in
  the query string and the raw IrisQL body is re-sent on every page.
- Client-side filters (`risk_score`, `younger_than_date`, etc.) run once on the full
  merged result set, not per page.

## Iris Detect specifics

Iris Detect uses offset-based pagination:

| Method | Items key | Server default page size |
|---|---|---|
| `iris_detect_monitors` | `monitors` | 500 |
| `iris_detect_new_domains` | `watchlist_domains` | 100 |
| `iris_detect_watched_domains` | `watchlist_domains` | 100 |
| `iris_detect_ignored_domains` | `watchlist_domains` | 100 |

The SDK does not inject a `limit` on the wire; it uses whatever the server echoes
back in the response as the page size for stop math. Pass an explicit `limit` kwarg
to control the page size.

## Migration from v2

No migration needed. v3 defaults to single-page behavior, identical to v2. Pass
`all_results=True` to opt in to auto-pagination.
