"""Tests for domaintools.clients.feeds — auth mode, product routing, endpoint/source."""

from unittest.mock import MagicMock

import pytest

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.feeds import FeedsAPI
from domaintools.constants import RTTF_PRODUCTS_LIST
from domaintools.results import FeedsResults


@pytest.fixture
def auth():
    return DTAuth("test_user", "test_key")


@pytest.fixture
def client(auth):
    c = FeedsAPI(auth)
    c._results = MagicMock(name="_results")
    return c


# (method, product_prefix, slug, has_csv_branch, download_has_page_prefix)
FEEDS = [
    ("nod", "newly-observed-domains-feed", "nod", True, False),
    ("nad", "newly-active-domains-feed", "nad", True, False),
    ("noh", "newly-observed-hosts-feed", "noh", True, False),
    ("domainrdap", "domain-registration-data-access-protocol-feed", "domainrdap", False, False),
    ("domaindiscovery", "real-time-domain-discovery-feed", "domaindiscovery", True, False),
    ("domain_risk", "real-time-domain-risk", "domainrisk", True, True),
    ("domainhotlist", "real-time-domain-hotlist", "domainhotlist", True, True),
    ("iphotlist", "real-time-ip-hotlist", "iphotlist", True, True),
    ("iprisk", "real-time-ip-risk", "iprisk", True, True),
]


class TestFeedsAPIAuthMode:
    """FeedsAPI defaults to HEADER auth."""

    def test_default_auth_mode(self, auth):
        """FeedsAPI uses HEADER auth mode by default when no auth_mode is specified."""
        assert FeedsAPI(auth).auth_mode == AuthMode.HEADER

    def test_hmac_override(self, auth):
        """FeedsAPI accepts an explicit HMAC auth_mode override."""
        c = FeedsAPI(auth, auth_mode=AuthMode.HMAC)
        assert c.auth_mode == AuthMode.HMAC


class TestFeedsRoutingMatrix:
    """Table-driven routing tests for all nine feed methods."""

    @pytest.mark.parametrize("method,prefix,slug,has_csv,dl_paging", FEEDS)
    def test_default_endpoint_is_feed(self, client, method, prefix, slug, has_csv, dl_paging):
        """Omitting endpoint defaults to the live feed path with FeedsResults cls and no endpoint kwarg forwarded."""
        getattr(client, method)(after=-60)
        args = client._results.call_args[0]
        call_kwargs = client._results.call_args[1]
        assert args[0] == f"{prefix}-(api)"
        assert args[1] == f"v1/feed/{slug}/"
        assert call_kwargs["cls"] is FeedsResults
        assert call_kwargs["response_path"] == ()
        assert "endpoint" not in call_kwargs

    @pytest.mark.parametrize("method,prefix,slug,has_csv,dl_paging", FEEDS)
    def test_feed_product_id_is_rttf(self, client, method, prefix, slug, has_csv, dl_paging):
        """Product ID passed to _results is always a member of RTTF_PRODUCTS_LIST."""
        getattr(client, method)(after=-60)
        args = client._results.call_args[0]
        assert args[0] in RTTF_PRODUCTS_LIST

    @pytest.mark.parametrize("method,prefix,slug,has_csv,dl_paging", FEEDS)
    def test_explicit_feed_endpoint(self, client, method, prefix, slug, has_csv, dl_paging):
        """Passing endpoint='feed' still routes to the live feed path and forwards sessionID."""
        getattr(client, method)(endpoint="feed", sessionID="s1")
        args = client._results.call_args[0]
        call_kwargs = client._results.call_args[1]
        assert args[1] == f"v1/feed/{slug}/"
        assert call_kwargs["sessionID"] == "s1"

    @pytest.mark.parametrize("method,prefix,slug,has_csv,dl_paging", FEEDS)
    def test_download_endpoint(self, client, method, prefix, slug, has_csv, dl_paging):
        """endpoint='download' routes to the S3 download path, uses (s3) product ID, and omits FeedsResults cls."""
        getattr(client, method)(endpoint="download", limit=5)
        args = client._results.call_args[0]
        call_kwargs = client._results.call_args[1]
        assert args[0] == f"{prefix}-(s3)"
        assert args[1] == f"v1/download/{slug}/"
        assert call_kwargs["response_path"] == ("response",)
        assert "cls" not in call_kwargs
        assert call_kwargs["limit"] == 5
        assert args[0] in RTTF_PRODUCTS_LIST

    @pytest.mark.parametrize("method,prefix,slug,has_csv,dl_paging", FEEDS)
    def test_download_drops_feed_only_kwargs(self, client, method, prefix, slug, has_csv, dl_paging):
        """Feed-only params (sessionID, after, top) are stripped before forwarding to the download endpoint."""
        getattr(client, method)(endpoint="download", sessionID="s1", after=-60, top=10)
        call_kwargs = client._results.call_args[1]
        assert "sessionID" not in call_kwargs
        assert "after" not in call_kwargs
        assert "top" not in call_kwargs

    @pytest.mark.parametrize("method,prefix,slug,has_csv,dl_paging", FEEDS)
    def test_download_page_prefix(self, client, method, prefix, slug, has_csv, dl_paging):
        """page and prefix are forwarded only for feeds that support download paging (dl_paging=True)."""
        getattr(client, method)(endpoint="download", limit=1, page=2, prefix="2026-08-")
        call_kwargs = client._results.call_args[1]
        if dl_paging:
            assert call_kwargs["page"] == 2
            assert call_kwargs["prefix"] == "2026-08-"
        else:
            assert "page" not in call_kwargs
            assert "prefix" not in call_kwargs

    @pytest.mark.parametrize("method,prefix,slug,has_csv,dl_paging", FEEDS)
    def test_headers_dropped_for_jsonl(self, client, method, prefix, slug, has_csv, dl_paging):
        """headers=True is stripped for JSONL-only feeds (has_csv=False) but kept for CSV-capable feeds."""
        getattr(client, method)(after=-60, headers=True)
        call_kwargs = client._results.call_args[1]
        if has_csv:
            assert "headers" not in call_kwargs
        else:
            assert call_kwargs["headers"] is True

    @pytest.mark.parametrize("method,prefix,slug,has_csv,dl_paging", FEEDS)
    def test_headers_kept_for_csv(self, client, method, prefix, slug, has_csv, dl_paging):
        """headers=True is preserved when output_format='csv' for feeds that have a CSV branch."""
        if not has_csv:
            pytest.skip("domainrdap has no csv branch")
        getattr(client, method)(after=-60, output_format="csv", headers=True)
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["headers"] is True
        assert call_kwargs["output_format"] == "csv"

    @pytest.mark.parametrize("method,prefix,slug,has_csv,dl_paging", FEEDS)
    def test_feed_requires_time_param(self, client, method, prefix, slug, has_csv, dl_paging):
        """Calling a feed method without sessionID, after, or before raises ValueError before any HTTP call."""
        with pytest.raises(ValueError, match="sessionID or after or before"):
            getattr(client, method)()
        client._results.assert_not_called()

    @pytest.mark.parametrize("method,prefix,slug,has_csv,dl_paging", FEEDS)
    def test_download_rejects_csv(self, client, method, prefix, slug, has_csv, dl_paging):
        """Requesting CSV output on the download endpoint raises ValueError since S3 files are not CSV."""
        with pytest.raises(ValueError, match="csv format is not available"):
            getattr(client, method)(endpoint="download", output_format="csv")


