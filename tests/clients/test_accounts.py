"""Tests for domaintools.clients.accounts."""

from unittest.mock import MagicMock

import pytest

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.accounts import AccountsAPI


@pytest.fixture
def auth():
    return DTAuth("test_user", "test_key")


@pytest.fixture
def client(auth):
    c = AccountsAPI(auth)
    c._results = MagicMock(name="_results")
    return c


class TestAccountsAPIAuthMode:
    """AccountsAPI defaults to HEADER."""

    def test_default_auth_mode(self, auth):
        assert AccountsAPI(auth).auth_mode == AuthMode.HEADER


class TestAccountInformation:
    """account_information() routes to /v1/account."""

    def test_product_and_path(self, client):
        client.account_information()
        client._results.assert_called_once_with(
            "account-information", "/v1/account", items_path=("products",)
        )


class TestAvailableApiCalls:
    """available_api_calls() uses METHOD_REGISTRY and filters by entitlements."""

    def test_returns_sorted_list(self, client):
        product_mock = MagicMock()
        product_mock.__iter__ = MagicMock(
            return_value=iter([{"id": "domain-search", "per_minute_limit": 100, "per_hour_limit": None}])
        )
        product_mock.__getitem__ = MagicMock(return_value=[])
        client._results.return_value = product_mock
        result = client.available_api_calls()
        assert isinstance(result, list)
        assert result == sorted(result)

    def test_includes_domain_search_when_entitled(self, client):
        product_mock = MagicMock()
        product_mock.__iter__ = MagicMock(
            return_value=iter([{"id": "domain-search", "per_minute_limit": 100, "per_hour_limit": None}])
        )
        client._results.return_value = product_mock
        result = client.available_api_calls()
        assert "domain_search" in result
