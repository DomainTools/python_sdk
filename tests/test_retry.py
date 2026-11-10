"""Sync retry-loop tests for Results._get_results().

No real HTTP; patch domaintools.base_results.Client and domaintools.base_results.time.sleep.
"""

import pytest
from unittest.mock import MagicMock, patch, call

from domaintools import API
from domaintools.exceptions import ServiceUnavailableException

def _api(rate_limit=True, max_retries=1, retry_delay=60.0):
    return API("u", "k", rate_limit=rate_limit, max_retries=max_retries, retry_delay=retry_delay)


def _make_resp(status_code, body=None, headers=None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = headers or {}
    if body is None:
        body = {"response": {"domain": "example.com"}}
    resp.json.return_value = body
    resp.text = str(body)
    return resp


def _ok():
    return _make_resp(200)


def _503(headers=None):
    return _make_resp(503, {"error": {"message": "rate limited"}}, headers=headers or {})


def _run(api, product_method, *args, **kwargs):
    """Call a product method and trigger data() so _get_results() executes the full request path."""
    result = getattr(api, product_method)(*args, **kwargs)
    result.data()
    return result


class TestRetryOnEveryRequest:
    """503 retries apply uniformly — not just on first call per product."""

    def test_503_on_non_first_call_retries_and_succeeds(self):
        """503 retries apply even after the first call — limits_set, no account pre-fetch, two GET calls total."""
        api = _api(max_retries=1)
        # Seed a limits entry so this is not the first-ever call, and limits_set=True to skip account fetch
        api.domains._rate_limiter.limits["domain-profile"] = {
            "interval": __import__("datetime").timedelta(seconds=0),
            "last_scheduled": __import__("datetime").datetime.now(),
        }
        api.domains._rate_limiter.limits_set = True

        responses = [_503(), _ok()]
        idx = iter(responses)

        with (
            patch("domaintools.base_results.Client") as mock_client,
            patch("domaintools.base_results.time.sleep") as mock_sleep,
        ):
            mock_session = MagicMock()
            mock_client.return_value.__enter__ = MagicMock(return_value=mock_session)
            mock_client.return_value.__exit__ = MagicMock(return_value=False)
            mock_session.get.side_effect = lambda **kw: next(idx)

            _run(api, "domain_profile", "example.com")

        assert mock_session.get.call_count == 2  # 503 then retry ok
        mock_sleep.assert_called()

    def test_503_for_product_with_no_limits_entry_still_retries(self):
        """503 for a product with no limits entry (after failed account fetch) retries and succeeds."""
        api = _api(max_retries=1)
        # Mark limits_set so no account pre-fetch, but no limits entry for this product
        api.domains._rate_limiter.limits_set = True
        assert "domain-profile" not in api.domains._rate_limiter.limits

        responses = [_503(), _ok()]
        idx = iter(responses)

        with (
            patch("domaintools.base_results.Client") as mock_client,
            patch("domaintools.base_results.time.sleep") as mock_sleep,
        ):
            mock_session = MagicMock()
            mock_client.return_value.__enter__ = MagicMock(return_value=mock_session)
            mock_client.return_value.__exit__ = MagicMock(return_value=False)
            mock_session.get.side_effect = lambda **kw: next(idx)

            _run(api, "domain_profile", "example.com")

        assert mock_session.get.call_count == 2
        mock_sleep.assert_called()


class TestMaxRetries:
    """max_retries controls how many times we retry on 503."""

    def test_max_retries_1_raises_after_2_requests(self):
        """max_retries=1 raises ServiceUnavailableException after 2 requests (original + 1 retry)."""
        api = _api(max_retries=1)
        api.domains._rate_limiter.limits_set = True

        with (
            patch("domaintools.base_results.Client") as mock_client,
            patch("domaintools.base_results.time.sleep"),
        ):
            mock_session = MagicMock()
            mock_client.return_value.__enter__ = MagicMock(return_value=mock_session)
            mock_client.return_value.__exit__ = MagicMock(return_value=False)
            mock_session.get.return_value = _503()

            with pytest.raises(ServiceUnavailableException):
                _run(api, "domain_profile", "example.com")

        assert mock_session.get.call_count == 2

    def test_max_retries_3_raises_after_4_requests(self):
        """max_retries=3 raises ServiceUnavailableException after 4 requests."""
        api = _api(max_retries=3)
        api.domains._rate_limiter.limits_set = True

        with (
            patch("domaintools.base_results.Client") as mock_client,
            patch("domaintools.base_results.time.sleep"),
        ):
            mock_session = MagicMock()
            mock_client.return_value.__enter__ = MagicMock(return_value=mock_session)
            mock_client.return_value.__exit__ = MagicMock(return_value=False)
            mock_session.get.return_value = _503()

            with pytest.raises(ServiceUnavailableException):
                _run(api, "domain_profile", "example.com")

        assert mock_session.get.call_count == 4

    def test_max_retries_0_raises_immediately_no_sleep(self):
        """max_retries=0 raises immediately after 1 request; time.sleep is not called."""
        api = _api(max_retries=0)
        api.domains._rate_limiter.limits_set = True

        with (
            patch("domaintools.base_results.Client") as mock_client,
            patch("domaintools.base_results.time.sleep") as mock_sleep,
        ):
            mock_session = MagicMock()
            mock_client.return_value.__enter__ = MagicMock(return_value=mock_session)
            mock_client.return_value.__exit__ = MagicMock(return_value=False)
            mock_session.get.return_value = _503()

            with pytest.raises(ServiceUnavailableException):
                _run(api, "domain_profile", "example.com")

        assert mock_session.get.call_count == 1
        mock_sleep.assert_not_called()

    def test_rate_limit_false_raises_immediately_no_sleep(self):
        """rate_limit=False means no pacing and no retries; 503 raises after 1 request."""
        api = _api(rate_limit=False, max_retries=5)

        with (
            patch("domaintools.base_results.Client") as mock_client,
            patch("domaintools.base_results.time.sleep") as mock_sleep,
        ):
            mock_session = MagicMock()
            mock_client.return_value.__enter__ = MagicMock(return_value=mock_session)
            mock_client.return_value.__exit__ = MagicMock(return_value=False)
            mock_session.get.return_value = _503()

            with pytest.raises(ServiceUnavailableException):
                _run(api, "domain_profile", "example.com")

        assert mock_session.get.call_count == 1
        mock_sleep.assert_not_called()


class TestAccountInformationNoRetry:
    """account-information 503 is never retried inside _get_results()."""

    def test_account_information_503_no_retry(self):
        """503 for account-information product raises immediately without retry."""
        from domaintools.base_results import Results
        from domaintools.clients.base import BaseClient
        from domaintools.auth.dt_auth import DTAuth

        auth = DTAuth("u", "k")
        client = BaseClient(auth, max_retries=5)
        client._rate_limiter.limits_set = True

        mock_api = client

        with (
            patch("domaintools.base_results.Client") as mock_client,
            patch("domaintools.base_results.time.sleep") as mock_sleep,
        ):
            mock_session = MagicMock()
            mock_client.return_value.__enter__ = MagicMock(return_value=mock_session)
            mock_client.return_value.__exit__ = MagicMock(return_value=False)
            mock_session.get.return_value = _503()

            r = Results(mock_api, "account-information", "https://api.domaintools.com/v1/account")
            with pytest.raises(ServiceUnavailableException):
                r.data()

        assert mock_session.get.call_count == 1
        mock_sleep.assert_not_called()


class TestRetryAfterHeader:
    """_retry_delay reads Retry-After header and caps at 300s."""

    def test_retry_after_integer_seconds_used(self):
        """Retry-After: 7 makes the retry sleep for 7 seconds."""
        api = _api(max_retries=1, retry_delay=60.0)
        api.domains._rate_limiter.limits_set = True

        responses = [_503(headers={"Retry-After": "7"}), _ok()]
        idx = iter(responses)

        with (
            patch("domaintools.base_results.Client") as mock_client,
            patch("domaintools.base_results.time.sleep") as mock_sleep,
        ):
            mock_session = MagicMock()
            mock_client.return_value.__enter__ = MagicMock(return_value=mock_session)
            mock_client.return_value.__exit__ = MagicMock(return_value=False)
            mock_session.get.side_effect = lambda **kw: next(idx)

            _run(api, "domain_profile", "example.com")

        mock_sleep.assert_called_once_with(7.0)

    def test_retry_after_capped_at_300(self):
        """Retry-After: 9999 is capped at 300 seconds."""
        api = _api(max_retries=1)
        api.domains._rate_limiter.limits_set = True

        responses = [_503(headers={"Retry-After": "9999"}), _ok()]
        idx = iter(responses)

        with (
            patch("domaintools.base_results.Client") as mock_client,
            patch("domaintools.base_results.time.sleep") as mock_sleep,
        ):
            mock_session = MagicMock()
            mock_client.return_value.__enter__ = MagicMock(return_value=mock_session)
            mock_client.return_value.__exit__ = MagicMock(return_value=False)
            mock_session.get.side_effect = lambda **kw: next(idx)

            _run(api, "domain_profile", "example.com")

        mock_sleep.assert_called_once_with(300.0)

    def test_missing_retry_after_uses_retry_delay(self):
        """Missing Retry-After header falls back to api.retry_delay."""
        api = _api(max_retries=1, retry_delay=42.0)
        api.domains._rate_limiter.limits_set = True

        responses = [_503(), _ok()]
        idx = iter(responses)

        with (
            patch("domaintools.base_results.Client") as mock_client,
            patch("domaintools.base_results.time.sleep") as mock_sleep,
        ):
            mock_session = MagicMock()
            mock_client.return_value.__enter__ = MagicMock(return_value=mock_session)
            mock_client.return_value.__exit__ = MagicMock(return_value=False)
            mock_session.get.side_effect = lambda **kw: next(idx)

            _run(api, "domain_profile", "example.com")

        mock_sleep.assert_called_once_with(42.0)


class TestNon503NoRetry:
    """Non-503 status codes are not retried."""

    @pytest.mark.parametrize("code", [400, 401, 500])
    def test_non_503_raises_without_retry(self, code):
        """Non-503 error responses are not retried; _make_request is called once."""
        api = _api(max_retries=5)
        api.domains._rate_limiter.limits_set = True

        with (
            patch("domaintools.base_results.Client") as mock_client,
            patch("domaintools.base_results.time.sleep") as mock_sleep,
        ):
            mock_session = MagicMock()
            mock_client.return_value.__enter__ = MagicMock(return_value=mock_session)
            mock_client.return_value.__exit__ = MagicMock(return_value=False)
            mock_session.get.return_value = _make_resp(code)

            with pytest.raises(Exception):
                _run(api, "domain_profile", "example.com")

        assert mock_session.get.call_count == 1
        mock_sleep.assert_not_called()
