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

> **Breaking changes (IDEV-2732):** The Certificates API has been updated. Existing queries may need changes:
> - **Sort validation is now enforced.** Sorting on an unsupported field raises `BadRequestException` (code `invalid_sort_field`). See the [Sorting](#sorting) section for the list of sortable fields.
> - **`ip_range` subfields lose equality operators.** `name_constraints.permitted_ip_ranges` and `name_constraints.excluded_ip_ranges` no longer accept `equals`, `does_not_equal`, `in`, or `not_in`. Use `contains_ip` or `overlaps_range` instead.
> - **At least one non-negated predicate is required.** A query composed entirely of negated predicates is rejected with code `expansive_query`. Add a positive predicate (for example `exists true`) alongside any negated one.
> - **One predicate per line is required.** Two predicates on the same line are rejected with code `ored_inner_clause`. Previously they were silently OR'd.
> - **DN exact matching.** `issuer_dn`, `subject_dn`, and `san_directory` now require exact RFC 4514 format (attribute types canonicalized to lowercase short names, attributes in canonical order). Result sets for these fields may shrink or change.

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
| Relative date | `within` |
| OID arc prefix | `arc_begins_with` |
| IP range | `contains_ip`, `overlaps_range` |
| Array element | `matches_element`, `does_not_match_element` |

**New operators (IDEV-2732):**

| Family | Operator | Fields | Operand | Example |
|---|---|---|---|---|
| Relative date | `within` | `validity_not_before`, `validity_not_after`, `signed_certificate_timestamp.timestamp` | `"the last N UNIT"` or `"the next N UNIT"` (units: `seconds`/`minutes`/`hours`/`days`/`weeks`/`months`/`years`, case-insensitive, singular or plural) | `validity_not_after within "the next 30 days"` |
| OID arc | `arc_begins_with` | `extension_oids`, `certificate_policy.policy_oid` | Dotted-decimal OID prefix without leading zeros | `certificate_policy.policy_oid arc_begins_with "2.23.140"` |
| IP range | `contains_ip` | `name_constraints.permitted_ip_ranges`, `name_constraints.excluded_ip_ranges` | One IP address (IPv4 or IPv6), without a prefix length | `name_constraints.permitted_ip_ranges contains_ip "10.1.2.3"` |
| IP range | `overlaps_range` | Same | One range in CIDR notation | `name_constraints.permitted_ip_ranges overlaps_range "10.0.0.0/8"` |
| Array element | `matches_element` | Multi-value fields: `san_dns`, `san_ip_v4`, `san_ip_v6`, `san_uri`, `san_upn`, `san_permanent_identifier`, `san_smtp_utf8_mailbox`, `san_xmpp_jid`, `subject_email_address`; nested-object arrays: `certificate_policy`, `signed_certificate_timestamp` | A block of AND-joined inner predicates | See examples below |
| Array element | `does_not_match_element` | Same | Same | Negated; pair with a non-negated predicate |

`matches_element` with a simple array field (use `value` as the inner field name):

```
# CertsQL-1.0
san_dns matches_element (
value begins_with "www."
AND
value ends_with ".example.com"
)
```

`matches_element` with a nested-object array (use subfield names):

```
# CertsQL-1.0
certificate_policy matches_element (
policy_oid equals "2.23.140.1.2.1"
AND
cps_uris ends_with "/cps.pdf"
)
```

Notes:
- Boolean fields do not accept `in` / `not_in`.
- Hash and keyword fields do not accept text operators.
- Nested-object fields accept only `exists` / `does_not_exist` (and `matches_element` / `does_not_match_element` for `certificate_policy` and `signed_certificate_timestamp`); query subfields using dotted names (e.g. `basic_constraints.is_ca`).
- `*` is a literal character, not a wildcard.
- `AND` is case-insensitive (`and`, `AND`, `And` all accepted). Enum values are normalized to lowercase; always pass lowercase enum strings.

### New fields (IDEV-2732)

**`ja4x`**: keyword type (byte-for-byte match, no normalization). Value is three 12-character hexadecimal hashes joined by underscores (e.g. `"000000000000_000000000000_000000000000"`). Accepts `equals`, `does_not_equal`, `in`, `not_in`, `exists`, `does_not_exist`.

**Part fields**: use dot notation (`field_name.part`) and accept only `equals` and `does_not_equal`:

| Part | Fields | Operand |
|---|---|---|
| `local_part` | `subject_email_address`, `san_upn`, `san_smtp_utf8_mailbox`, `name_constraints.permitted_email`, `name_constraints.excluded_email` | Local part only, without `@`; NFC-normalized, case-insensitive |
| `domain` | Same email fields | Domain name; lowercase IDNA A-label, no trailing dot |
| `scheme` | `san_uri` only | Bare scheme (e.g. `https` or `ldap`), without colon or path; lowercased |
| `host` | `san_uri`, `certificate_policy.cps_uris`, `name_constraints.permitted_uri`, `name_constraints.excluded_uri` | Bare hostname; lowercase IDNA A-label, no trailing dot |

Example: `subject_email_address.domain equals "example.com"`

### Sorting

Pass a sort specification via the `sort` parameter. Sortable fields:

`sha256`, `validity_not_before`, `validity_not_after`, `validity_duration_days`, `public_key_bits`, `issuer_common_name`, `subject_common_name`, `issuer_organization`, `subject_organization`, `issuer_locality`, `subject_locality`, `issuer_state_or_province`, `subject_state_or_province`

Sorting on any other field raises `BadRequestException` (code `invalid_sort_field`; the error message lists the sortable fields). Use `certificates_search_schema()` for the authoritative list.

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

Find certificates expiring within the next 30 days:

```
# CertsQL-1.0
validity_not_after within "the next 30 days"
```

Find certificates whose SAN DNS names all begin with `www.` and end with `.example.com`:

```
# CertsQL-1.0
san_dns matches_element (
value begins_with "www."
AND
value ends_with ".example.com"
)
```

Find certificates whose subject email address domain is `example.com`:

```
# CertsQL-1.0
subject_email_address.domain equals "example.com"
```

Find certificates by JA4X fingerprint:

```
# CertsQL-1.0
ja4x equals "000000000000_000000000000_000000000000"
```

Find IP ranges that contain a specific IP (negation paired with a positive predicate):

```
# CertsQL-1.0
name_constraints.permitted_ip_ranges contains_ip "10.1.2.3"
AND
is_self_signed does_not_equal true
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

## `certificates_search_schema`

```python
api.certs.certificates_search_schema()
```

Returns the field schema for the certificates search endpoint. Routes to `GET /v1/certificates/search/schema`. Use this to discover the current list of sortable fields and supported operators without hard-coding them.

```python
schema = api.certs.certificates_search_schema()
print(schema.data())
```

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

Shell quoting: the `# CertsQL-1.0` header must be followed by a real newline. Use `$'...'` quoting or pass literal `\n` sequences (the CLI converts all literal `\n` occurrences to real newlines when the query starts with the header and contains no real newlines):

```sh
# $'...' quoting (shell interprets \n as a real newline directly)
domaintools certificates_search --query-string $'# CertsQL-1.0\nsubject_organization equals "Example Corp"'

# Literal \n also works — CLI converts all occurrences before sending
domaintools certificates_search --query-string "# CertsQL-1.0\nsubject_organization equals \"Example Corp\""

# Multi-line query with AND — all literal \n are converted
domaintools certificates_search --query-string "# CertsQL-1.0\nsubject_organization equals \"Example Corp\"\nAND\nvalidity_not_after within \"the next 30 days\""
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