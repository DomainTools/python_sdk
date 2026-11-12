# Certificate API

The Certificate API provides access to DomainTools' certificate transparency data. It exposes two endpoints:

- **`certificates_search`**: search for certificates using a CertsQL query
- **`certificates_events`**: retrieve certificate discovery events by hostname, IP address, or SHA-256 fingerprint

Both methods are available three ways: directly on `CertsAPI`, on the `api.certs` sub-client, and as top-level delegates on the umbrella `API` object.

**Standalone import** (no umbrella needed, import `CertsAPI` directly):

```python
import os
from domaintools.auth.dt_auth import DTAuth
from domaintools.clients.certs import CertsAPI

auth = DTAuth(None, os.environ["DT_KEY"])  # username not required for HEADER auth
client = CertsAPI(auth)

results = client.certificates_search(query)
results = client.certificates_events(hostname="example.com")
```

**Via the umbrella `API`** (gives access to all DomainTools products at once):

```python
from domaintools import API

api = API(None, "your_api_key")

# Via the CertsAPI sub-client
results = api.certs.certificates_search(query)
results = api.certs.certificates_events(hostname="example.com")

# Via top-level delegates (equivalent)
results = api.certificates_search(query)
results = api.certificates_events(hostname="example.com")
```

---

## Authentication

The Certs API uses `X-Api-Key` header authentication. No username is required.

```python
# Standalone
from domaintools.auth.dt_auth import DTAuth
from domaintools.clients.certs import CertsAPI

client = CertsAPI(DTAuth(None, "your_api_key"))

# Umbrella
from domaintools import API

api = API(None, "your_api_key")
```

The auth mode is fixed to `HEADER` for `CertsAPI` and is not affected by `always_sign_api_key` or `header_authentication` settings on the parent `API` instance.

---

## `certificates_search`

```python
api.certs.certificates_search(
    query_string,
    select=None,
    sort=None,
    limit=None,
    cursor=None,
    **kwargs,
)
```

Searches certificates using a CertsQL query. Sends a JSON POST body to `/v1/certificates/search`.

### Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `query_string` | `str` | Yes | CertsQL expression. Must begin with `# CertsQL-1.0` as the first line. |
| `select` | `str` or `list` | No | Field names to include in the response. A string is split on `,`; a list is forwarded as-is. |
| `sort` | `str` or `list[dict]` | No | Sort specification. See below. |
| `limit` | `int` | No | Maximum number of results to return. |
| `cursor` | `str` | No | Opaque pagination cursor from a previous response. |
| `**kwargs` | any | No | Additional body parameters forwarded to the API as native JSON types. |

**`sort` format.** Pass a comma-separated string of `field` or `field:asc|desc` tokens. For example: `"validity_not_before:desc,sha256"`. A list of dicts (`[{"field": "x", "order": "asc"}]`) is forwarded unchanged. Invalid order values raise `ValueError`.

**Raises `ValueError`** if `query_string` is empty, not a string, or does not begin with `# CertsQL-1.0`.

### Response shape

```python
results["hits"]              # list of matching certificate records (same as list(results))
results["total"]["value"]    # match count (integer)
results["total"]["relation"] # "eq" (exact) or "gte" (capped at 10,000)
results["cursor"]            # opaque continuation token, or None on the last page
```

Always check `relation` before treating `total.value` as an exact count. When the result set exceeds 10,000 matches the server stops counting and returns `"gte"`.

### Pagination

Pagination is manual. Read `results["cursor"]`; if it is not `None`, pass it back as `cursor=` on the next call with the same `query_string` and `sort`. Continue until `cursor` is `None`.

```python
cursor = None
while True:
    # api.certificates_search(...) also works
    results = api.certs.certificates_search(query, cursor=cursor)
    process(results["hits"])
    cursor = results["cursor"]
    if cursor is None:
        break
```

---

## CertsQL

CertsQL is a keyword-based query language. Every query must begin with the `# CertsQL-1.0` header line on its own line, followed by one or more predicate lines.

**Syntax:** `field operator value`

CertsQL uses named operators (not `=`). The following operators are available:

| Family | Operators |
|---|---|
| Equality | `equals`, `does_not_equal` |
| Membership | `in`, `not_in` (JSON array, up to 1,000 values) |
| Presence | `exists true`, `does_not_exist true` |
| Text prefix/suffix | `begins_with`, `does_not_begin_with`, `ends_with`, `does_not_end_with` |
| Text substring | `contains`, `does_not_contain` (3–63 chars after normalization) |
| Comparison | `greater_than`, `greater_than_or_equal`, `less_than`, `less_than_or_equal` |
| Range (inclusive) | `between` (JSON array `[min, max]`) |

Notes:
- Boolean fields do not accept `in` / `not_in`.
- Hash and keyword fields do not accept text operators.
- Nested-object fields accept only `exists` / `does_not_exist`; query subfields using dotted names (e.g. `basic_constraints.is_ca`).
- `*` is a literal character, not a wildcard.

### Example queries

Find self-signed certificates:

```
# CertsQL-1.0
is_self_signed equals true
```

Find certificates issued to a specific organization:

```
# CertsQL-1.0
subject_organization equals "Example Corp"
```

Find certificates by SHA-256 fingerprint:

```
# CertsQL-1.0
sha256 equals "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
```

Find certificates expiring within a date range:

```
# CertsQL-1.0
validity_not_after between ["2025-01-01", "2025-12-31"]
```

