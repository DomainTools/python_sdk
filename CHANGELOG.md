# Changelog

### 1.0.0
Initial release of `domaintools_python_sdk`.

- [NEW] Auto-pagination for `iris_investigate` and the four Iris Detect list methods (`iris_detect_monitors`, `iris_detect_new_domains`, `iris_detect_watched_domains`, `iris_detect_ignored_domains`). Pass `all_results=True` to fetch all pages automatically; default is first page only. Use `max_pages` to cap the number of pages fetched. `pages_fetched` attribute reports how many pages were retrieved.
- [NEW] `iter_pages()` and `aiter_pages()` generators on paginated results for memory-efficient page-by-page access.
- [NEW] CLI flags `--all-results` / `--first-page-only` and `--max-pages` on the five auto-paginating commands (`iris-investigate`, `iris-detect-monitors`, `iris-detect-new-domains`, `iris-detect-watched-domains`, `iris-detect-ignored-domains`).
- [NEW] Modular client architecture: the `API` class is backed by dedicated product clients (`DomainsAPI`, `IrisAPI`, `FeedsAPI`, `DetectAPI`, `AccountsAPI`, `IpsAPI`, `CertsAPI`) and a shared `BaseClient`. Clients can be imported and used directly. Namespaced access is supported alongside the existing flat API (`api.iris.iris_investigate()` and `api.iris_investigate()` both work).
- [NEW] Certs API integration: `certificates_search` and `certificates_events` endpoints using `X-Api-Key` header authentication.
- [NEW] Table output format for CLI `certificates_search` with auto-adapting columns when `--select` is used.
- [NEW] IrisQL support in `iris_investigate` via the `irisql` kwarg.
- [NEW] `domain_history` endpoint.
- [NEW] Support for Real-Time Threat Feed endpoints: `nod`, `nad`, `noh`, `domainrdap`, `domaindiscovery`, `domainrisk`, `domainhotlist`, `iphotlist`, `iprisk`. Each feed supports `feed` (live streaming) and `download` (S3 batch) modes.
- [NEW] `docs/pagination.md`: full pagination reference.
- [NEW] `docs/v3-migration.md`: upgrade guide from the previous `domaintools_api` package.
- [NEW] `UnsupportedFormatOperation` raised on dict/list access for non-JSON (XML/HTML) responses.
- [UPDATE] Default auth mode is `HEADER` (`X-Api-Key`) for all product clients. Pass `auth_mode=AuthMode.HMAC` to use signed requests.
- [UPDATE] Rate limiting: `RateLimiter.acquire()` owns pacing; 503 retry loop with `Retry-After` support; graceful degradation on failed `/v1/account` fetch; constructor kwargs `max_retries`, `retry_delay`, `strict_rate_limit`, `rate_limit_headroom`.
- [UPDATE] `ServiceException.__str__` returns a clean human-readable message. New `e.message` property extracts the message from structured error shapes.
- [UPDATE] Domain and IP path segments are percent-encoded; URL-structured values are rejected to prevent path traversal.
- [BREAKING] Plain key (query param) authentication (`AuthMode.PLAIN_KEY`) is not supported. Only `HEADER` (`X-Api-Key`) and `HMAC` are available. CLI always uses `HEADER` by default; pass `auth_mode=AuthMode.HMAC` to opt into signed requests.
