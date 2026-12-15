"""
Defines the used Result object based on the current versions and/or features available to Python runtime
Additionally, defines any custom result objects that may be used to enable more Pythonic interaction with endpoints.
"""

import logging
import time
from itertools import zip_longest, chain
from typing import Generator, List, Optional

import httpx

try:  # pragma: no cover
    from collections import OrderedDict
except ImportError:  # pragma: no cover
    from ordereddict import OrderedDict


from domaintools_async import AsyncResults as Results
from domaintools.constants import DEFAULT_MAX_PAGES, DEFAULT_DETECT_PAGE_LIMIT

log = logging.getLogger(__name__)


class Reputation(Results):
    """Returns the reputation results in a format that can quickly be converted into floats / ints"""

    def __float__(self):
        return float(self["risk_score"])

    def __int__(self):
        return int(self["risk_score"])


class GroupedIterable(Results):
    """Returns a results item in a format that allows for grouped iteration of mulpitle result lists"""

    def _items(self):
        self._require_structured("iteration")
        if self._items_list is None:
            self._items_list = chain(
                *[
                    zip_longest([], value, fillvalue=key)
                    for key, value in self.response().items()
                    if type(value) in (list, tuple)
                ]
            )

        return self._items_list


class ParsedWhois(Results):
    """Returns the parsed whois results in a format that can quickly be flattened"""

    def flattened(self):
        """Returns a flattened version of the parsed whois data"""
        parsed = self["parsed_whois"]
        flat = OrderedDict()
        for key in (
            "domain",
            "created_date",
            "updated_date",
            "expired_date",
            "statuses",
            "name_servers",
        ):
            if key in parsed:
                value = parsed[key]
                flat[key] = " | ".join(value) if type(value) in (list, tuple) else value

        registrar = parsed.get("registrar", {})
        for key in (
            "name",
            "abuse_contact_phone",
            "abuse_contact_email",
            "iana_id",
            "url",
            "whois_server",
        ):
            if key in registrar:
                flat["registrar_{0}".format(key)] = registrar[key]

        if "networks" in parsed:
            networks = parsed.get("networks")
            for network in networks:
                id = network.get("id")
                for key in (
                    "range",
                    "asn",
                    "org",
                    "parent",
                    "customer",
                    "country",
                    "phone",
                    "status",
                    "source",
                    "updated_date",
                    "created_date",
                ):
                    if key in network:
                        value = network[key]
                        flat["network_{0}".format(id)] = (
                            " ".join(value) if type(value) in (list, tuple) else value
                        )

        if "contacts" in parsed:
            contacts = parsed.get("contacts")
            if type(contacts) is list:
                # handle IP-style contacts, which show up as a list
                for contact in contacts:
                    contact_type = contact.get("type")
                    for key in (
                        "name",
                        "email",
                        "org",
                        "abuse_mailbos",
                        "address",
                        "street",
                        "city",
                        "state",
                        "postal",
                        "country",
                        "phone",
                        "fax",
                    ):
                        if key in contact:
                            value = contact[key]
                            flat["{0}_{1}".format(contact_type, key)] = (
                                " ".join(value) if type(value) in (list, tuple) else value
                            )

            elif type(contacts) is dict:
                for contact_type in ("registrant", "admin", "tech", "billing"):
                    contact = contacts.get(contact_type, {})
                    for key in (
                        "name",
                        "email",
                        "org",
                        "street",
                        "city",
                        "state",
                        "postal",
                        "country",
                        "phone",
                        "fax",
                    ):
                        if key in contact:
                            value = contact[key]
                            flat["{0}_{1}".format(contact_type, key)] = (
                                " ".join(value) if type(value) in (list, tuple) else value
                            )

        return flat


