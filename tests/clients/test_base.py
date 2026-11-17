"""Tests for domaintools.clients.base — no HTTP."""

import pytest
import threading
import httpx
from datetime import timedelta, datetime
from unittest.mock import MagicMock, patch

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.base_results import Results as BaseResults
from domaintools.clients.base import BaseClient, RateLimiter
from domaintools.exceptions import RateLimitConfigurationError, ServiceException, ServiceUnavailableException


@pytest.fixture
def auth():
    return DTAuth("test_user", "test_key")


@pytest.fixture
def client(auth):
    return BaseClient(auth)


class TestRateLimiter:
    """RateLimiter initialises with empty state."""

    def test_limits_starts_empty(self):
        rl = RateLimiter()
        assert rl.limits == {}

    def test_limits_set_starts_false(self):
        rl = RateLimiter()
        assert rl.limits_set is False


class TestBaseClientConstruction:
    """BaseClient constructor sets attributes correctly."""

    def test_default_auth_mode_is_header(self, auth):
        c = BaseClient(auth)
        assert c.auth_mode == AuthMode.HEADER

    def test_auth_mode_override(self, auth):
        c = BaseClient(auth, auth_mode=AuthMode.PLAIN_KEY)
        assert c.auth_mode == AuthMode.PLAIN_KEY

    def test_https_false_raises(self, auth):
        with pytest.raises(Exception, match="no longer support http"):
            BaseClient(auth, https=False)

    def test_proxy_url_non_string_raises(self, auth):
        with pytest.raises(Exception, match="must be a string"):
            BaseClient(auth, proxy_url=12345)

    def test_default_rest_api_url(self, auth):
        c = BaseClient(auth)
        assert c._rest_api_url == "https://api.domaintools.com"

    def test_custom_api_url(self, auth):
        c = BaseClient(auth, api_url="https://custom.example.com")
        assert c._rest_api_url == "https://custom.example.com"

    def test_custom_api_url_with_port(self, auth):
        c = BaseClient(auth, api_url="https://custom.example.com", api_port=8080)
        assert c._rest_api_url == "https://custom.example.com:8080"

    def test_shared_rate_limiter_injected(self, auth):
        rl = RateLimiter()
        c = BaseClient(auth, rate_limiter=rl)
        assert c._rate_limiter is rl

    def test_standalone_client_creates_own_rate_limiter(self, auth):
        c1 = BaseClient(auth)
        c2 = BaseClient(auth)
        assert c1._rate_limiter is not c2._rate_limiter

    def test_default_parameters_in_defaults(self, auth):
        c = BaseClient(auth, app_name="myapp", app_version="1.0")
        assert c._default_parameters["app_name"] == "myapp"
        assert c._default_parameters["app_version"] == "1.0"

    def test_extra_default_parameters_merged(self, auth):
        c = BaseClient(auth, default_parameters={"custom_param": "value"})
        assert c._default_parameters["custom_param"] == "value"


class TestBaseClientCompatProperties:
    """Compat read-only properties match base_results.py expectations."""

    def test_header_authentication_false_for_hmac(self, auth):
        c = BaseClient(auth, auth_mode=AuthMode.HMAC)
        assert c.header_authentication is False

    def test_header_authentication_true_for_header_mode(self, auth):
        c = BaseClient(auth, auth_mode=AuthMode.HEADER)
        assert c.header_authentication is True

    def test_key_proxied_from_auth(self, auth):
        c = BaseClient(auth)
        assert c.key == "test_key"

    def test_rate_limit_property(self, auth):
        c = BaseClient(auth, rate_limit=False)
        assert c.rate_limit is False

    def test_limits_property_proxies_rate_limiter(self, auth):
        rl = RateLimiter()
        rl.limits["test"] = {"interval": 1}
        c = BaseClient(auth, rate_limiter=rl)
        assert c.limits == {"test": {"interval": 1}}

    def test_extra_request_params_is_empty_dict(self, auth):
        c = BaseClient(auth)
        assert c.extra_request_params == {}


