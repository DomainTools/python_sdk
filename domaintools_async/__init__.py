"""Adds async capabilities to the base product object"""

import asyncio

from copy import deepcopy
from httpx import AsyncClient, Timeout

from domaintools.base_results import Results
from domaintools.constants import (
    JSON_POST_PRODUCTS,
    RTTF_PRODUCTS_LIST,
    OutputFormat,
    HEADER_ACCEPT_KEY_CSV_FORMAT,
)
import logging

from domaintools.exceptions import RateLimitWaitTooLongError, ServiceUnavailableException

log = logging.getLogger(__name__)


class _AIter(object):
    """A wrapper to wrap an AsyncResults as an async iterable"""

    __slots__ = (
        "results",
        "iterator",
    )

    def __init__(self, results):
        self.results = results
        self.iterator = None

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self.iterator is None:
            await self.results
            self.iterator = self.results._items().__iter__()

        try:
            return self.iterator.__next__()
        except StopIteration:
            raise StopAsyncIteration


class AsyncResults(Results):
    """The base (abstract) DomainTools product definition with Async capabilities built in"""

    def __await__(self):
        return self.__awaitable__().__await__()

    async def _make_async_request(self, session):
        session_params_and_headers = self._get_session_params_and_headers()
        headers = session_params_and_headers.get("headers")
        if self.product in JSON_POST_PRODUCTS:
            body, query_params = self._json_post_request_parts()
            return await session.post(url=self.url, json=body, params=query_params, headers=headers)
        elif self.product in ["iris-investigate", "iris-enrich", "iris-detect-escalate-domains"]:
            if self.product == "iris-investigate" and "irisql" in self.kwargs:
                irisql_query = self.kwargs["irisql"]
                auth_keys = {"api_username", "timestamp", "signature", "api_key"}
                query_params = {k: v for k, v in self.kwargs.items() if k != "irisql" and k not in auth_keys}
                query_params.update(self.api.extra_request_params)
                return await session.post(
                    url=self.url,
                    content=irisql_query,
                    params=query_params,
                    headers={**headers, "Content-Type": "text/plain", "X-Api-Key": self.api.key},
                )
            else:
                post_data = self.kwargs.copy()
                post_data.update(self.api.extra_request_params)
                return await session.post(url=self.url, data=post_data, headers=headers)
        elif self.product in ["iris-detect-manage-watchlist-domains"]:
            patch_data = self.kwargs.copy()
            patch_data.update(self.api.extra_request_params, headers=headers)
            return await session.patch(url=self.url, json=patch_data)
        else:
            parameters = session_params_and_headers.get("parameters")
            return await session.get(
                url=self.url, params=parameters, headers=headers, **self.api.extra_request_params
            )

    async def __awaitable__(self):
        if self._data is None:
            retry_enabled = (
                self.api.rate_limit
                and self.product != "account-information"
                and self.product not in RTTF_PRODUCTS_LIST
            )
            proxy_kwargs = {"proxy": self.api.proxy_url} if self.api.proxy_url else {}
            _raw_timeout = getattr(self.api, "_http_timeout", None)
            _timeout = _raw_timeout if _raw_timeout is not None else Timeout(connect=10, read=60, write=30, pool=10)
            if not isinstance(_timeout, Timeout):
                _timeout = Timeout(_timeout)
            async with AsyncClient(
                verify=self.api.verify_ssl, timeout=_timeout, **proxy_kwargs
            ) as session:
                attempt = 0
                while True:
                    wait_time = self._wait_time()
                    if wait_time > 0:
                        if wait_time > 10:
                            log.warning("Rate-limit wait for [%s] is %.1fs.", self.product, wait_time)
                        else:
                            log.info("Rate-limit wait for [%s] is %.1fs.", self.product, wait_time)
                        max_wait = getattr(self.api, "_max_wait", None)
                        if max_wait is not None and wait_time > max_wait:
                            raise RateLimitWaitTooLongError(
                                503,
                                f"Rate-limit wait for {self.product!r} is {wait_time:.1f}s — exceeds max_wait={max_wait}s.",
                            )
                        await asyncio.sleep(wait_time)
                    response = await self._make_async_request(session)
                    if not retry_enabled or response.status_code != 503 or attempt >= self.api.max_retries:
                        self.setStatus(response.status_code, response)
                        if self.kwargs.get("format", "json") == "json":
                            self._data = response.json()
                        else:
                            self._data = response.text
                        self.check_limit_exceeded()
                        break
                    delay = self._retry_delay(response)
                    self.api._rate_limiter.penalize(self.product, delay)
                    await asyncio.sleep(delay)
                    attempt += 1

        return self

    def __aiter__(self):
        return _AIter(self)

    async def __aenter__(self):
        return await self

    async def __aexit__(self, *args):
        return
