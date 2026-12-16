import logging
import ssl
import threading
import yaml
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Union

import httpx

from importlib.metadata import version as _pkg_version

_sdk_version = _pkg_version("domaintools_python_sdk")
from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.constants import RTTF_PRODUCTS_LIST, SPECS_MAPPING
from domaintools.exceptions import RateLimitConfigurationError, ServiceException, ServiceUnavailableException
from domaintools.results import Results

log = logging.getLogger(__name__)


class RateLimiter:
    """Holds per-instance rate-limit state shared across all clients on one API umbrella."""

    def __init__(self):
        self.limits: dict = {}
        self.limits_set: bool = False
        self._lock = threading.Lock()

    def penalize(self, product: str, seconds: float) -> None:
        """Push next slot for product to at least now + seconds."""
        with self._lock:
            entry = self.limits.get(product)
            if entry is None:
                return
            earliest = datetime.now() + timedelta(seconds=seconds)
            if entry.get("last_scheduled", datetime.min) < earliest:
                entry["last_scheduled"] = earliest

    def acquire(self, product: str) -> float:
        """Return seconds to sleep before the next request for product; updates last_scheduled.

        Returns 0 on the first call per product (no prior slot recorded) or when the
        window has already elapsed.
        """
        with self._lock:
            if product not in self.limits:
                return 0
            now = datetime.now()
            limit = self.limits[product]
            if "last_scheduled" not in limit:
                limit["last_scheduled"] = now
                return 0
            safe_after = limit["last_scheduled"] + limit["interval"]
            if now < safe_after:
                wait_for = (safe_after - now).total_seconds()
                limit["last_scheduled"] = safe_after
                return wait_for
            limit["last_scheduled"] = now
            return 0

    def set_limits(self, limits: dict) -> None:
        """Replace the limits dict (used by custom limiters to inject externally-fetched limits)."""
        with self._lock:
            self.limits = limits

    def has_limits(self) -> bool:
        """Return True if limits have been populated."""
        return bool(self.limits)