class TestBaseClientRateLimit:
    """_rate_limit is idempotent (skips if limits_set=True); populates limits for standard products."""

    def test_rttf_product_skips_account_fetch_and_leaves_limits_set_true(self, client):
        client._rate_limiter.limits_set = True
        client._rate_limit("newly-observed-domains-feed-(api)")
        assert client._rate_limiter.limits_set is True

    def test_non_rttf_sets_limits_set_and_populates_limits(self, client):
        product_data = [
            {"id": "iris-investigate", "per_minute_limit": 60, "per_hour_limit": None},
            {"id": "domain-search", "per_minute_limit": None, "per_hour_limit": 100},
        ]
        with patch.object(client, "_results", return_value=iter(product_data)):
            client._rate_limit("iris-investigate")
        assert client._rate_limiter.limits_set is True
        assert "iris-investigate" in client._rate_limiter.limits
        assert "domain-search" in client._rate_limiter.limits

    def test_null_limits_mean_unlimited_no_throttle(self, client):
        # null = unlimited; product gets no limits entry so requests are not throttled
        product_data = [
            {"id": "unlimited-product", "per_minute_limit": None, "per_hour_limit": None},
        ]
        with patch.object(client, "_results", return_value=iter(product_data)):
            client._rate_limit("unlimited-product")
        assert "unlimited-product" not in client._rate_limiter.limits
        mock_api = MagicMock()
        mock_api.rate_limit = True
        mock_api._rate_limiter = client._rate_limiter
        r = BaseResults(mock_api, "unlimited-product", "https://api.domaintools.com/v1/account")
        assert r._wait_time() == 0

    def test_zero_limits_mean_no_access_no_throttle(self, client):
        # 0 = no access; SDK skips throttling and lets the API return a 503 response
        product_data = [
            {"id": "no-access-product", "per_minute_limit": 0, "per_hour_limit": 0},
        ]
        with patch.object(client, "_results", return_value=iter(product_data)):
            client._rate_limit("no-access-product")
        assert "no-access-product" not in client._rate_limiter.limits
        mock_api = MagicMock()
        mock_api.rate_limit = True
        mock_api._rate_limiter = client._rate_limiter
        r = BaseResults(mock_api, "no-access-product", "https://api.domaintools.com/v1/account")
        assert r._wait_time() == 0

    def test_only_hourly_limit_set_interval_is_360s(self, auth):
        """With headroom=1.0 the interval is exactly 3600/10=360s."""
        client = BaseClient(auth, rate_limit_headroom=1.0)
        product_data = [
            {"id": "hourly-only", "per_minute_limit": 0, "per_hour_limit": 10},
        ]
        with patch.object(client, "_results", return_value=iter(product_data)):
            client._rate_limit("hourly-only")
        assert client._rate_limiter.limits["hourly-only"]["interval"] == timedelta(seconds=360)

    def test_both_limits_set_hourly_is_tighter(self, auth):
        """With headroom=1.0 the hourly-tighter product uses the hourly interval exactly."""
        client = BaseClient(auth, rate_limit_headroom=1.0)
        product_data = [
            {"id": "hourly-tighter", "per_minute_limit": 60, "per_hour_limit": 10},
        ]
        with patch.object(client, "_results", return_value=iter(product_data)):
            client._rate_limit("hourly-tighter")
        assert client._rate_limiter.limits["hourly-tighter"]["interval"] == timedelta(seconds=360)

    def test_both_limits_set_per_minute_is_tighter(self, auth):
        """With headroom=1.0 the minute-tighter product uses the per-minute interval exactly."""
        client = BaseClient(auth, rate_limit_headroom=1.0)
        product_data = [
            {"id": "minute-tighter", "per_minute_limit": 60, "per_hour_limit": 3600},
        ]
        with patch.object(client, "_results", return_value=iter(product_data)):
            client._rate_limit("minute-tighter")
        assert client._rate_limiter.limits["minute-tighter"]["interval"] == timedelta(seconds=1)


class TestBaseClientResultsRateLimitTrigger:
    """_results triggers _rate_limit lazily on the first non-account call."""

    def test_triggers_rate_limit_on_first_call(self, client):
        with patch.object(client, "_rate_limit") as mock_rl:
            client._results("iris-investigate", "/v1/iris-investigate/", cls=MagicMock())
        mock_rl.assert_called_once_with("iris-investigate")

    def test_skips_when_rate_limit_disabled(self, auth):
        c = BaseClient(auth, rate_limit=False)
        with patch.object(c, "_rate_limit") as mock_rl:
            c._results("iris-investigate", "/v1/iris-investigate/", cls=MagicMock())
        mock_rl.assert_not_called()

    def test_skips_when_limits_set(self, client):
        client._rate_limiter.limits_set = True
        with patch.object(client, "_rate_limit") as mock_rl:
            client._results("iris-investigate", "/v1/iris-investigate/", cls=MagicMock())
        mock_rl.assert_not_called()

    def test_skips_when_limits_already_populated(self, client):
        client._rate_limiter.limits["iris-investigate"] = {"interval": 60}
        with patch.object(client, "_rate_limit") as mock_rl:
            client._results("iris-investigate", "/v1/iris-investigate/", cls=MagicMock())
        mock_rl.assert_not_called()

    def test_skips_for_account_information_product(self, client):
        with patch.object(client, "_rate_limit") as mock_rl:
            client._results("account-information", "/v1/account", cls=MagicMock())
        mock_rl.assert_not_called()

    def test_service_exception_sets_limits_set(self, client):
        with patch.object(client, "_rate_limit", side_effect=ServiceException(503, "error")):
            client._results("iris-investigate", "/v1/iris-investigate/", cls=MagicMock())
        assert client._rate_limiter.limits_set is True

    def test_service_unavailable_exception_sets_limits_set(self, client):
        with patch.object(client, "_rate_limit", side_effect=ServiceUnavailableException(503, "error")):
            client._results("iris-investigate", "/v1/iris-investigate/", cls=MagicMock())
        assert client._rate_limiter.limits_set is True


