# Rate Limiting

The SDK has built-in client-side rate limiting that paces requests to stay within
your provisioned API limits. It is **on by default** and configurable.

---

## rate_limit=True (default)

```
API(username, key)   ← rate_limit=True by default
       │
       ▼
  First call for any product
       │
       ▼
  rate_limit enabled on this client?
       │
       NO (rate_limit=False) ──► skip pacing and retries entirely
       │                         FeedsAPI is constructed with rate_limit=False by the
       │                         API umbrella, so feeds always land here unless you
       │                         construct FeedsAPI directly with rate_limit=True.
       YES
       │
       ▼
  limits_set? ──YES──► skip /v1/account fetch
       │
       NO
       │
       ▼
  GET /v1/account
       │
       ├── Success ──► store interval per product:
       │               interval = max(60/per_min, 3600/per_hour) / headroom (default 0.95)
       │
       └── Failure (ServiceException / network error)
               │
               ├── strict_rate_limit=False (default) ──► log WARNING, disable pacing, retries still active
               └── strict_rate_limit=True             ──► raise RateLimitConfigurationError
       │
       ▼
  _wait_time()
       │
       ├── product not in limits (unlimited tier) ──► return 0, no sleep
       │
       ├── first call for this product ──► return 0, record last_scheduled = now
       │
       └── subsequent calls
               │
               ├── now >= safe_after ──► return 0, update last_scheduled = now
               └── now <  safe_after ──► return (safe_after - now).total_seconds()
                                         sleep that duration
                                         update last_scheduled = safe_after
       │
       ▼
  HTTP request
       │
       ├── 200 ──► return response
       │
       └── 503
               │
               ├── product == "account-information" ──► return response (no retry)
               ├── product is an RTTF feed           ──► return response (no retry)
               ├── attempt >= max_retries            ──► return response → setStatus raises ServiceUnavailableException
               │
               └── attempt < max_retries
                       │
                       ├── read Retry-After header → float(seconds), capped at 300s
                       │   fallback: retry_delay (default 60s), also capped at 300s
                       ├── log WARNING
                       ├── penalize(product, delay) → push next slot by delay seconds
                       ├── sleep(delay)
                       └── attempt += 1, retry loop
```

### Headroom explained

If your account is provisioned at **60 req/min**, the SDK without headroom spaces
requests at exactly 1.0s apart. In theory that's fine; in practice, network latency
jitter means two requests can arrive at the server slightly closer together than 1.0s,
pushing you just over the limit and triggering a 503.

`rate_limit_headroom=0.95` (default) targets 95% of your provisioned rate instead:

```
interval = (60s / 60 req) / 0.95  →  1.052s between requests  (~57 req/min)
```

That 5% gap absorbs jitter and keeps you safely under the server's window.

```
headroom=1.0  →  1.000s apart  →  60 req/min  (exact, risky)
headroom=0.95 →  1.052s apart  →  ~57 req/min (default, safe)
headroom=0.5  →  2.000s apart  →  30 req/min  (very conservative)
```

Pass `rate_limit_headroom=1.0` to restore the old exact behaviour.

### Key defaults

| Kwarg | Default | Meaning |
|---|---|---|
| `rate_limit` | `True` | Enable pacing and 503 retries |
| `rate_limit_headroom` | `0.95` | Target 95% of provisioned rate; `1.0` = exact |
| `max_retries` | `1` | Retries per request on 503 |
| `retry_delay` | `60.0` | Seconds before retry when no `Retry-After` header |
| `strict_rate_limit` | `False` | Raise on account-fetch failure instead of warning |
| `max_wait` | `None` | Max seconds the SDK will sleep before a request; raises `RateLimitWaitTooLongError` if exceeded |

### Opt-out examples

```python
# Restore exact pacing (100% of provisioned rate)
api = API(username, key, rate_limit_headroom=1.0)

# Disable retries
api = API(username, key, max_retries=0)

# Raise if /v1/account is unreachable
api = API(username, key, strict_rate_limit=True)

# Raise immediately on 503 and slow down manually with a longer retry window
api = API(username, key, max_retries=3, retry_delay=120.0)

# Raise RateLimitWaitTooLongError instead of sleeping more than 30 seconds
api = API(username, key, max_wait=30.0)
```

---

## rate_limit=False

```
API(username, key, rate_limit=False)
       │
       ▼
  _wait_time() ──► always returns 0 (no sleep, no /v1/account fetch)
       │
       ▼
  HTTP request
       │
       ├── 200 ──► return response
       └── 503 ──► return response immediately (no retry)
                   setStatus raises ServiceUnavailableException
```

No `/v1/account` pre-fetch. No pacing. No 503 retries. Every 503 raises
`ServiceUnavailableException` immediately. This is the CLI default.

---

## RTTF feeds (opt-in pacing)

RTTF feeds (`nod`, `nad`, `noh`, `domainrdap`, `domaindiscovery`, `domainrisk`,
`domainhotlist`, `iphotlist`, `iprisk`) are provisioned with per-minute and
per-hour limits in the `/v1/account` response. Limits vary by account tier. The
table below shows example values only:

| Feed product id | per_minute_limit | per_hour_limit |
|---|---|---|
| `newly-observed-domains-feed-(api)` | 2–20 | 120 |
| `newly-active-domains-feed-(api)` | 2–20 | 120 |
| `newly-observed-hosts-feed-(api)` | 2–20 | 120 |
| `real-time-domain-discovery-feed-(api)` | 2–120 | 120 |
| `real-time-domain-hotlist-(api)` | 2–120 | 120 |
| `real-time-domain-risk-(api)` | 2–120 | 120 |
| `ip-hotlist-feed-(api)` | 2 | 120 |
| `ip-risk-feed-(api)` | 2 | 120 |

By default the `API` umbrella constructs `FeedsAPI` with `rate_limit=False` (`api.py:123`),
so no pacing is applied when going through `api.feeds`. To opt in, construct `FeedsAPI`
directly:

```python
from domaintools import FeedsAPI
from domaintools.auth.dt_auth import DTAuth

auth = DTAuth(None, key)
feeds = FeedsAPI(auth, rate_limit=True)

for line in feeds.nod(after=-60):
    print(line)
```

With `rate_limit=True` the SDK fetches `/v1/account` on the first call, populates the
per-feed intervals, and sleeps before each stream reconnection to stay within the
provisioned per-minute limit. The same `headroom`, `max_retries`, and `retry_delay`
kwargs apply.

