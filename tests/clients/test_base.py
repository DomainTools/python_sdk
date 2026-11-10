"""Tests for domaintools.clients.base — no HTTP."""

import pytest
from datetime import timedelta
from unittest.mock import MagicMock, patch

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.base_results import Results as BaseResults
from domaintools.clients.base import BaseClient, RateLimiter
from domaintools.exceptions import ServiceException, ServiceUnavailableException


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
    """_rate_limit skips for RTTF products; populates limits for standard products."""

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
        mock_api.limits = client._rate_limiter.limits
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
        mock_api.limits = client._rate_limiter.limits
        r = BaseResults(mock_api, "no-access-product", "https://api.domaintools.com/v1/account")
        assert r._wait_time() == 0

    def test_only_hourly_limit_set_interval_is_360s(self, client):
        product_data = [
            {"id": "hourly-only", "per_minute_limit": 0, "per_hour_limit": 10},
        ]
        with patch.object(client, "_results", return_value=iter(product_data)):
            client._rate_limit("hourly-only")
        assert client._rate_limiter.limits["hourly-only"]["interval"] == timedelta(seconds=360)

    def test_both_limits_set_hourly_is_tighter(self, client):
        product_data = [
            {"id": "hourly-tighter", "per_minute_limit": 60, "per_hour_limit": 10},
        ]
        with patch.object(client, "_results", return_value=iter(product_data)):
            client._rate_limit("hourly-tighter")
        assert client._rate_limiter.limits["hourly-tighter"]["interval"] == timedelta(seconds=360)

    def test_both_limits_set_per_minute_is_tighter(self, client):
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
