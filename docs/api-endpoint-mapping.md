# API Endpoint Mapping

Quick-reference table: Python method - HTTP method - URL path - result class - v3 client namespace.

For RTTF feeds, the URL switches between `v1/feed/<slug>/` (streaming) and `v1/download/<slug>/` (batch) based on the `endpoint` kwarg (default `feed`).

## Standard API - DomainsAPI (`api.domains`)

| Method | HTTP | URL | Result class | Client |
|---|---|---|---|---|
| `brand_monitor(query)` | GET | `/v1/mark-alert` | `Results` | `DomainsAPI` |
| `domain_profile(query)` | GET | `/v1/{query}` | `Results` | `DomainsAPI` |
| `domain_history(query)` | GET | `/v1/domain-history` | `Results` | `DomainsAPI` |
| `domain_search(query)` | GET | `/v2/domain-search` | `Results` | `DomainsAPI` |
| `hosting_history(query)` | GET | `/v1/{query}/hosting-history` | `GroupedIterable` | `DomainsAPI` |
| `name_server_monitor(query)` | GET | `/v1/name-server-monitor` | `Results` | `DomainsAPI` |
| `parsed_whois(query)` | GET | `/v1/{query}/whois/parsed` | `ParsedWhois` | `DomainsAPI` |
| `parsed_domain_rdap(query)` | GET | `/v1/{query}/rdap/parsed/` | `ParsedDomainRdap` | `DomainsAPI` |
| `registrant_monitor(query)` | GET | `/v1/registrant-alert` | `Results` | `DomainsAPI` |
| `reputation(query)` | GET | `/v1/reputation` | `Reputation` | `DomainsAPI` |
| `reverse_ip(domain)` | GET | `/v1/{domain}/reverse-ip` | `Results` | `DomainsAPI` |
| `reverse_name_server(query)` | GET | `/v1/{query}/name-server-domains` | `Results` | `DomainsAPI` |
| `reverse_whois(query)` | GET | `/v1/reverse-whois` | `Results` | `DomainsAPI` |
| `risk(domain)` | GET | `/v1/risk` | `Reputation` | `DomainsAPI` |
| `risk_evidence(domain)` | GET | `/v1/risk/evidence/` | `Results` | `DomainsAPI` |
| `whois(query)` | GET | `/v1/{query}/whois` | `Results` | `DomainsAPI` |
| `whois_history(query)` | GET | `/v1/{query}/whois/history` | `Results` | `DomainsAPI` |

## IP Endpoints - IpsAPI (`api.ips`)

| Method | HTTP | URL | Result class | Client |
|---|---|---|---|---|
| `host_domains(ip)` | GET | `/v1/{ip}/host-domains` | `Results` | `IpsAPI` |
| `ip_monitor(query)` | GET | `/v1/ip-monitor` | `Results` | `IpsAPI` |
| `ip_registrant_monitor(query)` | GET | `/v1/ip-registrant-monitor` | `Results` | `IpsAPI` |
| `reverse_ip_whois(query\|ip)` | GET | `/v1/reverse-ip-whois` | `Results` | `IpsAPI` |

## Accounts - AccountsAPI (`api.accounts`)

| Method | HTTP | URL | Result class | Client |
|---|---|---|---|---|
| `account_information()` | GET | `/v1/account` | `Results` | `AccountsAPI` |
| `available_api_calls()` | - | *(derived from account_information)* | `list` | `AccountsAPI` |

## Iris - IrisAPI (`api.iris`)

| Method | HTTP | URL | Result class | Client |
|---|---|---|---|---|
| `iris_enrich(*domains)` | POST | `/v1/iris-enrich/` | `Results` | `IrisAPI` |
| `iris_enrich_cli(domains)` | POST | `/v1/iris-enrich/` | `Results` | `IrisAPI` |
| `iris_investigate(..., all_results=False)` | POST | `/v1/iris-investigate/` | `CursorPaginatedResults` | `IrisAPI` |

> `iris_investigate` always uses POST. With `irisql`, the raw IrisQL string is the POST body and pagination params go in the query string; otherwise form-encoded body. Pass `all_results=True` to auto-paginate across all pages.

## Iris Detect - DetectAPI (`api.detect`)

