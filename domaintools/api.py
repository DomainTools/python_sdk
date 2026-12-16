from typing import Optional, Union

from importlib.metadata import version as _pkg_version

_sdk_version = _pkg_version("domaintools_python_sdk")
from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients import (
    METHOD_REGISTRY,
    AccountsAPI,
    BaseClient,
    CertsAPI,
    DetectAPI,
    DomainsAPI,
    FeedsAPI,
    IpsAPI,
    IrisAPI,
    RateLimiter,
)


def _make_delegate(client_attr: str, method_name: str):
    """Return a method that forwards calls from API to the named method on a product client.

    Used after the class definition to stamp real methods onto API for every name in
    METHOD_REGISTRY, so flat access (api.nod(), api.iris_investigate()) works without
    __getattr__ magic — making the methods visible to dir(), hasattr(), and patch.object().
    """

    def delegate(self, *args, **kwargs):
        return getattr(getattr(self, client_attr), method_name)(*args, **kwargs)

    delegate.__name__ = method_name
    delegate.__qualname__ = f"API.{method_name}"
    return delegate


class API:
    """Enables interacting with the DomainTools API via Python:

        from domaintools import API

        api = API('my_name', 'my_key')
        results = api.domain_search('domain')

    By default the API will automatically space out your requests to match your rate limits.
    If your running over multiple Python runtimes, have your own rate limiting approach, or are doing a one-off
    query (such as for a CLI command) you can set rate_limit=False to turn this feature off.

    Namespaced client access is also supported:
        api.domains.whois('domaintools.com')
        api.feeds.nod(after=-60)
        api.iris.iris_investigate(domain='domaintools.com')
    """

    def __init__(
        self,
        username: Optional[str],
        key: str,
        https: bool = True,
        verify_ssl: Union[str, bool] = True,
        rate_limit: bool = True,
        proxy_url: Optional[str] = None,
        always_sign_api_key: Optional[bool] = None,
        header_authentication: Optional[bool] = None,
        key_sign_hash: str = "sha256",
        app_name: str = "Python_SDK",
        app_version: str = _sdk_version,
        api_url: Optional[str] = None,
        api_port: Optional[int] = None,
        rate_limit_headroom: float = 0.95,
        max_retries: int = 1,
        retry_delay: float = 60.0,
        strict_rate_limit: bool = False,
        rate_limiter=None,
        max_wait: Optional[float] = None,
        timeout=None,
        **default_parameters,
    ):
        self._auth = DTAuth(username, key, key_sign_hash=key_sign_hash)

        if rate_limiter is not None:
            for attr in ("acquire", "penalize", "set_limits", "has_limits"):
                if not callable(getattr(rate_limiter, attr, None)):
                    raise TypeError(
                        f"rate_limiter must implement '{attr}'; " f"{type(rate_limiter).__name__!r} does not"
                    )

        standard_mode, feeds_mode = API._resolve_auth_modes(always_sign_api_key, header_authentication)

        shared = dict(
            https=https,
            verify_ssl=verify_ssl,
            rate_limit=rate_limit,
            proxy_url=proxy_url,
            app_name=app_name,
            app_version=app_version,
            api_url=api_url,
            api_port=api_port,
            default_parameters=default_parameters if default_parameters else {},
            rate_limit_headroom=rate_limit_headroom,
            max_retries=max_retries,
            retry_delay=retry_delay,
            strict_rate_limit=strict_rate_limit,
            max_wait=max_wait,
            timeout=timeout,
        )

        _rate_limiter = rate_limiter if rate_limiter is not None else RateLimiter()

        def _make_client(cls, auth_mode=standard_mode, **kwargs):
            client_kwargs = shared.copy()
            client_kwargs["rate_limiter"] = _rate_limiter
            if auth_mode is not None:
                client_kwargs["auth_mode"] = auth_mode
            client_kwargs.update(kwargs)
            return cls(self._auth, **client_kwargs)

        self.domains = _make_client(DomainsAPI)
        self.ips = _make_client(IpsAPI)
        self.iris = _make_client(IrisAPI)
        self.accounts = _make_client(AccountsAPI)
        self.detect = _make_client(DetectAPI)
        self.feeds = _make_client(FeedsAPI, auth_mode=feeds_mode, rate_limit=False)
        self.certs = _make_client(CertsAPI, auth_mode=None)

    # back Compatiblity read-only properties
    @property
    def key(self) -> str:
        return self._auth.key

    @property
    def limits(self) -> dict:
        return self.domains._rate_limiter.limits

    @property
    def limits_set(self) -> bool:
        return self.domains._rate_limiter.limits_set

    @property
    def always_sign_api_key(self) -> bool:
        return self.feeds.auth_mode == AuthMode.HMAC

    @always_sign_api_key.setter
    def always_sign_api_key(self, value: bool) -> None:
        standard_mode, feeds_mode = API._resolve_auth_modes(value, None)
        for client in (self.domains, self.ips, self.iris, self.accounts, self.detect):
            client.auth_mode = standard_mode
        self.feeds.auth_mode = feeds_mode

    @property
    def header_authentication(self) -> bool:
        return self.feeds.auth_mode == AuthMode.HEADER

    @header_authentication.setter
    def header_authentication(self, value: bool) -> None:
        standard_mode, feeds_mode = API._resolve_auth_modes(None, value)
        for client in (self.domains, self.ips, self.iris, self.accounts, self.detect):
            client.auth_mode = standard_mode
        self.feeds.auth_mode = feeds_mode

    @property
    def verify_ssl(self):
        return self.domains.verify_ssl

    @verify_ssl.setter
    def verify_ssl(self, value) -> None:
        for client in (self.domains, self.ips, self.iris, self.accounts, self.detect, self.feeds, self.certs):
            client.verify_ssl = value

    @property
    def proxy_url(self) -> Optional[str]:
        return self.domains.proxy_url

    @proxy_url.setter
    def proxy_url(self, value: Optional[str]) -> None:
        for client in (self.domains, self.ips, self.iris, self.accounts, self.detect, self.feeds, self.certs):
            client.proxy_url = value

    @property
    def rate_limit(self) -> bool:
        return self.domains.rate_limit

    @property
    def https(self) -> bool:
        return True

    @staticmethod
    def _resolve_auth_modes(
        always_sign_api_key: Optional[bool],
        header_authentication: Optional[bool],
    ) -> tuple:
        """Translate legacy v2 bool kwargs into (standard_mode, feeds_mode) AuthMode values.

        Both None → (None, None): each client falls back to its DEFAULT_AUTH_MODE.
        Both True → ValueError: mutually exclusive options.
        Any combination that would have produced PLAIN_KEY → ValueError: no longer supported.

        Examples:
            API(user, key)                                              → (None,   None)
            API(user, key, always_sign_api_key=True)                   → (HMAC,   HMAC)
            API(user, key, header_authentication=True)                 → (HEADER, HEADER)
            API(user, key, always_sign_api_key=False,
                           header_authentication=True)                 → (HEADER, HEADER)
        """
        if always_sign_api_key is True and header_authentication is True:
            raise ValueError(
                "Passing both always_sign_api_key=True and header_authentication=True is not supported. "
                "Choose one auth method: HMAC (always_sign_api_key=True) or HEADER (header_authentication=True)."
            )
        if always_sign_api_key is False and header_authentication is not True:
            raise ValueError(
                "always_sign_api_key=False is no longer supported. "
                "Use always_sign_api_key=True for HMAC or header_authentication=True for header authentication."
            )
        if header_authentication is False and always_sign_api_key is not True:
            raise ValueError(
                "header_authentication=False is no longer supported. "
                "Use always_sign_api_key=True for HMAC or header_authentication=True for header authentication."
            )
        if always_sign_api_key is None and header_authentication is None:
            return (None, None)

        #                   standard_mode       feeds_mode
        _AUTH_MODE_TABLE = {
            (True, None): (AuthMode.HMAC, AuthMode.HMAC),
            (True, False): (AuthMode.HMAC, AuthMode.HMAC),
            (False, True): (AuthMode.HEADER, AuthMode.HEADER),
            (None, True): (AuthMode.HEADER, AuthMode.HEADER),
        }

        return _AUTH_MODE_TABLE[(always_sign_api_key, header_authentication)]

    def __getattr__(self, name: str):
        attr = METHOD_REGISTRY.get(name)
        if attr is None:
            raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")
        return getattr(getattr(self, attr), name)


for _method_name, _client_attr in METHOD_REGISTRY.items():
    setattr(API, _method_name, _make_delegate(_client_attr, _method_name))