class ParsedDomainRdap(Results):
    """Returns the parsed domain rdap results in a format that can quickly be flattened"""

    def flattened(self):
        """Returns a flattened version of the parsed domain rdap data"""
        parsed = self["parsed_domain_rdap"]
        flat = OrderedDict()
        for key in (
            "domain",
            "handle",
            "domain_statuses",
            "creation_date",
            "last_changed_date",
            "expiration_date",
            "dnssec",
            "nameservers",
            "conformance",
            "emails",
            "email_domains",
            "unclassified_emails",
        ):
            if key in parsed:
                value = parsed[key]
                flat[key] = " | ".join(value) if type(value) in (list, tuple) else value

        registrar = parsed.get("registrar", {})
        for registrar_key, registrar_value in registrar.items():
            if registrar_key == "contacts":
                for i, contact in enumerate(registrar_value, start=1):
                    for contact_key, contact_value in contact.items():
                        flat[f"registrar_contacts_{contact_key}"] = (
                            " | ".join(contact_value)
                            if type(contact_value) in (list, tuple)
                            else contact_value
                        )

                continue
            flat[f"registrar_{registrar_key}"] = registrar_value

        contacts = parsed.get("contacts")
        if contacts:
            for i, contact in enumerate(contacts, start=1):
                for contact_key, contact_value in contact.items():
                    flat[f"contact_{contact_key}_{i}"] = (
                        " | ".join(contact_value) if type(contact_value) in (list, tuple) else contact_value
                    )

        return flat