class TestRateLimitHeadroom:
    """rate_limit_headroom divides the computed interval to target a fraction of the provisioned rate."""

    def test_default_headroom_gives_larger_interval(self, auth):
        """Default headroom of 0.95 makes interval = raw/0.95, slightly above the nominal interval."""
        client = BaseClient(auth)
        product_data = [{"id": "domain-profile", "per_minute_limit": 60, "per_hour_limit": None}]
        with patch.object(client, "_results", return_value=iter(product_data)):
            client._rate_limit("domain-profile")
        actual = client._rate_limiter.limits["domain-profile"]["interval"].total_seconds()
        expected = 1.0 / 0.95
        assert actual == pytest.approx(expected, rel=1e-6)

    def test_headroom_1_0_gives_exact_interval(self, auth):
        """rate_limit_headroom=1.0 gives exactly the provisioned interval."""
        client = BaseClient(auth, rate_limit_headroom=1.0)
        product_data = [{"id": "domain-profile", "per_minute_limit": 60, "per_hour_limit": None}]
        with patch.object(client, "_results", return_value=iter(product_data)):
            client._rate_limit("domain-profile")
        assert client._rate_limiter.limits["domain-profile"]["interval"] == timedelta(seconds=1)

    def test_headroom_zero_raises_value_error(self, auth):
        """rate_limit_headroom=0 is invalid and raises ValueError."""
        with pytest.raises(ValueError, match="rate_limit_headroom"):
            BaseClient(auth, rate_limit_headroom=0)

    def test_headroom_negative_raises_value_error(self, auth):
        """rate_limit_headroom=-1 is invalid and raises ValueError."""
        with pytest.raises(ValueError, match="rate_limit_headroom"):
            BaseClient(auth, rate_limit_headroom=-1)

    def test_headroom_above_1_raises_value_error(self, auth):
        """rate_limit_headroom=1.5 is invalid and raises ValueError."""
        with pytest.raises(ValueError, match="rate_limit_headroom"):
            BaseClient(auth, rate_limit_headroom=1.5)


class TestAccountFetchFailureLogging:
    """Account-fetch failures log a warning (non-strict) or raise RateLimitConfigurationError (strict)."""

    def test_service_exception_logs_warning_and_sets_limits_set(self, auth, caplog):
        """ServiceException from account fetch logs a warning; call proceeds with limits_set=True."""
        import logging

        client = BaseClient(auth)
        with caplog.at_level(logging.WARNING, logger="domaintools.clients.base"):
            with patch.object(client, "_rate_limit", side_effect=ServiceException(503, "err")):
                client._results("iris-investigate", "/v1/iris-investigate/", cls=MagicMock())
        assert client._rate_limiter.limits_set is True
        assert any("rate limits" in r.message.lower() for r in caplog.records)

    def test_service_unavailable_exception_logs_warning(self, auth, caplog):
        """ServiceUnavailableException from account fetch logs a warning and sets limits_set."""
        import logging

        client = BaseClient(auth)
        with caplog.at_level(logging.WARNING, logger="domaintools.clients.base"):
            with patch.object(client, "_rate_limit", side_effect=ServiceUnavailableException(503, "err")):
                client._results("iris-investigate", "/v1/iris-investigate/", cls=MagicMock())
        assert client._rate_limiter.limits_set is True
        assert any("rate limits" in r.message.lower() for r in caplog.records)

    def test_httpx_connect_error_logs_warning(self, auth, caplog):
        """httpx.ConnectError during account fetch logs a warning; call proceeds."""
        import logging

        client = BaseClient(auth)
        with caplog.at_level(logging.WARNING, logger="domaintools.clients.base"):
            with patch.object(client, "_rate_limit", side_effect=httpx.ConnectError("timeout")):
                client._results("iris-investigate", "/v1/iris-investigate/", cls=MagicMock())
        assert client._rate_limiter.limits_set is True
        assert any("rate limits" in r.message.lower() for r in caplog.records)

    def test_strict_mode_raises_rate_limit_configuration_error(self, auth):
        """strict_rate_limit=True raises RateLimitConfigurationError when account fetch fails."""
        client = BaseClient(auth, strict_rate_limit=True)
        with patch.object(client, "_rate_limit", side_effect=ServiceException(503, "err")):
            with pytest.raises(RateLimitConfigurationError) as exc_info:
                client._results("iris-investigate", "/v1/iris-investigate/", cls=MagicMock())
        assert isinstance(exc_info.value, ServiceException)

    def test_strict_mode_error_wraps_original_cause(self, auth):
        """RateLimitConfigurationError wraps the original exception as __cause__."""
        client = BaseClient(auth, strict_rate_limit=True)
        original = ServiceException(503, "original")
        with patch.object(client, "_rate_limit", side_effect=original):
            with pytest.raises(RateLimitConfigurationError) as exc_info:
                client._results("iris-investigate", "/v1/iris-investigate/", cls=MagicMock())
        assert exc_info.value.__cause__ is original