| Method | HTTP | URL | Result class | Client |
|---|---|---|---|---|
| `iris_detect_monitors(all_results=False)` | GET | `/v1/iris-detect/monitors/` | `OffsetPaginatedResults` | `DetectAPI` |
| `iris_detect_new_domains(all_results=False)` | GET | `/v1/iris-detect/domains/new/` | `OffsetPaginatedResults` | `DetectAPI` |
| `iris_detect_watched_domains(all_results=False)` | GET | `/v1/iris-detect/domains/watched/` | `OffsetPaginatedResults` | `DetectAPI` |
| `iris_detect_ignored_domains(all_results=False)` | GET | `/v1/iris-detect/domains/ignored/` | `OffsetPaginatedResults` | `DetectAPI` |
| `iris_detect_manage_watchlist_domains(ids, state)` | PATCH | `/v1/iris-detect/domains/` | `Results` | `DetectAPI` |
| `iris_detect_escalate_domains(ids, type)` | POST | `/v1/iris-detect/escalations/` | `Results` | `DetectAPI` |

## Real-Time Threat Feeds (RTTF) - FeedsAPI (`api.feeds`)

All feeds default to `endpoint="feed"` (streaming NDJSON via `FeedsResults`). Pass `endpoint="download"` to get a standard JSON batch listing via `Results`. Authentication is header-based (`X-Api-Key`) by default.

| Method | Feed slug | Feed URL | Download URL | Feed result | Download result | Client |
|---|---|---|---|---|---|---|
| `nod()` | `nod` | `v1/feed/nod/` | `v1/download/nod/` | `FeedsResults` | `Results` | `FeedsAPI` |
| `nad()` | `nad` | `v1/feed/nad/` | `v1/download/nad/` | `FeedsResults` | `Results` | `FeedsAPI` |
| `noh()` | `noh` | `v1/feed/noh/` | `v1/download/noh/` | `FeedsResults` | `Results` | `FeedsAPI` |
| `domainrdap()` | `domainrdap` | `v1/feed/domainrdap/` | `v1/download/domainrdap/` | `FeedsResults` | `Results` | `FeedsAPI` |
| `domaindiscovery()` | `domaindiscovery` | `v1/feed/domaindiscovery/` | `v1/download/domaindiscovery/` | `FeedsResults` | `Results` | `FeedsAPI` |
| `domain_risk()` ~~`realtime_domain_risk()`~~ | `domainrisk` | `v1/feed/domainrisk/` | `v1/download/domainrisk/` | `FeedsResults` | `Results` | `FeedsAPI` |
| `domainhotlist()` | `domainhotlist` | `v1/feed/domainhotlist/` | `v1/download/domainhotlist/` | `FeedsResults` | `Results` | `FeedsAPI` |
| `iphotlist()` | `iphotlist` | `v1/feed/iphotlist/` | `v1/download/iphotlist/` | `FeedsResults` | `Results` | `FeedsAPI` |
| `iprisk()` | `iprisk` | `v1/feed/iprisk/` | `v1/download/iprisk/` | `FeedsResults` | `Results` | `FeedsAPI` |

> Download endpoints only accept `limit` (all feeds) and additionally `page` / `prefix` for `domain_risk`, `domainhotlist`, `iphotlist`, and `iprisk`.

## Certs - CertsAPI (`api.certs`)

| Method | HTTP | URL | Result class | Client |
|---|---|---|---|---|
| `certificates_search(query_string, ...)` | POST | `/v1/certificates/search` | `Results` (`items_path=("hits",)`) | `CertsAPI` |
| `certificates_events(hostname=..., ...)` | POST | `/v1/certificates/events/hostname` | `Results` (`items_path=("events",)`) | `CertsAPI` |
| `certificates_events(ip=..., ...)` | POST | `/v1/certificates/events/ip` | `Results` (`items_path=("events",)`) | `CertsAPI` |
| `certificates_events(sha256=..., ...)` | POST | `/v1/certificates/events/sha256` | `Results` (`items_path=("active_events",)`) | `CertsAPI` |
| `certificates_events(sha256=..., ctl=True)` | POST | `/v1/certificates/events/ctl` | `Results` (`items_path=("ctl_events",)`) | `CertsAPI` |
| `certificates_search_schema()` | GET | `/v1/certificates/search/schema` | `Results` (`response_path=()`) | `CertsAPI` |

> `certificates_search` uses CertsQL. The `query_string` must start with `# CertsQL-1.0\n`. Auth: X-Api-Key header.
> `certificates_events` routes to one of four sub-endpoints based on the primary input (`hostname`, `ip`, `sha256`) or `ctl=True`.
> `domain` is an optional filter for `ip` and `sha256` sub-endpoints, not a primary input.
> `certificates_search_schema` is a GET endpoint requiring only an X-Api-Key header.