class PaginatedResults(Results):
    """Base class for auto-paginating result objects.

    Subclasses implement _page_items, _next_kwargs, and _merge to define how
    pages are iterated and merged for a specific endpoint style.

    Extra constructor kwargs (consumed here, never sent on the wire):
        path: URL path used to build subsequent-page requests.
        request_kwargs: caller kwargs as given to _results().
        all_results: if True, fetch all pages automatically (default False).
        max_pages: hard cap on pages fetched; None means DEFAULT_MAX_PAGES.
    """

    def __init__(self, *args, **kwargs):
        self._path: str = kwargs.pop("path", "")
        self._request_kwargs: dict = kwargs.pop("request_kwargs", {})
        self._all_results: bool = kwargs.pop("all_results", False)
        _max_pages = kwargs.pop("max_pages", None)
        if _max_pages is not None and _max_pages < 1:
            raise ValueError(f"max_pages must be >= 1, got {_max_pages!r}")
        self._max_pages: int = _max_pages if _max_pages is not None else DEFAULT_MAX_PAGES
        self.pages_fetched: int = 0
        super().__init__(*args, **kwargs)

    def _clone(self, **overrides) -> "PaginatedResults":
        """Carry pagination config into format copies."""
        pagination_kwargs = {
            "path": self._path,
            "request_kwargs": self._request_kwargs,
            "all_results": self._all_results,
            "max_pages": self._max_pages,
        }
        return super()._clone(**pagination_kwargs, **overrides)

    # --- subclass hooks ---
    def _page_items(self, page_dict: dict) -> list:
        """Return the list of items from a parsed page dict."""
        raise NotImplementedError

    def _next_kwargs(self, page_dict: dict, prev_kwargs: dict) -> Optional[dict]:
        """Return kwargs for the next page, or ``None`` if iteration is done."""
        raise NotImplementedError

    def _merge(self, first_dict: dict, all_items: list, last_dict: dict) -> dict:
        """Return a merged result dict combining all pages."""
        raise NotImplementedError

    # --- page loop ---
    def iter_pages(self):
        """Sync generator yielding one plain ``Results`` object per page.

        Respects ``all_results=False`` (yields only page 1) and ``max_pages``.
        Skips pagination for non-JSON format (yields page 1 only, logs info).
        Increments ``pages_fetched`` as each page is yielded.
        """
        page1 = self.api._results(self.product, self._path, cls=Results, **self._request_kwargs)
        page1_data = page1.data()
        self.pages_fetched = 1
        yield page1

        if not self._all_results:
            return

        if self.kwargs.get("format", "json") != "json":
            log.info(
                "Auto-pagination skipped for product %r: format=%r is not JSON.",
                self.product,
                self.kwargs.get("format"),
            )
            return

        prev_kwargs = dict(self._request_kwargs)
        last_data = page1_data
        pages = 1
        _hit_cap = False

        while pages < self._max_pages:
            next_kw = self._next_kwargs(last_data, prev_kwargs)
            if next_kw is None:
                break
            page = self.api._results(self.product, self._path, cls=Results, **next_kw)
            page_data = page.data()
            pages += 1
            self.pages_fetched = pages
            yield page
            last_data = page_data
            prev_kwargs = next_kw
        else:
            _hit_cap = True

        if _hit_cap and pages > 1:
            log.warning(
                "Auto-pagination hit max_pages=%d for product %r; fetched %d pages. "
                "total_count from server: %s.",
                self._max_pages,
                self.product,
                pages,
                self._get_total_count(last_data),
            )

    async def aiter_pages(self):
        """Async generator yielding one plain ``Results`` object per page.

        Same logic as ``iter_pages()`` but async: each page is awaited via the
        async HTTP path instead of the blocking sync ``.data()`` call.
        """
        page1 = self.api._results(self.product, self._path, cls=Results, **self._request_kwargs)
        page1_data = (await page1)._data
        self.pages_fetched = 1
        yield page1

        if not self._all_results:
            return

        if self.kwargs.get("format", "json") != "json":
            log.info(
                "Auto-pagination skipped for product %r: format=%r is not JSON.",
                self.product,
                self.kwargs.get("format"),
            )
            return

        prev_kwargs = dict(self._request_kwargs)
        last_data = page1_data
        pages = 1
        _hit_cap = False

        while pages < self._max_pages:
            next_kw = self._next_kwargs(last_data, prev_kwargs)
            if next_kw is None:
                break
            page = self.api._results(self.product, self._path, cls=Results, **next_kw)
            page_data = (await page)._data
            pages += 1
            self.pages_fetched = pages
            yield page
            last_data = page_data
            prev_kwargs = next_kw
        else:
            _hit_cap = True

        if _hit_cap and pages > 1:
            log.warning(
                "Auto-pagination hit max_pages=%d for product %r; fetched %d pages. "
                "total_count from server: %s.",
                self._max_pages,
                self.product,
                pages,
                self._get_total_count(last_data),
            )

    def __iter__(self):
        """Stream items one page at a time when not yet loaded; fall back to parent when loaded."""
        if self._data is None:
            for page in self.iter_pages():
                yield from self._page_items(page.data())
        else:
            yield from super().__iter__()

    def _fetch_all_pages(self, first_data: dict) -> dict:
        """Synchronously accumulate all pages starting from the already-loaded first page."""
        if not self._all_results or self.kwargs.get("format", "json") != "json":
            if self._all_results and self.kwargs.get("format", "json") != "json":
                log.info(
                    "Auto-pagination skipped for product %r: format=%r is not JSON.",
                    self.product,
                    self.kwargs.get("format"),
                )
            self.pages_fetched = 1
            return first_data

        all_items: List[dict] = list(self._page_items(first_data))
        last_data = first_data
        prev_kwargs = dict(self._request_kwargs)
        pages = 1
        _hit_cap = False

        while pages < self._max_pages:
            next_kw = self._next_kwargs(last_data, prev_kwargs)
            if next_kw is None:
                break
            page = self.api._results(self.product, self._path, cls=Results, **next_kw)
            page_data = page.data()
            all_items.extend(self._page_items(page_data))
            last_data = page_data
            prev_kwargs = next_kw
            pages += 1
        else:
            _hit_cap = True

        if _hit_cap and pages > 1:
            log.warning(
                "Auto-pagination hit max_pages=%d for product %r; fetched %d pages. "
                "total_count from server: %s.",
                self._max_pages,
                self.product,
                pages,
                self._get_total_count(last_data),
            )

        self.pages_fetched = pages
        return self._merge(first_data, all_items, last_data)

    async def _fetch_all_pages_async(self, first_data: dict) -> dict:
        """Asynchronously accumulate all pages starting from the already-loaded first page."""
        if not self._all_results or self.kwargs.get("format", "json") != "json":
            if self._all_results and self.kwargs.get("format", "json") != "json":
                log.info(
                    "Auto-pagination skipped for product %r: format=%r is not JSON.",
                    self.product,
                    self.kwargs.get("format"),
                )
            self.pages_fetched = 1
            return first_data

        all_items: List[dict] = list(self._page_items(first_data))
        last_data = first_data
        prev_kwargs = dict(self._request_kwargs)
        pages = 1
        _hit_cap = False

        while pages < self._max_pages:
            next_kw = self._next_kwargs(last_data, prev_kwargs)
            if next_kw is None:
                break
            page = self.api._results(self.product, self._path, cls=Results, **next_kw)
            page_data = (await page)._data
            all_items.extend(self._page_items(page_data))
            last_data = page_data
            prev_kwargs = next_kw
            pages += 1
        else:
            _hit_cap = True

        if _hit_cap and pages > 1:
            log.warning(
                "Auto-pagination hit max_pages=%d for product %r; fetched %d pages. "
                "total_count from server: %s.",
                self._max_pages,
                self.product,
                pages,
                self._get_total_count(last_data),
            )

        self.pages_fetched = pages
        return self._merge(first_data, all_items, last_data)

    def _get_total_count(self, page_dict: dict) -> Optional[int]:
        """Extract total_count from a page dict if present; return None otherwise."""
        return None

    def data(self):
        if self._data is None:
            first_response = self._get_results()
            self.setStatus(first_response.status_code, first_response)
            if self.kwargs.get("format", "json") == "json":
                first_data = first_response.json()
            else:
                self._data = first_response.text
                self.check_limit_exceeded()
                self.pages_fetched = 1
                return self._data
            self._data = self._fetch_all_pages(first_data)
            self.check_limit_exceeded()
        return self._data

    async def __awaitable__(self):
        if self._data is None:
            import asyncio
            from httpx import AsyncClient, Timeout

            retry_enabled = self.api.rate_limit and self.product != "account-information"
            proxy_kwargs = {"proxy": self.api.proxy_url} if self.api.proxy_url else {}
            _raw_timeout = getattr(self.api, "_http_timeout", None)
            _timeout = (
                _raw_timeout if _raw_timeout is not None else Timeout(connect=10, read=60, write=30, pool=10)
            )
            if not isinstance(_timeout, Timeout):
                _timeout = Timeout(_timeout)

            from domaintools.exceptions import RateLimitWaitTooLongError

            async with AsyncClient(verify=self.api.verify_ssl, timeout=_timeout, **proxy_kwargs) as session:
                attempt = 0
                while True:
                    wait_time = self._wait_time()
                    if wait_time > 0:
                        max_wait = getattr(self.api, "_max_wait", None)
                        if max_wait is not None and wait_time > max_wait:
                            raise RateLimitWaitTooLongError(
                                503,
                                f"Rate-limit wait for {self.product!r} is {wait_time:.1f}s "
                                f"exceeds max_wait={max_wait}s.",
                            )
                        await asyncio.sleep(wait_time)
                    response = await self._make_async_request(session)
                    if not retry_enabled or response.status_code != 503 or attempt >= self.api.max_retries:
                        self.setStatus(response.status_code, response)
                        if self.kwargs.get("format", "json") == "json":
                            first_data = response.json()
                            self._data = await self._fetch_all_pages_async(first_data)
                        else:
                            self._data = response.text
                            self.pages_fetched = 1
                        self.check_limit_exceeded()
                        break
                    delay = self._retry_delay(response)
                    self.api._rate_limiter.penalize(self.product, delay)
                    await asyncio.sleep(delay)
                    attempt += 1

        return self