class BaseClient:
    """Transport base shared by all product clients.

    Owns URL building, _results(), SSL context, proxy, and rate-limit hook.
    Receives a DTAuth object and delegates auth to it.
    """

    DEFAULT_AUTH_MODE: AuthMode = AuthMode.HEADER
    SPEC_NAMES: List[str] = []

    def __init__(
        self,
        auth: DTAuth,
        *,
        https: bool = True,
        verify_ssl: Union[str, bool] = True,
        rate_limit: bool = True,
        proxy_url: Optional[str] = None,
        app_name: str = "Python_SDK",
        app_version: str = _sdk_version,
        api_url: Optional[str] = None,
        api_port: Optional[int] = None,
        auth_mode: Optional[AuthMode] = None,
        default_parameters: Optional[dict] = None,
        rate_limiter: Optional[RateLimiter] = None,
        rate_limit_headroom: float = 0.95,
        max_retries: int = 1,
        retry_delay: float = 60.0,
        strict_rate_limit: bool = False,
        max_wait: Optional[float] = None,
        timeout=None,
        **extra_parameters,
    ):
        if not https:
            raise Exception(
                "The DomainTools API endpoints no longer support http traffic. Please make sure https=True."
            )
        if proxy_url and not isinstance(proxy_url, str):
            raise Exception("Proxy URL must be a string. For example: '127.0.0.1:8888'")
        if not (0 < rate_limit_headroom <= 1.0):
            raise ValueError("rate_limit_headroom must be in the range (0, 1.0]")
        if max_retries < 0:
            raise ValueError("max_retries must be >= 0")
        if max_wait is not None and max_wait < 0:
            raise ValueError("max_wait must be >= 0")

        self.auth = auth
        self.auth_mode = auth_mode if auth_mode is not None else self.DEFAULT_AUTH_MODE
        self._rate_limiter = rate_limiter if rate_limiter is not None else RateLimiter()
        self._rate_limit_enabled = rate_limit
        self._rate_limit_headroom = rate_limit_headroom
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self._strict_rate_limit = strict_rate_limit
        self._max_wait = max_wait
        self._http_timeout = timeout
        self._proxy_url = proxy_url
        self.extra_request_params: dict = {}

        self._default_parameters: dict = {"app_name": app_name, "app_version": app_version}
        if extra_parameters:
            self._default_parameters.update(extra_parameters)
        if default_parameters:
            self._default_parameters.update(default_parameters)

        self.specs: dict = {}
        self._build_api_url(api_url, api_port)
        self._verify_ssl = self._get_ssl_default_context(verify_ssl)
        self._initialize_specs()

    # back compat read-only properties (base_results.py / domaintools_async)
    @property
    def header_authentication(self) -> bool:
        return self.auth_mode == AuthMode.HEADER

    @property
    def key(self) -> str:
        return self.auth.key

    @property
    def rate_limit(self) -> bool:
        return self._rate_limit_enabled

    @property
    def limits(self) -> dict:
        return self._rate_limiter.limits

    @property
    def verify_ssl(self):
        return self._verify_ssl

    @verify_ssl.setter
    def verify_ssl(self, value):
        self._verify_ssl = self._get_ssl_default_context(value)

    @property
    def proxy_url(self) -> Optional[str]:
        return self._proxy_url

    @proxy_url.setter
    def proxy_url(self, value: Optional[str]) -> None:
        self._proxy_url = value

    def _initialize_specs(self) -> None:
        """Load OpenAPI specs listed in SPEC_NAMES into self.specs."""
        package_root = Path(__file__).parent.parent
        for spec_name in self.SPEC_NAMES:
            file_path = SPECS_MAPPING.get(spec_name)
            if not file_path:
                continue
            specs_file_path = package_root / "specs" / file_path
            try:
                with open(specs_file_path, "r", encoding="utf-8") as f:
                    spec_content = yaml.safe_load(f)
                if not spec_content:
                    raise ValueError("Spec file is empty or invalid.")
                self.specs[spec_name] = spec_content
            except Exception as e:
                print(f"Error loading {specs_file_path}: {e}")

    def _get_ssl_default_context(self, verify_ssl: Union[str, bool]):
        return ssl.create_default_context(cafile=verify_ssl) if isinstance(verify_ssl, str) else verify_ssl

    def _build_api_url(self, api_url: Optional[str] = None, api_port: Optional[int] = None) -> None:
        """Build the base REST API URL from the given url and port.  Defaults to https://api.domaintools.com."""
        rest_api_url = "https://api.domaintools.com"
        if api_url:
            rest_api_url = api_url
        if api_port:
            rest_api_url = f"{rest_api_url}:{api_port}"
        self._rest_api_url = rest_api_url

    def _rate_limit(self, product: str) -> None:
        """Fetch /v1/account and populate per-product rate-limit intervals."""
        if self._rate_limiter.limits_set:
            return
        self._rate_limiter.limits_set = True
        for product_data in self._results("account-information", "/v1/account", items_path=("products",)):
            limit_minutes = float(product_data.get("per_minute_limit") or 0)
            limit_hours = float(product_data.get("per_hour_limit") or 0)

            intervals = []
            if limit_minutes > 0:
                intervals.append(60 / limit_minutes)
            if limit_hours > 0:
                intervals.append(3600 / limit_hours)
            if not intervals:
                continue  # null/0 = unlimited or no access; let the API return a 503 rather than throttling

            self._rate_limiter.limits[product_data["id"]] = {
                "interval": timedelta(seconds=max(intervals) / self._rate_limit_headroom)
            }

    def _results(
        self, product: str, path: str, cls=Results, pagination: Optional[dict] = None, **kwargs
    ) -> Results:
        """Return a Results object for the given product and path.

        Handles rate-limit pre-fetch, URL building, auth application, and bool normalisation.
        When ``pagination`` is provided, its contents are passed as extra constructor kwargs
        (e.g. ``all_results``, ``max_pages``, ``path``, ``request_kwargs``, ``items_key``).
        """
        if (
            product != "account-information"
            and self._rate_limit_enabled
            and not self._rate_limiter.limits_set
            and not self._rate_limiter.limits
        ):
            try:
                self._rate_limit(product)
            except (ServiceException, httpx.HTTPError) as exc:
                if self._strict_rate_limit:
                    raise RateLimitConfigurationError(
                        503, "Could not fetch rate limits from /v1/account"
                    ) from exc
                log.warning(
                    "Could not fetch rate limits from /v1/account (%s); "
                    "client-side rate limiting is DISABLED for this API instance. "
                    "503 retries remain active.",
                    exc,
                )
                self._rate_limiter.limits_set = True

        uri = "/".join((self._rest_api_url, path.lstrip("/")))
        parameters = self._default_parameters.copy()

        params_with_auth, _auth_headers = self.auth.apply(path, parameters, mode=self.auth_mode)

        params_with_auth.update(
            {
                key: str(value).lower() if value in (True, False) else value
                for key, value in kwargs.items()
                if value is not None
            }
        )

        extra = pagination if pagination is not None else {}
        return cls(self, product, uri, **params_with_auth, **extra)
