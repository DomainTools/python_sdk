# Changelog

### 3.0.0
- [NEW] Auto-pagination for `iris_investigate` and the four Iris Detect list methods (`iris_detect_monitors`, `iris_detect_new_domains`, `iris_detect_watched_domains`, `iris_detect_ignored_domains`). Pass `all_results=True` to fetch all pages automatically; default is first page only (backward-compatible). Use `max_pages` to cap the number of pages fetched. `pages_fetched` attribute reports how many pages were retrieved.
- [NEW] `iter_pages()` and `aiter_pages()` generators on paginated results for memory-efficient page-by-page access — only one page is held in memory at a time.
- [NEW] CLI flags `--all-results` / `--first-page-only` and `--max-pages` on the five auto-paginating commands (`iris-investigate`, `iris-detect-monitors`, `iris-detect-new-domains`, `iris-detect-watched-domains`, `iris-detect-ignored-domains`).
- [NEW] `docs/pagination.md`: full pagination reference covering access patterns, async support, CLI flags, memory model, and manual loop examples.
- [NEW] Modular client architecture: the monolithic `API` class is backed by dedicated product clients (`DomainsAPI`, `IrisAPI`, `FeedsAPI`, `DetectAPI`, `AccountsAPI`, `IpsAPI`, `CertsAPI`) and a shared `BaseClient`. Clients can be imported and used directly. Namespaced access is supported alongside the existing flat API (`api.iris.iris_investigate()` and `api.iris_investigate()` both work).
- [NEW] Certs API integration: three new endpoints: `certificates_search`, `certificates_events`, `certificates_search_schema`. All use `X-Api-Key` header authentication. Available via `api.certs` or as top-level delegates on `API`.
- [NEW] Table output format for CLI `certificates_search` with auto-adapting columns when `--select` is used.
- [NEW] `docs/v3-migration.md`: step-by-step upgrade guide from v2 to v3.
- [UPDATE] Default auth mode changed to `HEADER` (`X-Api-Key`) for all product clients. Pass `auth_mode=AuthMode.HMAC` to opt back in to signed requests.
- [UPDATE] `FeedsAPI.realtime_domain_risk()` renamed to `domainrisk()`. Old name kept as a deprecated alias emitting `DeprecationWarning`.
- [UPDATE] `api.iris()` deprecated in favour of `api.iris.iris_investigate()`. Old form still works but emits a deprecation warning.
- [UPDATE] `base_results.py`: `_make_request()` extended with `json_body` support for POST endpoints that send a JSON body.
- [UPDATE] Document new CertsQL fields (`ja4x`, email/URI part fields) and operators (`within`, `arc_begins_with`, `contains_ip`, `overlaps_range`, `matches_element`, `does_not_match_element`).
- [UPDATE] Document server-side CertsQL breaking changes: sort validation, `ip_range` operator removals, non-negated predicate requirement, one predicate per line.
- [FIX] Rate-limiting overhaul: `RateLimiter.acquire()` owns pacing; `_rate_limit()` is idempotent; 503 retry loop with `Retry-After` support (capped at 300 s); graceful degradation on failed `/v1/account` fetch; `rate_limit_headroom=0.95` default; new constructor kwargs: `max_retries`, `retry_delay`, `strict_rate_limit`, `rate_limit_headroom`.
- [FIX] XML/HTML result support: `response()` short-circuits for raw formats; `UnsupportedFormatOperation` raised on dict/list access for non-JSON responses; `check_limit_exceeded()` no longer false-positives on HTML bodies.
- [FIX] Rate-limit interval calculation: `float()` coercion before zero-check fixes `ZeroDivisionError` when the API returns `"0"` string limits.
- [FIX] Auth setter propagation: `always_sign_api_key` and `header_authentication` setters now propagate to all product clients.
- [FIX] `iris_enrich`: fixed crash when `data_updated_after` was passed with no results.
- [FIX] `FeedsResults.__iter__`: fixed `AttributeError: 'generator' object has no attribute 'items'` when iterating directly over a feed result.
- [FIX] `DTAuth` HMAC error message improved to guide users when `username=None` and HMAC auth is attempted.
- [FIX] Default `rate_limit` to `False` in `FeedsAPI`.
- [FIX] Configurable request timeout; rate-limit wait warning; hermetic test mode.
- [FIX] Reject URL-structured domain and IP arguments to prevent accidental path traversal.
- [FIX] Percent-encode domain and IP path segments.
- [FIX] CLI `certificates_search` restricts output formats to `json`/`list`/`table`; fix `list` format being overridden to `json`.
- [FIX] Correct Certificates product IDs to `certificate-search` and `certificate-events`.
- [FIX] CLI `certificates_search` converts every literal `\n` in `--query-string`, not only the first.
- [FIX] CLI events endpoint errors with a plain-string `error` field now display correctly instead of raising `AttributeError`.
- [FIX] iris_investigate: date/datetime values for data_updated_after, expiration_date, and create_date no longer fail spec validation.
- [UPDATE] `ServiceException.__str__` now returns a clean human-readable message instead of the raw dict string. `str(e)` extracts `error.message` from the new Certs API error shape `{"error": {"code": "...", "message": "..."}}`, falls back to the plain string under `"error"` or `"detail"`, and for any other shape returns `str(reason)` unchanged. `e.reason` is unaffected and still holds the full raw dict. A new `e.message` property provides the same extraction.
- [BREAKING] Removed plain key (query param) authentication (`AuthMode.PLAIN_KEY`). Only `HEADER` (`X-Api-Key`) and `HMAC` are now supported. `always_sign_api_key=False` and `header_authentication=False` both raise `ValueError`. CLI flags `--no-sign-api-key` and `--no-header-auth` are removed; the CLI now always uses `HEADER` by default. To use HMAC in code, pass `always_sign_api_key=True` to `API` or `auth_mode=AuthMode.HMAC` to a sub-client directly.
- [FIX] CLI `--no-verify-ssl` flag now correctly disables SSL verification. Previously the flag logic was inverted, causing SSL verification to be disabled by default and enabled when `--no-verify-ssl` was passed.

