"""Unit tests for rate-limit interval calculation in BaseClient._rate_limit().

Covers the fix: zero/null fallback and max(per_minute, per_hour) interval selection.
All tests create a local API with rate_limit=True and mock the account info HTTP response.
No VCR cassettes; no real sleeping.
"""

import json
import pytest
from datetime import timedelta
from unittest.mock import patch, MagicMock

from domaintools import API


def _mock_account_response(products):
    """Return a mock httpx Response for /v1/account with the given product list."""
    body = json.dumps({"response": {"products": products}})
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = json.loads(body)
    mock_resp.text = body
    return mock_resp


def _api_with_limits(products):
    """Create an API with rate_limit=True and pre-populated limits from products."""
    api = API("testuser", "testkey", rate_limit=True, rate_limit_headroom=1.0)
    mock_resp = _mock_account_response(products)

    with patch("domaintools.base_results.Results._make_request", return_value=mock_resp):
        # trigger _rate_limit() by calling _results() for a non-account product
        result = api.domain_profile("example.com")
        result.data()  # fetches account info then the product

    return api


def test_per_minute_only_sets_correct_interval():
    """When per_hour_limit is null, interval = 60 / per_minute_limit."""
    api = API("testuser", "testkey", rate_limit=True, rate_limit_headroom=1.0)
    products = [{"id": "domain-profile", "per_minute_limit": "30", "per_hour_limit": None}]
    mock_resp = _mock_account_response(products)

    with patch("domaintools.base_results.Results._make_request", return_value=mock_resp):
        api.domain_profile("example.com").data()

    assert "domain-profile" in api.limits
    assert api.limits["domain-profile"]["interval"] == timedelta(seconds=60 / 30)


def test_per_hour_more_restrictive_takes_precedence():
    """When per_hour_limit is more restrictive, max() picks it."""
    api = API("testuser", "testkey", rate_limit=True, rate_limit_headroom=1.0)
    # per_minute gives 2s interval, per_hour gives 3600s — max should be 3600s
    products = [{"id": "domain-profile", "per_minute_limit": "30", "per_hour_limit": "1"}]
    mock_resp = _mock_account_response(products)

    with patch("domaintools.base_results.Results._make_request", return_value=mock_resp):
        api.domain_profile("example.com").data()

    assert api.limits["domain-profile"]["interval"] == timedelta(seconds=3600)


def test_per_minute_more_restrictive_takes_precedence():
    """When per_minute_limit is more restrictive, max() picks it."""
    api = API("testuser", "testkey", rate_limit=True, rate_limit_headroom=1.0)
    # per_minute gives 60s interval (1/min), per_hour gives 6s (600/hr) — max = 60s
    products = [{"id": "domain-profile", "per_minute_limit": "1", "per_hour_limit": "600"}]
    mock_resp = _mock_account_response(products)

    with patch("domaintools.base_results.Results._make_request", return_value=mock_resp):
        api.domain_profile("example.com").data()

    assert api.limits["domain-profile"]["interval"] == timedelta(seconds=60)


def test_per_hour_only_sets_correct_interval():
    """When per_minute_limit is null, interval = 3600 / per_hour_limit."""
    api = API("testuser", "testkey", rate_limit=True, rate_limit_headroom=1.0)
    products = [{"id": "domain-profile", "per_minute_limit": None, "per_hour_limit": "60"}]
    mock_resp = _mock_account_response(products)

    with patch("domaintools.base_results.Results._make_request", return_value=mock_resp):
        api.domain_profile("example.com").data()

    assert api.limits["domain-profile"]["interval"] == timedelta(seconds=3600 / 60)


def test_zero_per_minute_treated_as_null():
    """per_minute_limit=0 means no access; treated as None, not 60/0."""
    api = API("testuser", "testkey", rate_limit=True, rate_limit_headroom=1.0)
    products = [{"id": "domain-profile", "per_minute_limit": "0", "per_hour_limit": None}]
    mock_resp = _mock_account_response(products)

    with patch("domaintools.base_results.Results._make_request", return_value=mock_resp):
        api.domain_profile("example.com").data()

    # both limits are falsy — product is skipped (no interval entry)
    assert "domain-profile" not in api.limits


def test_zero_per_hour_treated_as_null():
    """per_hour_limit=0 is treated as None (no hourly limit configured)."""
    api = API("testuser", "testkey", rate_limit=True, rate_limit_headroom=1.0)
    products = [{"id": "domain-profile", "per_minute_limit": "30", "per_hour_limit": "0"}]
    mock_resp = _mock_account_response(products)

    with patch("domaintools.base_results.Results._make_request", return_value=mock_resp):
        api.domain_profile("example.com").data()

    # only per_minute contributes
    assert api.limits["domain-profile"]["interval"] == timedelta(seconds=60 / 30)


def test_both_null_skips_product():
    """When both limits are null the product is not rate-limited."""
    api = API("testuser", "testkey", rate_limit=True, rate_limit_headroom=1.0)
    products = [{"id": "domain-profile", "per_minute_limit": None, "per_hour_limit": None}]
    mock_resp = _mock_account_response(products)

    with patch("domaintools.base_results.Results._make_request", return_value=mock_resp):
        api.domain_profile("example.com").data()

    assert "domain-profile" not in api.limits


def test_missing_keys_do_not_raise():
    """Products that lack per_minute_limit / per_hour_limit keys entirely are skipped."""
    api = API("testuser", "testkey", rate_limit=True, rate_limit_headroom=1.0)
    products = [{"id": "domain-profile"}]
    mock_resp = _mock_account_response(products)

    with patch("domaintools.base_results.Results._make_request", return_value=mock_resp):
        api.domain_profile("example.com").data()

    assert "domain-profile" not in api.limits


def test_multiple_products_each_get_correct_interval():
    """Each product gets its own independently computed interval."""
    api = API("testuser", "testkey", rate_limit=True, rate_limit_headroom=1.0)
    products = [
        {"id": "domain-profile", "per_minute_limit": "120", "per_hour_limit": None},
        {"id": "whois", "per_minute_limit": "30", "per_hour_limit": "10"},
    ]
    mock_resp = _mock_account_response(products)

    with patch("domaintools.base_results.Results._make_request", return_value=mock_resp):
        api.domain_profile("example.com").data()

    assert api.limits["domain-profile"]["interval"] == timedelta(seconds=60 / 120)
    assert api.limits["whois"]["interval"] == timedelta(seconds=max(60 / 30, 3600 / 10))
