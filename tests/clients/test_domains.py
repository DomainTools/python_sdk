"""Tests for domaintools.clients.domains — auth mode and product routing."""

from unittest.mock import MagicMock

import pytest

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.domains import DomainsAPI


@pytest.fixture
def auth():
    return DTAuth("test_user", "test_key")


@pytest.fixture
def client(auth):
    c = DomainsAPI(auth)
    c._results = MagicMock(name="_results")
    return c


class TestDomainsAPIAuthMode:
    """DomainsAPI defaults to HMAC auth."""

    def test_default_auth_mode(self, auth):
        c = DomainsAPI(auth)
        assert c.auth_mode == AuthMode.HMAC

    def test_auth_mode_override(self, auth):
        c = DomainsAPI(auth, auth_mode=AuthMode.PLAIN_KEY)
        assert c.auth_mode == AuthMode.PLAIN_KEY


class TestDomainsAPIRouting:
    """Each method calls _results with the correct product id and path."""

    def test_whois(self, client):
        client.whois("example.com")
        client._results.assert_called_once_with("whois", "/v1/example.com/whois")

    def test_parsed_whois(self, client):
        from domaintools.results import ParsedWhois

        client.parsed_whois("example.com")
        client._results.assert_called_once_with(
            "parsed-whois", "/v1/example.com/whois/parsed", cls=ParsedWhois
        )

    def test_domain_profile(self, client):
        client.domain_profile("example.com")
        client._results.assert_called_once_with("domain-profile", "/v1/example.com")

    def test_domain_search_passes_items_path(self, client):
        client.domain_search("test")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["items_path"] == ("results",)

    def test_reverse_ip(self, client):
        client.reverse_ip(domain="example.com", limit=5)
        client._results.assert_called_once_with("reverse-ip", "/v1/example.com/reverse-ip", limit=5)

    def test_risk_uses_reputation_class(self, client):
        from domaintools.results import Reputation

        client.risk("example.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["cls"] is Reputation

    def test_reputation_uses_reputation_class(self, client):
        from domaintools.results import Reputation

        client.reputation("example.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["cls"] is Reputation

    def test_hosting_history_uses_grouped_iterable(self, client):
        from domaintools.results import GroupedIterable

        client.hosting_history("example.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["cls"] is GroupedIterable

    def test_brand_monitor_delimited_query(self, client):
        client.brand_monitor(["foo", "bar"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["query"] == "foo|bar"

    def test_registrant_monitor_delimited(self, client):
        client.registrant_monitor(["term1", "term2"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["query"] == "term1|term2"