### 2.10.0
- [NEW] Support HMAC signature authentication for feed endpoints and CLI (`--no-sign-api-key`).
- [UPDATE] Officially support all available feed parameters and CLI options across real-time threat feed endpoints (including `--frombeginning`, risk filters, and IP-specific filters).
- [FIX] Prevent authentication credentials from being passed as plain-text query parameters when header or HMAC authentication is enabled.
- [FIX] Remove incorrect requirement for `sessionID`, `after`, or `before` parameters when using the feed download endpoint.

### 2.9.0
- [NEW] Add support for querying real-time IP feeds (`iphotlist` and `iprisk`).
- [FIX] Type hint used for `top` parameter in Feeds API from str to int.

### 2.8.1
- [FIX] Update python wrapper with a patch that allows the wrapper to proceed with Iris Enrich call even if `account_information` returns a 503 error only (rate limit error).

### 2.8.0
- [NEW] Add IrisQL Support in `iris_investigate` function.
- [NEW] Add `domain_history` command/function in the wrapper.

### 2.7.4
- [FIX] Handle validation error for none value arguments.

### 2.7.3
- [FIX] Issue on missing `risk_score` when passing it on `iris_investigate` function.

### 2.7.2
- [FIX] Issue on importing OpenAPI spec.

### 2.7.0
- [FIX] `iris_investigate` API parity updates (update help documentation)
- [FIX] `iris_investigate` `active` should raise an error as it requires a boolean not a string

### 2.6.0
- [NEW] Implement streaming request for RTTF endpoints to handle the feeds properly and yield the feed line by line and not storing all of it in memory.
- [UPDATE] Test cases.
- [FIX] `available_api_calls` function for RTTF products

### 2.5.3
- [UPDATE] Add IrisQL Support in `iris_investigate` function.
- [UPDATE] Change default Feeds authentication behavior

### 2.5.2
- [FIX] Total count bug for Iris Investigate and Iris Enrich results.

### 2.5.1
- [FIX] Fix for bug found in `realtime_domain_risk` endpoint. Changed product name from `domain-risk-<source>` to `domain-risk-feed-<source>`

### 2.5.0
- [NEW] Add support for Real Time Domain Risk Feed
- [NEW] Add support for Domain Hotlist Feed
- [NEW] Add e2e tests for proxy and ssl
- [UPDATE] Integrate e2e tests in CI pipeline.
- [FIX] Bugs found in `/domainrisk` and `/domainhotlist` endpoints