class TestFeedsNod:
    """nod() picks correct product id and result class based on endpoint."""

    def test_feed_endpoint_uses_feeds_results(self, client):
        """nod() feed endpoint passes FeedsResults as the cls kwarg for streaming support."""
        client.nod(sessionID="s1", after=-60)
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["cls"] is FeedsResults

    def test_download_endpoint_omits_feeds_results_cls(self, client):
        """nod() download endpoint does not set cls so the default Results class is used."""
        client.nod(endpoint="download", limit=10)
        call_kwargs = client._results.call_args[1]
        assert "cls" not in call_kwargs

    def test_product_id_contains_api_for_feed(self, client):
        """nod() feed endpoint product ID includes '(api)' suffix."""
        client.nod(sessionID="s1", after=-60)
        args = client._results.call_args[0]
        assert "(api)" in args[0]

    def test_product_id_contains_s3_for_download(self, client):
        """nod() download endpoint product ID includes '(s3)' suffix."""
        client.nod(endpoint="download")
        args = client._results.call_args[0]
        assert "(s3)" in args[0]

    def test_missing_session_params_raises(self, client):
        """nod() raises ValueError when none of sessionID, after, or before are provided."""
        with pytest.raises(ValueError, match="sessionID or after or before"):
            client.nod()


class TestFeedsNad:
    """nad() routes to the nad path."""

    def test_feed_path(self, client):
        """nad() feed endpoint URL contains 'nad' slug."""
        client.nad(sessionID="s1", after=-60)
        args = client._results.call_args[0]
        assert "nad" in args[1]

    def test_download_path(self, client):
        """nad() download endpoint URL contains 'download'."""
        client.nad(endpoint="download")
        args = client._results.call_args[0]
        assert "download" in args[1]


class TestFeedsDomainRdap:
    """domainrdap() routes to domainrdap path; no CSV handling."""

    def test_feed_path(self, client):
        """domainrdap() feed endpoint URL contains 'domainrdap' slug."""
        client.domainrdap(sessionID="s1", after=-60)
        args = client._results.call_args[0]
        assert "domainrdap" in args[1]


