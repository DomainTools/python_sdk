"""Tests for domaintools.clients.feeds — auth mode, product routing, endpoint/source."""

from unittest.mock import MagicMock

import pytest

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.feeds import FeedsAPI
from domaintools.results import FeedsResults


@pytest.fixture
def auth():
    return DTAuth("test_user", "test_key")


@pytest.fixture
def client(auth):
    c = FeedsAPI(auth)
    c._results = MagicMock(name="_results")
    return c


class TestFeedsAPIAuthMode:
    """FeedsAPI defaults to HEADER auth."""

    def test_default_auth_mode(self, auth):
        assert FeedsAPI(auth).auth_mode == AuthMode.HEADER

    def test_hmac_override(self, auth):
        c = FeedsAPI(auth, auth_mode=AuthMode.HMAC)
        assert c.auth_mode == AuthMode.HMAC


class TestFeedsNod:
    """nod() picks correct product id and result class based on endpoint."""

    def test_feed_endpoint_uses_feeds_results(self, client):
        client.nod(sessionID="s1", after=-60)
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["cls"] is FeedsResults

    def test_download_endpoint_omits_feeds_results_cls(self, client):
        client.nod(endpoint="download", limit=10)
        call_kwargs = client._results.call_args[1]
        assert "cls" not in call_kwargs

    def test_product_id_contains_api_for_feed(self, client):
        client.nod(sessionID="s1", after=-60)
        args = client._results.call_args[0]
        assert "(api)" in args[0]

    def test_product_id_contains_s3_for_download(self, client):
        client.nod(endpoint="download")
        args = client._results.call_args[0]
        assert "(s3)" in args[0]

    def test_missing_session_params_raises(self, client):
        from domaintools.exceptions import ServiceException

        with pytest.raises((ValueError, Exception)):
            client.nod()


class TestFeedsNad:
    """nad() routes to the nad path."""

    def test_feed_path(self, client):
        client.nad(sessionID="s1", after=-60)
        args = client._results.call_args[0]
        assert "nad" in args[1]

    def test_download_path(self, client):
        client.nad(endpoint="download")
        args = client._results.call_args[0]
        assert "download" in args[1]


class TestFeedsDomainRdap:
    """domainrdap() routes to domainrdap path; no CSV handling."""

    def test_feed_path(self, client):
        client.domainrdap(sessionID="s1", after=-60)
        args = client._results.call_args[0]
        assert "domainrdap" in args[1]


class TestFeedsNoh:
    """noh() routes to noh path."""

    def test_feed_path(self, client):
        client.noh(sessionID="s1", after=-60)
        args = client._results.call_args[0]
        assert "noh" in args[1]


class TestFeedsAuth:
    """Auth mode is independent per-client regardless of call order."""

    def test_feeds_client_is_header_regardless_of_domain_call_order(self, auth):
        from domaintools.clients.domains import DomainsAPI

        rl = __import__("domaintools.clients.base", fromlist=["RateLimiter"]).RateLimiter()
        domains = DomainsAPI(auth, rate_limiter=rl)
        feeds = FeedsAPI(auth, rate_limiter=rl)
        assert domains.auth_mode == AuthMode.HMAC
        assert feeds.auth_mode == AuthMode.HEADER