### 2.4.1
- [UPDATE] Remove support for MD5 based signing.

### 2.4.0
- [NEW] Integrate the NOH Feed to be supportable with the Python Wrapper.
- [NEW] Improve worfklow to automate publishing the package to PyPI.
- [UPDATE] Remove PhishEye.
- [FIX] Improvements on help texts.
- [FIX] Pegged httpxdependency to v.0.28.1 to prevent proxy key error.

### 2.3.0
- [NEW] Integrate the Domain RDAP Feed to be supportable with the Python Wrapper.
- [NEW] Integrate the Domain Discovery Feed to be supportable with the Python Wrapper.
- [UPDATE] Enhancements to RTUF endpoints to support the following: download API, header authentication, csv format.
- [UPDATE] Processing of Iterative Response (HTTP 206) from RTUF endpoints.
- [UPDATE] Help Text and Information Using New Documentation.
- [FIX] Simplification of using the new `proxy` param of httpx.Client. Before we’re using proxy mounts equivalent which we used `proxies` but this was deprecated on httpx v.0.28.x and onward causing errors in the python_wrapper

### 2.0.0
- [NEW] Modernize package - migrate package settings to pyproject.toml
- [NEW] Migrate CLI wrapper to use `typer` library. (CLI comes now with new interface.)
- [NEW] Add support for making `api_url` and `api_port` configurable.
- [NEW] Add `--source-file` or `-s` cli parameter in `iris_investigate` and `iris_enrich` command to support file input instead of long comma-separated domains when typing the domains. Max of **100** domains in a single file.
- [NEW] Add output filtering in `iris_investigate` and `iris_enrich` function in API wrapper (see sample code in `examples/iris_investigate_filter_output.py` folder). Changes includes the ff:
    - Filtering of results "**>=**" to a given `risk_score`.
    - Filtering of results based on `expiration_date` field. (`younger_than_date`, `older_than_date`)
    - Filtering of results based on `updated_after` field.
    - Filtering of results based on a missing field. (include_domains_with_missing_field` or `exclude_domains_with_missing_field`).
- [NEW] Add support on removing/stripping colon in when passing a value in `--ssl_hash` in `iris_investigate` cli command.
- [UPDATE] replace use of upcoming deprecated `datetime.utcnow()` to `timezone.utc`
- [UPDATE] Improve help text in CLI commands.
- [UPDATE] Remove `dateparser` dependency and use native python `datetime` library.
- [FIX] Fix error in `-o` or `--out-file` parameter.

### 1.0.1

- Adds support for the hourly query limit on the Account API endpoint
- Fixes an issue with handling of proxies

### 1.0.0

- Adding support for Iris Detect API endpoints
- Update underlying HTTP client
- Addition of helper functions for common tasks
- Documentation and example code updates

### 0.6.2

- Update README with Iris trademarks

### 0.6.1

- Fix an invalid response type error for available_api_calls on CLI
- Add better error messaging for users when proxy info is not set correctly
- Fix typo on limit_exceeded when outputting formats other than JSON when using non-async results

### 0.6.0

### 0.3.3

- Python 3.5.2 installation fix

### 0.3.1

- Python 3.7.0 Python version check for async fixed

### 0.3.0

- Python 3.7 support as well as general Async fixes and improvements (Thanks @jnwatson)

### 0.2.4

- Enabled rate-limiting support for Iris API endpoints

### 0.2.3

- Added support for Iris Investigate and Enrich

### 0.2.2

- HTTP Authentication fixes
- Initial proxy support

### 0.2.1

- Separated out IncompleteResponseException; enabling partial results to still be read
- Fixed unknown exception handling

### 0.2.0

- Ensure connections are cleaned up

### 0.1.9

- Added support for `risk` and `risk_evidence` API calls

### 0.1.8

- Updated defaults for domain_search call

### 0.1.7

- Fixed typo in registrar information assignment

### 0.1.6

- Added support for Iris endpoint

### 0.1.5

- Made Results a subclass of both MutableMapping and MutableSequence for more natural interaction

### 0.1.4

- Wait to make account information call for rate limiting till a call is made against another API endpoint

### 0.0.1

- Initial Release