class TestFeedsNoh:
    """noh() routes to noh path."""

    def test_feed_path(self, client):
        """noh() feed endpoint URL contains 'noh' slug."""
        client.noh(sessionID="s1", after=-60)
        args = client._results.call_args[0]
        assert "noh" in args[1]


class TestFeedsAuth:
    """Auth mode is independent per-client regardless of call order."""

    def test_realtime_domain_risk_deprecated_alias(self, auth):
        """realtime_domain_risk() emits DeprecationWarning and delegates to domain_risk()."""
        import pytest
        from unittest.mock import MagicMock

        client = FeedsAPI(auth)
        client.domain_risk = MagicMock(return_value="sentinel")

        with pytest.warns(DeprecationWarning, match="realtime_domain_risk"):
            result = client.realtime_domain_risk(after=-60)

        client.domain_risk.assert_called_once_with(after=-60)
        assert result == "sentinel"

    def test_feeds_client_is_header_regardless_of_domain_call_order(self, auth):
        """FeedsAPI auth mode stays HEADER even when a DomainsAPI instance shares the same RateLimiter."""
        from domaintools.clients.domains import DomainsAPI

        rl = __import__("domaintools.clients.base", fromlist=["RateLimiter"]).RateLimiter()
        domains = DomainsAPI(auth, rate_limiter=rl)
        feeds = FeedsAPI(auth, rate_limiter=rl)
        assert domains.auth_mode == AuthMode.HEADER
        assert feeds.auth_mode == AuthMode.HEADER


class TestFeedsRateLimit:
    """FeedsResults respects rate limiting when rate_limit=True."""

    def test_default_rate_limit_is_false(self, auth):
        """FeedsAPI defaults to rate_limit=False without explicit argument."""
        assert FeedsAPI(auth).rate_limit is False

    def test_rate_limit_true_override(self, auth):
        """FeedsAPI accepts explicit rate_limit=True."""
        assert FeedsAPI(auth, rate_limit=True).rate_limit is True

    def test_rate_limit_false_skips_wait(self, auth):
        """No sleep is called when rate_limit=False (default)."""
        from unittest.mock import MagicMock, patch
        from domaintools.results import FeedsResults

        client = FeedsAPI(auth, rate_limit=False)
        feeds_result = FeedsResults(
            client,
            "newly-observed-domains-feed-(api)",
            "https://api.domaintools.com/v1/feed/nod/",
            after=-60,
        )
        client._rate_limiter.limits = {
            "newly-observed-domains-feed-(api)": {
                "interval": __import__("datetime").timedelta(seconds=3),
                "last_scheduled": __import__("datetime").datetime.now(),
            }
        }

        with patch("domaintools.results.time.sleep") as mock_sleep, \
             patch.object(feeds_result, "_get_session_params_and_headers", return_value={"headers": {}, "parameters": {}}), \
             patch("domaintools.results.httpx.stream") as mock_stream:
            mock_stream.return_value.__enter__ = MagicMock(return_value=MagicMock(status_code=200, iter_lines=MagicMock(return_value=iter([]))))
            mock_stream.return_value.__exit__ = MagicMock(return_value=False)
            list(feeds_result._make_request())

        mock_sleep.assert_not_called()

    def test_rate_limit_true_sleeps_before_stream(self, auth):
        """sleep() is called with the wait time when rate_limit=True and interval is set."""
        from unittest.mock import MagicMock, patch, call
        from domaintools.results import FeedsResults
        import datetime

        client = FeedsAPI(auth, rate_limit=True)
        past = datetime.datetime.now() - datetime.timedelta(seconds=2)
        client._rate_limiter.limits = {
            "newly-observed-domains-feed-(api)": {
                "interval": datetime.timedelta(seconds=3),
                "last_scheduled": past,
            }
        }
        client._rate_limiter.limits_set = True

        feeds_result = FeedsResults(
            client,
            "newly-observed-domains-feed-(api)",
            "https://api.domaintools.com/v1/feed/nod/",
            after=-60,
        )

        with patch("domaintools.results.time.sleep") as mock_sleep, \
             patch.object(feeds_result, "_get_session_params_and_headers", return_value={"headers": {}, "parameters": {}}), \
             patch("domaintools.results.httpx.stream") as mock_stream:
            mock_stream.return_value.__enter__ = MagicMock(return_value=MagicMock(status_code=200, iter_lines=MagicMock(return_value=iter([]))))
            mock_stream.return_value.__exit__ = MagicMock(return_value=False)
            list(feeds_result._make_request())

        mock_sleep.assert_called_once()
        sleep_arg = mock_sleep.call_args[0][0]
        assert 0 < sleep_arg <= 1.5
