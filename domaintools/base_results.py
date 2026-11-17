"""Defines the base result object - which specifies how DomainTools API endpoints will be interacted with"""


import json
import re
import time
import logging

from copy import deepcopy
from httpx import Client, Timeout

from domaintools.constants import (
    JSON_BODY_KWARG,
    JSON_POST_PRODUCTS,
    RTTF_PRODUCTS_LIST,
    OutputFormat,
    HEADER_ACCEPT_KEY_CSV_FORMAT,
)
from domaintools.exceptions import (
    BadRequestException,
    InternalServerErrorException,
    NotAcceptableException,
    NotAuthorizedException,
    NotFoundException,
    RateLimitWaitTooLongError,
    ServiceException,
    ServiceUnavailableException,
    IncompleteResponseException,
    RequestUriTooLongException,
    UnsupportedFormatOperation,
)

try:  # pragma: no cover
    from collections.abc import MutableMapping, MutableSequence
except ImportError:  # pragma: no cover
    from collections import MutableMapping, MutableSequence

log = logging.getLogger(__name__)


class Results(MutableMapping, MutableSequence):
    """The base (abstract) DomainTools result definition"""

    # Mapping.__eq__ sets __hash__ = None; restore identity hashing so Results can be used with
    # asyncio.gather / sets / dict keys. Equality semantics (Mapping.__eq__) are unchanged.
    __hash__ = object.__hash__

    def __init__(
        self,
        api,
        product,
        url,
        items_path=(),
        response_path=("response",),
        proxy_url=None,
        **kwargs,
    ):
        self.api = api
        self.product = product
        self.url = url
        self.proxy_url = proxy_url
        self.items_path = items_path
        self.response_path = response_path
        self.kwargs = kwargs
        self._response = None
        self._items_list = None
        self._data = None
        self._status = None

    def _wait_time(self):
        if not self.api.rate_limit:
            return 0
        return self.api._rate_limiter.acquire(self.product)

    def _get_session_params_and_headers(self):
        headers = {}
        parameters = deepcopy(self.kwargs)
        is_rttf_product = self.product in RTTF_PRODUCTS_LIST
        if is_rttf_product:
            parameters.pop("output_format", None)
            parameters.pop(
                "format", None
            )  # For some unknownn reasons, even if "format" is not included in the cli params for feeds endpoint, it is being populated thus we need to remove it. Happens only if using CLI.
            if self.kwargs.get("output_format", OutputFormat.JSONL.value) == OutputFormat.CSV.value:
                parameters["headers"] = int(bool(self.kwargs.get("headers", False)))
                headers["accept"] = HEADER_ACCEPT_KEY_CSV_FORMAT

        if self.api.header_authentication:
            headers["X-Api-Key"] = self.api.key

        session_param_and_headers = {"parameters": parameters, "headers": headers}
        return session_param_and_headers

    def _json_post_request_parts(self) -> tuple:
        body = deepcopy(self.kwargs.get(JSON_BODY_KWARG, {}))
        query_params = {k: v for k, v in self.kwargs.items() if k not in (JSON_BODY_KWARG, "format")}
        query_params.update(self.api.extra_request_params)
        return body, query_params

    def _make_request(self):
        proxy_kwargs = {"proxy": self.api.proxy_url} if self.api.proxy_url else {}
        _raw_timeout = getattr(self.api, "_http_timeout", None)
        _timeout = _raw_timeout if _raw_timeout is not None else Timeout(connect=10, read=60, write=30, pool=10)
        if not isinstance(_timeout, Timeout):
            _timeout = Timeout(_timeout)
        with Client(verify=self.api.verify_ssl, timeout=_timeout, **proxy_kwargs) as session:
            session_params_and_headers = self._get_session_params_and_headers()
            headers = session_params_and_headers.get("headers")
            if self.product in JSON_POST_PRODUCTS:
                body, query_params = self._json_post_request_parts()
                return session.post(url=self.url, json=body, params=query_params, headers=headers)
            if self.product in [
                "iris-investigate",
                "iris-enrich",
                "iris-detect-escalate-domains",
            ]:
                if self.product == "iris-investigate" and "irisql" in self.kwargs:
                    irisql_query = self.kwargs["irisql"]
                    auth_keys = {"api_username", "timestamp", "signature", "api_key"}
                    query_params = {
                        k: v for k, v in self.kwargs.items() if k != "irisql" and k not in auth_keys
                    }
                    query_params.update(self.api.extra_request_params)
                    return session.post(
                        url=self.url,
                        content=irisql_query,
                        params=query_params,
                        headers={**headers, "Content-Type": "text/plain", "X-Api-Key": self.api.key},
                    )
                post_data = self.kwargs.copy()
                post_data.update(self.api.extra_request_params)
                return session.post(url=self.url, data=post_data, headers=headers)
            elif self.product in ["iris-detect-manage-watchlist-domains"]:
                patch_data = self.kwargs.copy()
                patch_data.update(self.api.extra_request_params)
                return session.patch(url=self.url, json=patch_data, headers=headers)
            else:
                parameters = session_params_and_headers.get("parameters")
                return session.get(
                    url=self.url,
                    params=parameters,
                    headers=headers,
                    **self.api.extra_request_params,
                )

    def _retry_delay(self, response) -> float:
        header = getattr(response, "headers", {}).get("Retry-After", "")
        if header:
            try:
                return min(float(header), 300.0)
            except (ValueError, TypeError):
                pass
        return min(self.api.retry_delay, 300.0)

    def _get_results(self):
        retry_enabled = (
            self.api.rate_limit
            and self.product != "account-information"
            and self.product not in RTTF_PRODUCTS_LIST
        )
        attempt = 0
        while True:
            wait_for = self._wait_time()
            if wait_for > 0:
                if wait_for > 10:
                    log.warning("Rate-limit wait for [%s] is %.1fs.", self.product, wait_for)
                else:
                    log.info("Rate-limit wait for [%s] is %.1fs.", self.product, wait_for)
                max_wait = getattr(self.api, "_max_wait", None)
                if max_wait is not None and wait_for > max_wait:
                    raise RateLimitWaitTooLongError(
                        503,
                        f"Rate-limit wait for {self.product!r} is {wait_for:.1f}s — exceeds max_wait={max_wait}s.",
                    )
                time.sleep(wait_for)
            data = self._make_request()
            if not retry_enabled or data.status_code != 503 or attempt >= self.api.max_retries:
                return data
            delay = self._retry_delay(data)
            log.warning(
                "503 for [%s]; retry %d/%d in %.1fs",
                self.product,
                attempt + 1,
                self.api.max_retries,
                delay,
            )
            self.api._rate_limiter.penalize(self.product, delay)
            time.sleep(delay)
            attempt += 1

    def data(self):
        if self._data is None:
            results = self._get_results()
            self.setStatus(results.status_code, results)
            if self.kwargs.get("format", "json") == "json":
                self._data = results.json()
            else:
                self._data = results.text
        self.check_limit_exceeded()

        return self._data

    def check_limit_exceeded(self):
        limit_exceeded, reason = False, ""

        if isinstance(self._data, dict):
            if (
                "response" in self._data
                and "limit_exceeded" in self._data["response"]
                and self._data["response"]["limit_exceeded"] is True
            ):
                limit_exceeded, reason = True, self._data["response"]["message"]
            elif "response" in self._data and "limit_exceeded" in self._data:
                limit_exceeded = True
        elif isinstance(self._data, str) and self.kwargs.get("format") == "xml":
            if re.search(r"<limit_exceeded>1</limit_exceeded>", self._data):
                msg = re.search(r"<message>(.*?)</message>", self._data)
                limit_exceeded, reason = True, msg.group(1) if msg else ""

        if limit_exceeded:
            raise ServiceException(503, f"Limit Exceeded {reason}")

    @property
    def status(self):
        if not getattr(self, "_status", None) and not self.product in RTTF_PRODUCTS_LIST:
            self._status = self._get_results().status_code

        return self._status

    def setStatus(self, code, response=None, reason_text=None):
        self._status = code
        if code == 200 or (self.product in RTTF_PRODUCTS_LIST and code == 206):
            return

        reason = None
        if response is not None:
            try:
                reason = response.json()
            except Exception:  # pragma: no cover
                reason = response.text
                if callable(reason):
                    reason = reason()
        else:  # optionally pass a customize reason of error for better traceback
            if reason_text is not None:
                reason = reason_text

        if code in (400, 422):
            raise BadRequestException(code, reason)
        elif code in (401, 403):
            raise NotAuthorizedException(code, reason)
        elif code == 404:
            raise NotFoundException(code, reason)
        elif code == 406:
            raise NotAcceptableException(code, reason)
        elif code == 500:  # pragma: no cover
            raise InternalServerErrorException(code, reason)
        elif code == 503:  # pragma: no cover
            raise ServiceUnavailableException(code, reason)
        elif code == 206:  # pragma: no cover
            raise IncompleteResponseException(code, reason)
        elif code == 414:  # pragma: no cover
            raise RequestUriTooLongException(code, reason)
        else:  # pragma: no cover
            raise ServiceException(code, "Unknown Exception")

    def response(self):
        if self._response is None:
            data = self.data()
            if self.kwargs.get("format", "json") != "json":
                self._response = data
                return self._response
            response = data
            for step in self.response_path:
                response = response[step]
            self._response = response

        return self._response

    def _require_structured(self, op: str):
        """Raise UnsupportedFormatOperation if the result is a raw (non-JSON) format.

        Call at the top of any method that requires dict/list access (e.g. __getitem__,
        __iter__, items). xml/html results are raw strings — structured access is meaningless.
        """
        fmt = self.kwargs.get("format", "json")
        if fmt not in ("json", "jsonl"):
            raise UnsupportedFormatOperation(
                f"'{op}' is not available for format={fmt!r} results; "
                f"the payload is a raw string. Use str(result) or result.data(), "
                f"or request format='json'."
            )

    def items(self):
        self._require_structured("items")
        return self.response().items()

    def emails(self):
        """Find and returns all emails mentioned in the response"""
        return set(re.findall(r"[\w\.-]+@[\w\.-]+", str(self.response())))

    def _items(self):
        self._require_structured("iteration")
        if self._items_list is None:
            if not self.items_path:
                return self.items()

            response = self.response()
            for step in self.items_path:
                response = response[step]
            self._items_list = response

        return self._items_list

    def __getitem__(self, key):
        self._require_structured("__getitem__")
        return self.response()[key]

    def __setitem__(self, key, item):
        self._require_structured("__setitem__")
        self.response()[key] = item

    def __delitem__(self, key):
        self._require_structured("__delitem__")
        del self.response()[key]

    def __iter__(self):
        return self._items().__iter__()

    def has_key(self, key):
        self._require_structured("has_key")
        return key in self.response()

    def values(self):
        self._require_structured("values")
        return self.response().values()

    def insert(self, index, item):
        self._require_structured("insert")
        return self._items().insert(index, item)

    def update(self, *args, **kwargs):
        self._require_structured("update")
        return self.response().update(*args, **kwargs)

    def __len__(self):
        self._require_structured("__len__")
        return len(self._items())

    def __enter__(self):
        self.data()
        return self

    def __exit__(self, *args):
        return

    @property
    def json(self):
        if self._data is not None:
            return self
        kwargs = {k: v for k, v in self.kwargs.items() if k != "format"}
        return self.__class__(
            format="json",
            product=self.product,
            url=self.url,
            items_path=self.items_path,
            response_path=self.response_path,
            api=self.api,
            **kwargs,
        )

    @property
    def jsonl(self):
        kwargs = {k: v for k, v in self.kwargs.items() if k != "format"}
        return self.__class__(
            format="jsonl",
            product=self.product,
            url=self.url,
            items_path=self.items_path,
            response_path=self.response_path,
            api=self.api,
            **kwargs,
        )

    @property
    def csv(self):
        kwargs = {k: v for k, v in self.kwargs.items() if k != "format"}
        return self.__class__(
            format="csv",
            product=self.product,
            url=self.url,
            items_path=self.items_path,
            response_path=self.response_path,
            api=self.api,
            **kwargs,
        )

    @property
    def xml(self):
        kwargs = {k: v for k, v in self.kwargs.items() if k != "format"}
        return self.__class__(
            format="xml",
            product=self.product,
            url=self.url,
            items_path=self.items_path,
            response_path=self.response_path,
            api=self.api,
            **kwargs,
        )

    @property
    def html(self):
        kwargs = {k: v for k, v in self.kwargs.items() if k != "format"}
        return self.__class__(
            api=self.api,
            product=self.product,
            url=self.url,
            items_path=self.items_path,
            response_path=self.response_path,
            format="html",
            **kwargs,
        )

    def as_list(self):
        self._require_structured("as_list")
        return "\n".join([json.dumps(item, indent=4, separators=(",", ": ")) for item in self._items()])

    def __str__(self):
        return str(
            json.dumps(self.data(), indent=4, separators=(",", ": "))
            if self.kwargs.get("format", "json") == "json"
            else self.data()
        )
