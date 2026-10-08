import ssl
import yaml
from datetime import timedelta
from pathlib import Path
from typing import List, Optional, Union

from domaintools._version import current as version
from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.constants import RTTF_PRODUCTS_LIST, SPECS_MAPPING
from domaintools.exceptions import ServiceException, ServiceUnavailableException
from domaintools.results import Results


class RateLimiter:
    """Holds per-instance rate-limit state shared across all clients on one API umbrella."""

    def __init__(self):
        self.limits: dict = {}
        self.limits_set: bool = False


class BaseClient:
    """Transport base shared by all product clients.

    Owns URL building, _results(), SSL context, proxy, and rate-limit hook.
    Receives a DTAuth object and delegates auth to it.
    """

    DEFAULT_AUTH_MODE: AuthMode = AuthMode.HMAC
    SPEC_NAMES: List[str] = []

    def __init__(
        self,
        auth: DTAuth,
        *,
        https: bool = True,
        verify_ssl: Union[str, bool] = True,
        rate_limit: bool = True,
        proxy_url: Optional[str] = None,
        app_name: str = "python_wrapper",
        app_version: str = version,
        api_url: Optional[str] = None,
        api_port: Optional[int] = None,
        auth_mode: Optional[AuthMode] = None,
        default_parameters: Optional[dict] = None,
        rate_limiter: Optional[RateLimiter] = None,
    ):
        if not https:
            raise Exception(
                "The DomainTools API endpoints no longer support http traffic. Please make sure https=True."
            )
        if proxy_url and not isinstance(proxy_url, str):
            raise Exception("Proxy URL must be a string. For example: '127.0.0.1:8888'")

        self.auth = auth
        self.auth_mode = auth_mode if auth_mode is not None else self.DEFAULT_AUTH_MODE
        self._rate_limiter = rate_limiter if rate_limiter is not None else RateLimiter()
        self._rate_limit_enabled = rate_limit
        self._proxy_url = proxy_url
        self.extra_request_params: dict = {}

        self._default_parameters: dict = {"app_name": app_name, "app_version": app_version}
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
        """Fetch /v1/account and populate per-product rate-limit intervals.

        Early-returns (without fetching) for RTTF products — they bypass rate limiting entirely.
        """
        if product in RTTF_PRODUCTS_LIST:
            self._rate_limiter.limits_set = True
            return

        self._rate_limiter.limits_set = True
        for product_data in self._results("account-information", "/v1/account", items_path=("products",)):
            limit_minutes = product_data.get("per_minute_limit") or None
            limit_hours = product_data.get("per_hour_limit") or None

            intervals = []
            if limit_minutes:
                intervals.append(60 / float(limit_minutes))
            if limit_hours:
                intervals.append(3600 / float(limit_hours))
            if not intervals:
                continue  # null = unlimited (can request freely); 0 = no access, skip throttling and let the API return a 503

            self._rate_limiter.limits[product_data["id"]] = {
                "interval": timedelta(seconds=max(intervals))
            }

    def _results(self, product: str, path: str, cls=Results, **kwargs) -> Results:
        """Return a Results object for the given product and path.

        Handles rate-limit pre-fetch, URL building, auth application, and bool normalisation.
        """
        if (
            product != "account-information"
            and self._rate_limit_enabled
            and not self._rate_limiter.limits_set
            and not self._rate_limiter.limits
        ):
            try:
                self._rate_limit(product)
            except (ServiceUnavailableException, ServiceException):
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

        return cls(self, product, uri, **params_with_auth)