Find certificates whose subject CN ends with a specific suffix:

```
# CertsQL-1.0
subject_common_name ends_with ".example.com"
```

### Query limits

| Limit | Maximum |
|---|---|
| Clauses in one query | 32 |
| Predicate lines in one clause | 256 |
| Predicate lines across the query | 1,024 |
| `query_string` size | 65,536 bytes |
| Values in one `in` or `not_in` array | 1,000 |

---

## `certificates_events`

```python
api.certs.certificates_events(
    sha256=None,
    hostname=None,
    ip=None,
    ctl=False,
    **kwargs,
)
```

Retrieves certificate discovery events from certificate transparency logs. Routes to one of four sub-endpoints based on the primary input.

### Routing

Exactly one of `sha256`, `hostname`, or `ip` must be provided. `ctl=True` requires `sha256` and no other primary input.

| Primary input | Sub-endpoint | Response container |
|---|---|---|
| `hostname=...` | `POST /v1/certificates/events/hostname` | `events` |
| `ip=...` | `POST /v1/certificates/events/ip` | `events` |
| `sha256=...` | `POST /v1/certificates/events/sha256` | `active_events` |
| `sha256=...`, `ctl=True` | `POST /v1/certificates/events/ctl` | `ctl_events` |

**Raises `ValueError`** if no primary input is given, more than one primary input is given, or `ctl=True` is used without `sha256`.

### Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `sha256` | `str` | Conditional | SHA-256 certificate fingerprint (64-character hex string). Required when `ctl=True`. |
| `hostname` | `str` | Conditional | Hostname to query events for. |
| `ip` | `str` | Conditional | IP address to query events for. |
| `ctl` | `bool` | No | Route to the CTL sub-endpoint. Requires `sha256`. Default `False`. |
| `**kwargs` | any | No | Additional body parameters (see below). |

### Optional kwargs per sub-endpoint

| Sub-endpoint | Optional kwargs |
|---|---|
| `hostname` | `include_subdomains`, `start_time`, `end_time`, `limit`, `cursor` |
| `ip` | `domain`, `hostname`, `start_time`, `end_time`, `limit`, `cursor` |
| `sha256` | `domain`, `hostname`, `start_time`, `end_time`, `limit`, `cursor` |
| `ctl` | `limit` only (no time window, no cursor) |

`domain` is an optional filter for the `ip` and `sha256` sub-endpoints. It is not a primary routing input, so pass it via `**kwargs`.

The server default limit is 500 (range 1–10,000). The default time window for `hostname`, `ip`, and `sha256` sub-endpoints is the last 30 days.

### Response shape

```python
results["events"]         # for hostname and ip sub-endpoints (same as list(results))
results["active_events"]  # for sha256 sub-endpoint (same as list(results))
results["ctl_events"]     # for ctl sub-endpoint (same as list(results))
```

### Pagination

Pagination is manual. Check `results.data()["pagination"]` for continuation:

```python
# api.certificates_events(...) also works
results = api.certs.certificates_events(hostname="example.com")
pagination = results.data().get("pagination", {})
has_more = pagination.get("has_more", False)
next_cursor = pagination.get("next_cursor")
```

Pass `next_cursor` back as `cursor=` in `**kwargs` on the next call (not supported for the `ctl` sub-endpoint).

---

## CLI usage

### `certificates_search`

```
domaintools certificates_search --query-string "# CertsQL-1.0\nfield operator value" [options]
```

| Flag | Description |
|---|---|
| `-q`, `--query-string` | CertsQL query string (required) |
| `--select` | Comma-separated field names to include |
| `--sort` | Sort fields, e.g. `validity_not_before:desc,sha256` |
| `--limit` | Maximum number of results (1–500) |
| `--cursor` | Pagination cursor from a previous response |

Shell quoting: the `# CertsQL-1.0` header must be followed by a real newline. Use `$'...'` quoting or pass a literal `\n` (the CLI normalizes a leading `\n` automatically):

```sh
# $'...' quoting is recommended here because the shell interprets \n as a real newline
domaintools certificates_search --query-string $'# CertsQL-1.0\nsubject_organization equals "Example Corp"'

# Literal \n also works because the CLI converts it to a real newline before sending
domaintools certificates_search --query-string "# CertsQL-1.0\nsubject_organization equals \"Example Corp\""
```

Extra arguments are passed through to the SDK as kwargs:

```sh
domaintools certificates_search --query-string $'# CertsQL-1.0\nsha256 exists true' --limit 10
```

### `certificates_events`

Route by hostname:

```sh
domaintools certificates_events --hostname example.com
```

Route by IP address:

```sh
domaintools certificates_events --ip 93.184.216.34
```

Route by SHA-256 fingerprint:

```sh
domaintools certificates_events --sha256 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Colons are stripped from the SHA-256 value automatically (`aa:bb:cc:...` becomes `aabbcc...`).

Route to CTL sub-endpoint:

```sh
domaintools certificates_events --sha256 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 --ctl
```

Extra arguments (domain filter, time window, pagination) are passed through:

```sh
domaintools certificates_events --hostname example.com --start-time 2025-01-01 --end-time 2025-06-30
domaintools certificates_events --ip 93.184.216.34 --domain example.com --limit 100 --cursor <token>
```

---

## What is not yet available

`certificates_schema` returns the full field catalog for the Certificate API. It is not included in this release because the endpoint spec is not yet finalized. It will ship when the Certs API reaches general availability.