class TestRateLimiterMethods:
    """RateLimiter.penalize, acquire, set_limits, and has_limits."""

    def test_penalize_pushes_last_scheduled(self):
        """penalize(5) makes last_scheduled at least now + 5s."""
        rl = RateLimiter()
        rl.limits["p"] = {"interval": timedelta(seconds=1)}
        before = datetime.now()
        rl.penalize("p", 5.0)
        after = datetime.now()
        last = rl.limits["p"]["last_scheduled"]
        assert last >= before + timedelta(seconds=5)
        assert last <= after + timedelta(seconds=5.1)

    def test_penalize_no_op_for_unknown_product(self):
        """penalize for a product with no limits entry does not raise."""
        rl = RateLimiter()
        rl.penalize("nonexistent", 10.0)  # must not raise

    def test_acquire_returns_zero(self):
        """acquire returns 0 for all products (Phase 3 placeholder)."""
        rl = RateLimiter()
        assert rl.acquire("any-product") == 0

    def test_set_limits_replaces_dict(self):
        """set_limits replaces the limits dict with the provided one."""
        rl = RateLimiter()
        new_limits = {"x": {"interval": timedelta(seconds=2)}}
        rl.set_limits(new_limits)
        assert rl.limits is new_limits

    def test_has_limits_false_when_empty(self):
        """has_limits returns False when limits dict is empty."""
        rl = RateLimiter()
        assert rl.has_limits() is False

    def test_has_limits_true_when_populated(self):
        """has_limits returns True when limits dict has at least one entry."""
        rl = RateLimiter()
        rl.limits["p"] = {"interval": timedelta(seconds=1)}
        assert rl.has_limits() is True


class TestMaxWait:
    """max_wait= validation on BaseClient."""

    def test_max_wait_negative_raises(self, auth):
        with pytest.raises(ValueError, match="max_wait"):
            BaseClient(auth, max_wait=-1)

    def test_max_wait_zero_accepted(self, auth):
        c = BaseClient(auth, max_wait=0)
        assert c._max_wait == 0

    def test_max_wait_stored(self, auth):
        c = BaseClient(auth, max_wait=60)
        assert c._max_wait == 60

    def test_max_wait_default_is_none(self, auth):
        c = BaseClient(auth)
        assert c._max_wait is None


class TestTimeoutParam:
    """timeout= ctor param is stored and not silently forwarded as a query param."""

    def test_timeout_stored_as_http_timeout(self, auth):
        """A float timeout is stored on _http_timeout."""
        c = BaseClient(auth, timeout=5.0)
        assert c._http_timeout == 5.0

    def test_timeout_default_is_none(self, auth):
        """Default timeout is None (falls back to hardcoded Timeout in _make_request)."""
        c = BaseClient(auth)
        assert c._http_timeout is None

    def test_timeout_does_not_appear_in_default_parameters(self, auth):
        """timeout= must not bleed into _default_parameters / query params."""
        c = BaseClient(auth, timeout=10)
        assert "timeout" not in c._default_parameters

    def test_timeout_httpx_object_stored(self, auth):
        """An httpx.Timeout object is accepted and stored directly."""
        t = httpx.Timeout(connect=5, read=30, write=10, pool=5)
        c = BaseClient(auth, timeout=t)
        assert c._http_timeout is t