class CursorPaginatedResults(PaginatedResults):
    """Paginated results for cursor-based endpoints (e.g. ``iris-investigate``).

    Uses ``response.position`` and ``response.has_more_results`` to advance.
    """

    def _page_items(self, page_dict: dict) -> list:
        return page_dict.get("response", {}).get("results", [])

    def _next_kwargs(self, page_dict: dict, prev_kwargs: dict) -> Optional[dict]:
        resp = page_dict.get("response", {})
        if not resp.get("has_more_results", False):
            return None
        position = resp.get("position", "")
        if not position:
            return None
        prev_position = prev_kwargs.get("position", "")
        if position == prev_position:
            log.warning(
                "Cursor pagination for product %r returned the same position %r twice; stopping.",
                self.product,
                position,
            )
            return None
        return {**prev_kwargs, "position": position}

    def _merge(self, first_dict: dict, all_items: list, last_dict: dict) -> dict:
        first_dict["response"]["results"] = all_items
        first_dict["response"]["results_count"] = len(all_items)
        first_dict["response"]["has_more_results"] = False
        first_dict["response"].pop("position", None)
        return first_dict

    def _get_total_count(self, page_dict: dict) -> Optional[int]:
        return page_dict.get("response", {}).get("total_count")


class OffsetPaginatedResults(PaginatedResults):
    """Paginated results for offset-based endpoints (e.g. ``iris-detect`` list methods).

    Uses ``offset`` and ``limit`` to advance. The items key and original offset
    are set at construction via ``items_key``.
    """

    def __init__(self, *args, **kwargs):
        self._items_key: str = kwargs.pop("items_key", "")
        super().__init__(*args, **kwargs)

    def _clone(self, **overrides) -> "OffsetPaginatedResults":
        return super()._clone(items_key=self._items_key, **overrides)

    def _page_items(self, page_dict: dict) -> list:
        return page_dict.get(self._items_key, [])

    def _next_kwargs(self, page_dict: dict, prev_kwargs: dict) -> Optional[dict]:
        items = self._page_items(page_dict)
        n = len(items)
        if n == 0:
            return None

        page_limit = prev_kwargs.get("limit") or page_dict.get("limit") or DEFAULT_DETECT_PAGE_LIMIT
        if n < page_limit:
            return None

        total_count = page_dict.get("total_count")
        current_offset = prev_kwargs.get("offset", 0)
        next_offset = current_offset + n
        if total_count is not None and next_offset >= total_count:
            return None

        return {**prev_kwargs, "offset": next_offset}

    def _merge(self, first_dict: dict, all_items: list, last_dict: dict) -> dict:
        first_dict[self._items_key] = all_items
        if "count" in first_dict:
            first_dict["count"] = len(all_items)
        return first_dict

    def _get_total_count(self, page_dict: dict) -> Optional[int]:
        return page_dict.get("total_count")


