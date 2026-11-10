"""Tests for domaintools.clients.ips — auth mode and product routing."""

from unittest.mock import MagicMock

import pytest

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.ips import IpsAPI


@pytest.fixture
def auth():
    return DTAuth("test_user", "test_key")


@pytest.fixture
def client(auth):
    c = IpsAPI(auth)
    c._results = MagicMock(name="_results")
    return c


class TestIpsAPIAuthMode:
    """IpsAPI defaults to HEADER auth."""

    def test_default_auth_mode(self, auth):
        assert IpsAPI(auth).auth_mode == AuthMode.HEADER


class TestIpsAPIRouting:
    """Each method calls _results with the correct product id and path."""

    def test_host_domains(self, client):
        client.host_domains(ip="1.2.3.4", limit=10)
        client._results.assert_called_once_with("reverse-ip", "/v1/1.2.3.4/host-domains", limit=10)

    def test_ip_monitor_items_path(self, client):
        client.ip_monitor("1.2.3.4")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["items_path"] == ("alerts",)

    def test_reverse_ip_whois_both_query_and_ip_raises(self, client):
        with pytest.raises(ValueError, match="not both"):
            client.reverse_ip_whois(query="foo", ip="1.2.3.4")

    def test_reverse_ip_whois_neither_raises(self, client):
        with pytest.raises(ValueError, match="not both"):
            client.reverse_ip_whois()

    def test_reverse_ip_whois_with_ip(self, client):
        client.reverse_ip_whois(ip="1.2.3.4")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["ip"] == "1.2.3.4"
        assert call_kwargs["items_path"] == ("records",)
