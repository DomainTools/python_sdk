# Release Notes - v3.0.0

This is a major release that introduces a new modular client architecture, the Certs API,
and a range of bug fixes and improvements across the SDK.

- **Release date:** TBD
- **Gitlab Repo:** https://gitlab.com/domaintools/application/integrations/python_sdk_v3
- **Bugbash Ticket:** https://domaintools.atlassian.net/browse/IDEV-2656

---

## What's New?

- **[[IDEV-2682](https://domaintools.atlassian.net/browse/IDEV-2682)]** New modular client architecture - the monolithic `API` class has been refactored into dedicated product clients (`DomainsAPI`, `IrisAPI`, `FeedsAPI`, `DetectAPI`, `AccountsAPI`, `IpsAPI`, `CertsAPI`) backed by a shared `BaseClient`. Auth is now handled by a standalone `DTAuth` module. Product clients can be imported and used directly without the `API` umbrella. Namespaced access is supported alongside the existing flat API:

```python
api.domains.whois('domaintools.com')
api.feeds.nod(after=-60)
api.iris.iris_investigate(domain='domaintools.com')
```

- **[[IDEV-2698](https://domaintools.atlassian.net/browse/IDEV-2698) / [IDEV-2699](https://domaintools.atlassian.net/browse/IDEV-2699) / [IDEV-2700](https://domaintools.atlassian.net/browse/IDEV-2700) / [IDEV-2701](https://domaintools.atlassian.net/browse/IDEV-2701)]** Certs API integration - four new endpoints for searching and retrieving certificate transparency data, available via `api.certs` or as top-level delegates on the `API` class:
  - `certificates_search` - search using a CertsQL query with field selection, sorting, and cursor-based pagination.
  - `certificates_events` - retrieve events by hostname, IP, or SHA-256 fingerprint; optional CTL sub-endpoint.
  - `certificates_search_schema` - return the field schema for the search endpoint (`GET /v1/certificates/search/schema`).
  - `certificates_events_schema` - return the field schema for the events endpoint (`GET /v1/certificates/events/schema`).
  - All four use `X-Api-Key` header authentication, independent of `always_sign_api_key`.

---

## What's been updated?

- **[[IDEV-2682](https://domaintools.atlassian.net/browse/IDEV-2682)]** RTTF feeds (`FeedsAPI`) default to `rate_limit=False` — no pacing is applied by default. Pass `rate_limit=True` when constructing `FeedsAPI` directly to opt into per-feed throttling based on `/v1/account` limits.
- **[[IDEV-2682](https://domaintools.atlassian.net/browse/IDEV-2682)]** `api.iris()` is deprecated in favour of `api.iris.iris_investigate()`. The old form still works but emits a deprecation warning.
- **[[IDEV-2682](https://domaintools.atlassian.net/browse/IDEV-2682)]** `docs/v3-migration.md` added - step-by-step guide for upgrading from v2 to v3, covering the new client structure, namespaced access, and auth changes.
- **[[IDEV-2656](https://domaintools.atlassian.net/browse/IDEV-2656)]** Default auth mode changed to `HEADER` (`X-Api-Key`) for all product clients (`DomainsAPI`, `IrisAPI`, `DetectAPI`, `IpsAPI`, `AccountsAPI`). Previously these defaulted to HMAC. Pass `auth_mode=AuthMode.HMAC` to opt back in to signed requests.
- **[[IDEV-2656](https://domaintools.atlassian.net/browse/IDEV-2656)]** `FeedsAPI.realtime_domain_risk()` renamed to `domain_risk()`. The old name is kept as a deprecated alias that emits a `DeprecationWarning` and will be removed in the next major version.
- **[[IDEV-2698](https://domaintools.atlassian.net/browse/IDEV-2698) / [IDEV-2699](https://domaintools.atlassian.net/browse/IDEV-2699) / [IDEV-2700](https://domaintools.atlassian.net/browse/IDEV-2700) / [IDEV-2701](https://domaintools.atlassian.net/browse/IDEV-2701)]** `base_results.py` - `_make_request()` extended with `json_body` support, enabling POST endpoints to send a JSON request body instead of query parameters.
- **[[IDEV-2698](https://domaintools.atlassian.net/browse/IDEV-2698) / [IDEV-2699](https://domaintools.atlassian.net/browse/IDEV-2699) / [IDEV-2700](https://domaintools.atlassian.net/browse/IDEV-2700) / [IDEV-2701](https://domaintools.atlassian.net/browse/IDEV-2701)]** `docs/api-endpoint-mapping.md` updated to include all new endpoints and the new client structure.

---

## What's been fixed?

- **[[IDEV-2685](https://domaintools.atlassian.net/browse/IDEV-2685)]** Rate-limiting robustness — complete overhaul of client-side pacing and 503 handling:
  - `RateLimiter.acquire()` now owns the pacing logic; `_wait_time()` delegates to it, making rate limiting consistent across sync and async paths.
  - `_rate_limit()` is now idempotent — skips the `/v1/account` fetch if limits are already loaded.
  - 503 retry loop added: retries up to `max_retries` times (default 1), sleeping `retry_delay` seconds (default 60s) or the `Retry-After` header value (capped at 300s). `account-information` is excluded from retries.
  - Graceful degradation: failed `/v1/account` fetch logs a `WARNING` and disables pacing instead of crashing. `strict_rate_limit=True` restores raise-on-failure.
  - `rate_limit_headroom=0.95` (default) targets 95% of the provisioned rate to absorb jitter.
  - `penalize()` pushes the next request slot forward after a 503 so the retry itself is also paced.
  - New constructor kwargs: `max_retries`, `retry_delay`, `strict_rate_limit`, `rate_limit_headroom`.
  - `FeedsAPI` defaults to `rate_limit=False`; opt in with `FeedsAPI(auth, rate_limit=True)` to apply the same pacing to streaming feeds.

- **[[IDEV-2682](https://domaintools.atlassian.net/browse/IDEV-2682)]** XML/HTML result support - `response()` now short-circuits for raw formats; `UnsupportedFormatOperation` is raised on dict/list access for non-JSON responses; `check_limit_exceeded()` no longer false-positives on HTML bodies.
- **[[IDEV-2682](https://domaintools.atlassian.net/browse/IDEV-2682)]** Rate-limit interval calculation - `float()` coercion applied before the zero-check, fixing a `ZeroDivisionError` when the API returns `"0"` string values for per-minute/per-hour limits.
- **[[IDEV-2682](https://domaintools.atlassian.net/browse/IDEV-2682)]** Rate-limit zero/null fallback - null or zero limits are now treated as unlimited and no longer cause a crash.
- **[[IDEV-2682](https://domaintools.atlassian.net/browse/IDEV-2682)]** Auth setter propagation - `always_sign_api_key` and `header_authentication` setters now correctly propagate to all product clients.
- **[[IDEV-2682](https://domaintools.atlassian.net/browse/IDEV-2682)]** `iris_enrich` - fixed a crash when `data_updated_after` was passed with no results.
- **[[IDEV-2656](https://domaintools.atlassian.net/browse/IDEV-2656)]** `FeedsResults.__iter__` - fixed `AttributeError: 'generator' object has no attribute 'items'` when iterating directly over a feed result (`for line in feeds.nod(...)`). Direct iteration now streams NDJSON lines as expected.
- **[[IDEV-2656](https://domaintools.atlassian.net/browse/IDEV-2656)]** `DTAuth` HMAC error message - improved to guide users: when `username=None` and HMAC auth is attempted, the error now tells you to either provide a username or pass `auth_mode=AuthMode.HEADER` to the client constructor.

---

## How to test?

### Prerequisites

- Valid DomainTools API credentials
- Certs API access required for Certs tests
- Python >= 3.9
- `domaintools_api==3.0.0` installed

---

### 1. Direct client import - Iris

Verify that `IrisAPI` can be imported and used standalone without the `API` umbrella.

**HMAC auth (default — requires username):**

```python
from domaintools import IrisAPI
from domaintools.auth.dt_auth import DTAuth

auth = DTAuth(USERNAME, KEY)
iris = IrisAPI(auth)
result = iris.iris_investigate(domain='domaintools.com')
print(result['results_count'])
```

**Header auth (no username required — equivalent to v2 `header_authentication=True`):**

```python
from domaintools import IrisAPI
from domaintools.auth.dt_auth import AuthMode, DTAuth

auth = DTAuth(None, KEY)
iris = IrisAPI(auth, auth_mode=AuthMode.HEADER)
result = iris.iris_investigate(domain='domaintools.com')
print(result['results_count'])
```

Expected:
- `IrisAPI` instantiates without requiring the full `API` class.
- Both auth modes return `iris_investigate` results normally.
- Passing `username=None` without `auth_mode=AuthMode.HEADER` raises `ValueError: username is required for HMAC authentication`.

---

### 2. Direct client import - Feeds

Verify that `FeedsAPI` can be imported and used standalone.

```python
from domaintools import FeedsAPI
from domaintools.auth.dt_auth import DTAuth

auth = DTAuth(None, KEY)
feeds = FeedsAPI(auth)
for line in feeds.nod(after=-60):
    print(line)
```

Expected:
- `FeedsAPI` instantiates with `username=None` (not required for feeds).
- Iterating directly over the result (`for line in feeds.nod(...)`) streams NDJSON lines successfully.
- Each `line` is a raw NDJSON string.

---

### 3. Namespaced access via API umbrella

Verify that namespaced and flat top-level access return identical results.

```python
from domaintools import API

api = API(USERNAME, KEY)

# Namespaced
result = api.iris.iris_investigate(domain='domaintools.com')
print(result['results_count'])

# Flat (backwards-compatible)
result = api.iris_investigate(domain='domaintools.com')
print(result['results_count'])
```

Expected:
- Both forms return identical results.
- No deprecation warning for `iris_investigate`.

---

### 4. certificates_search - basic CertsQL query

Verify that `certificates_search` accepts a CertsQL query and returns paginated results.

```python
from domaintools import API

api = API(None, KEY)
results = api.certs.certificates_search(
    "# CertsQL-1.0\nsubject_organization equals \"DomainTools\""
)
print(results["total"])
for cert in results:
    print(cert.get("sha256"))
```

Expected:
- Returns an object with `hits`, `total`, and `cursor` keys.
- `results["total"]["relation"]` is `"eq"` when exact, or `"gte"` when result set exceeds 10,000.
- Iterating over `results` yields individual certificate record dicts.
- `results["cursor"]` is `None` on the last page, or an opaque string for the next call.

---

### 5. certificates_events - by hostname

Verify that certificate events are retrieved for a given hostname.

```python
from domaintools import API

api = API(None, KEY)
results = api.certs.certificates_events(hostname="domaintools.com")
print(results.data())
```

Expected:
- Routes to `POST /v1/certificates/events/hostname`.
- `results["events"]` contains certificate event records.
- Response contains a `pagination` key with `has_more` and `next_cursor` fields.

---

### 6. certificates_events - CTL sub-endpoint

Verify routing to the CTL sub-endpoint when `ctl=True` is passed with a SHA-256 fingerprint.

```python
from domaintools import API

api = API(None, KEY)
results = api.certs.certificates_events(
    sha256="<known_sha256_fingerprint>",
    ctl=True
)
print(results.data())
```

Expected:
- Routes to `POST /v1/certificates/events/ctl`.
- `results["ctl_events"]` contains CTL event records.

---

### 7. certificates_events - multiple primary inputs (priority routing)

Verify that passing more than one of `hostname`, `ip`, or `sha256` routes to the highest-priority sub-endpoint and includes the remaining values as body filters.

```python
from domaintools import API

api = API(None, KEY)
results = api.certs.certificates_events(hostname="domaintools.com", ip="1.2.3.4")
print(results.data())
```

Expected:
- Routes to `POST /v1/certificates/events/ip` (`ip` has highest priority).
- Both `ip` and `hostname` are included in the request body.
- No `ValueError` is raised.

---

### 8. certificates_search_schema

Verify that the search schema endpoint returns field definitions.

```python
from domaintools import API

api = API(None, KEY)
result = api.certs.certificates_search_schema()
print(result.data())
```

Expected:
- Routes to `GET /v1/certificates/search/schema`.
- Returns a JSON schema describing the available search fields.

---

### 9. Validation errors

Verify that client-side validation raises `ValueError` before any HTTP request is made.

```python
from domaintools import API

api = API(None, KEY)

# Missing CertsQL header
api.certs.certificates_search("subject_organization equals \"DomainTools\"")
# ValueError: query_string must begin with the '# CertsQL-1.0' header line

# ctl=True without sha256
api.certs.certificates_events(hostname="domaintools.com", ctl=True)
# ValueError: ctl=True requires sha256

# No primary input
api.certs.certificates_events()
# ValueError: Exactly one of sha256, hostname, or ip must be provided
```

Expected:
- Each call raises `ValueError` with the message shown above.
- No HTTP request is made in any of these cases.
- Passing multiple primary inputs (e.g. `hostname` + `ip`) does **not** raise `ValueError` — the highest-priority input (`ip > sha256 > hostname`) is used as the sub-endpoint, and the rest are included as body filters.

---

### 10. CLI usage

Verify that the certs commands are available and produce JSON output.

```sh
domaintools certificates_search --query-string $'# CertsQL-1.0\nsubject_organization equals "DomainTools"'

domaintools certificates_events --hostname domaintools.com
domaintools certificates_events --ip 1.2.3.4
domaintools certificates_events --sha256 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
domaintools certificates_events --sha256 <fingerprint> --ctl
```

Expected:
- Each command produces JSON output.
- CLI flags use kebab-case (`--query-string`, `--sha256`, `--ctl`).
- Missing required inputs print a usage error; validation errors print the `ValueError` message.