class FeedsResults(Results):
    """
    Real Time Threat Feeds (RTTF) returns an application/ndjson stream.
    With this we use httpx stream to process each JSON object efficiently.

    Highlevel process:

    httpx stream -> check status code -> yield back data to client -> repeat if 206

    Returns the generator object for feeds results.
    """

    def _make_request(self) -> Generator:
        """
        Creates and manages the httpx stream request, yielding data line by line.
        This is the core generator that communicates with the DT frontend API server.
        """
        wait_for = self._wait_time()
        if wait_for > 0:
            log.info("Sleeping for [%s] prior to requesting [%s].", wait_for, self.product)
            time.sleep(wait_for)

        session_info = self._get_session_params_and_headers()
        headers = session_info.get("headers")
        headers["Accept-Encoding"] = "identity"
        parameters = session_info.get("parameters")

        proxy_kwargs = {"proxy": self.api.proxy_url} if self.api.proxy_url else {}
        _raw_timeout = getattr(self.api, "_http_timeout", None)
        _timeout = (
            _raw_timeout
            if _raw_timeout is not None
            else httpx.Timeout(connect=10, read=300, write=30, pool=10)
        )
        if not isinstance(_timeout, httpx.Timeout):
            _timeout = httpx.Timeout(_timeout)
        with httpx.stream(
            "GET",
            self.url,
            headers=headers,
            params=parameters,
            verify=self.api.verify_ssl,
            timeout=_timeout,
            **proxy_kwargs,
        ) as response:
            # set the status already
            error_text = ""
            status_code = response.status_code
            if status_code not in [200, 206]:
                response.read()
                error_text = response.text

            self.setStatus(status_code, reason_text=error_text)

            for line in response.iter_lines():
                yield line

    def data(self) -> Generator:
        self._data = self._make_request()
        return self._data

    def response(self) -> Generator:
        while self.status != 200:
            yield from self.data()
            self.kwargs.pop("fromBeginning", None)

            if not self.kwargs.get("sessionID"):
                # we'll only do iterative request for queries that has sessionID.
                # Otherwise, we will have an infinite request if sessionID was not provided
                # but the required data asked is more than the maximum (1 hour of data)
                break
        self._status = None

    def __iter__(self) -> Generator:
        yield from self.response()

    def __str__(self):
        return f"{self.__class__.__name__} - {self.product}"
