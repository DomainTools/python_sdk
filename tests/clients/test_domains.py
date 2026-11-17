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
    """DomainsAPI defaults to HEADER auth."""

    def test_default_auth_mode(self, auth):
        """DomainsAPI uses HEADER auth mode by default."""
        c = DomainsAPI(auth)
        assert c.auth_mode == AuthMode.HEADER

    def test_auth_mode_override(self, auth):
        """auth_mode constructor arg overrides the default HEADER mode."""
        c = DomainsAPI(auth, auth_mode=AuthMode.PLAIN_KEY)
        assert c.auth_mode == AuthMode.PLAIN_KEY


class TestDomainsAPIRouting:
    """Each method calls _results with the correct product id and path."""

    def test_whois(self, client):
        """whois() calls _results with the whois product id and correct URL path."""
        client.whois("example.com")
        client._results.assert_called_once_with("whois", "/v1/example.com/whois")

    def test_parsed_whois(self, client):
        """parsed_whois() calls _results with ParsedWhois class and correct path."""
        from domaintools.results import ParsedWhois

        client.parsed_whois("example.com")
        client._results.assert_called_once_with(
            "parsed-whois", "/v1/example.com/whois/parsed", cls=ParsedWhois
        )

    def test_domain_profile(self, client):
        """domain_profile() calls _results with domain-profile product id and domain path."""
        client.domain_profile("example.com")
        client._results.assert_called_once_with("domain-profile", "/v1/example.com")

    def test_domain_search_passes_items_path(self, client):
        """domain_search() sets items_path to ('results',) for pagination."""
        client.domain_search("test")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["items_path"] == ("results",)

    def test_reverse_ip(self, client):
        """reverse_ip() passes limit kwarg through to _results."""
        client.reverse_ip(domain="example.com", limit=5)
        client._results.assert_called_once_with("reverse-ip", "/v1/example.com/reverse-ip", limit=5)

    def test_risk_uses_reputation_class(self, client):
        """risk() passes Reputation as the result class."""
        from domaintools.results import Reputation

        client.risk("example.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["cls"] is Reputation

    def test_reputation_uses_reputation_class(self, client):
        """reputation() passes Reputation as the result class."""
        from domaintools.results import Reputation

        client.reputation("example.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["cls"] is Reputation

    def test_hosting_history_uses_grouped_iterable(self, client):
        """hosting_history() passes GroupedIterable as the result class."""
        from domaintools.results import GroupedIterable

        client.hosting_history("example.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["cls"] is GroupedIterable

    def test_brand_monitor_delimited_query(self, client):
        """brand_monitor() joins a list of terms with pipe delimiter."""
        client.brand_monitor(["foo", "bar"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["query"] == "foo|bar"

    def test_registrant_monitor_delimited(self, client):
        """registrant_monitor() joins a list of terms with pipe delimiter."""
        client.registrant_monitor(["term1", "term2"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["query"] == "term1|term2"


class TestDomainsPagination:
    """Pagination and remaining routing tests to reach 100% on domains.py."""

    def test_domain_search_default_page(self, client):
        """domain_search() defaults to page 1 and routes to /v2/domain-search."""
        client.domain_search("test")
        call_kwargs = client._results.call_args[1]
        args = client._results.call_args[0]
        assert call_kwargs["page"] == 1
        assert args[0] == "domain-search"
        assert args[1] == "/v2/domain-search"

    def test_domain_search_explicit_page(self, client):
        """domain_search() forwards an explicit page number to _results."""
        client.domain_search("test", page=3)
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["page"] == 3

    def test_domain_search_query_space_delimited(self, client):
        """domain_search() joins query list with spaces and exclude_query list with pipe."""
        client.domain_search(["foo", "bar"], exclude_query=["baz"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["query"] == "foo bar"
        assert call_kwargs["exclude_query"] == "baz"

    def test_domain_search_defaults(self, client):
        """domain_search() uses expected default values for all filter params."""
        client.domain_search("test")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["max_length"] == 25
        assert call_kwargs["min_length"] == 2
        assert call_kwargs["has_hyphen"] is True
        assert call_kwargs["has_number"] is True
        assert call_kwargs["active_only"] is False
        assert call_kwargs["deleted_only"] is False
        assert call_kwargs["anchor_left"] is False
        assert call_kwargs["anchor_right"] is False
        assert call_kwargs["exclude_query"] == ""

    def test_name_server_monitor_default_page(self, client):
        """name_server_monitor() defaults to page 1, days_back 0, and correct path and items_path."""
        client.name_server_monitor("dynect.net")
        args = client._results.call_args[0]
        call_kwargs = client._results.call_args[1]
        assert args[0] == "name-server-monitor"
        assert args[1] == "/v1/name-server-monitor"
        assert call_kwargs["page"] == 1
        assert call_kwargs["days_back"] == 0
        assert call_kwargs["query"] == "dynect.net"
        assert call_kwargs["items_path"] == ("alerts",)

    def test_name_server_monitor_explicit_page(self, client):
        """name_server_monitor() forwards explicit page and days_back values."""
        client.name_server_monitor("dynect.net", page=4, days_back=7)
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["page"] == 4
        assert call_kwargs["days_back"] == 7

    def test_domain_history_routing_and_defaults(self, client):
        """domain_history() routes to /v1/domain-history and sends None for all optional params."""
        client.domain_history("example.com")
        args = client._results.call_args[0]
        call_kwargs = client._results.call_args[1]
        assert args[0] == "domain-history"
        assert args[1] == "/v1/domain-history"
        assert call_kwargs["domain"] == "example.com"
        assert call_kwargs["items_path"] == ("changes",)
        assert call_kwargs["include_fields"] is None
        assert call_kwargs["exclude_fields"] is None
        assert call_kwargs["page_size"] is None
        assert call_kwargs["offset"] is None
        assert call_kwargs["next"] is None
        assert call_kwargs["parsed_whois"] is None
        assert call_kwargs["parsed_domain_rdap"] is None

    def test_domain_history_pagination_and_parsed_params(self, client):
        """domain_history() forwards include_fields, pagination, and parsed-output flags to _results."""
        client.domain_history(
            "example.com",
            include_fields="ip,registrar",
            page_size=10,
            offset=20,
            next=True,
            parsed_whois=True,
            parsed_domain_rdap=True,
        )
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["include_fields"] == "ip,registrar"
        assert call_kwargs["page_size"] == 10
        assert call_kwargs["offset"] == 20
        assert call_kwargs["next"] is True
        assert call_kwargs["parsed_whois"] is True
        assert call_kwargs["parsed_domain_rdap"] is True

    def test_domain_history_exclude_fields(self, client):
        """domain_history() forwards exclude_fields kwarg to _results."""
        client.domain_history("example.com", exclude_fields="all_ssl")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["exclude_fields"] == "all_ssl"

    def test_reverse_name_server(self, client):
        """reverse_name_server() builds the name-server-domains path and sets items_path."""
        client.reverse_name_server("ns1.example.com", limit=5)
        client._results.assert_called_once_with(
            "reverse-name-server",
            "/v1/ns1.example.com/name-server-domains",
            items_path=("primary_domains",),
            limit=5,
        )

    def test_reverse_whois_defaults_and_delimiting(self, client):
        """reverse_whois() joins terms with pipe and fills scope, mode, and exclude defaults."""
        client.reverse_whois(["a", "b"])
        client._results.assert_called_once_with(
            "reverse-whois",
            "/v1/reverse-whois",
            terms="a|b",
            exclude="",
            scope="current",
            mode="purchase",
        )

    def test_whois_history(self, client):
        """whois_history() forwards all params and sets items_path to ('history',)."""
        client.whois_history("example.com", mode="list", sort="date_desc", offset=10, limit=5)
        client._results.assert_called_once_with(
            "whois-history",
            "/v1/example.com/whois/history",
            mode="list",
            sort="date_desc",
            offset=10,
            limit=5,
            items_path=("history",),
        )

    def test_risk_evidence(self, client):
        """risk_evidence() routes to /v1/risk/evidence/ with domain param and correct items_path."""
        client.risk_evidence("example.com")
        client._results.assert_called_once_with(
            "risk-evidence",
            "/v1/risk/evidence/",
            items_path=("components",),
            domain="example.com",
        )


class TestDomainsInputValidation:
    """Bad domain inputs are rejected with ValueError before any URL is built."""

    def test_whois_rejects_traversal(self, client):
        with pytest.raises(ValueError, match="path separator"):
            client.whois("../admin")

    def test_whois_rejects_url_scheme(self, client):
        with pytest.raises(ValueError, match="URL"):
            client.whois("https://example.com")

    def test_whois_rejects_query_string(self, client):
        with pytest.raises(ValueError, match="URL structural"):
            client.whois("example.com?foo=bar")

    def test_whois_rejects_fragment(self, client):
        with pytest.raises(ValueError, match="URL structural"):
            client.whois("example.com#section")

    def test_whois_rejects_userinfo(self, client):
        with pytest.raises(ValueError, match="URL structural"):
            client.whois("user@example.com")

    def test_domain_profile_rejects_traversal(self, client):
        with pytest.raises(ValueError, match="path separator"):
            client.domain_profile("../admin")

    def test_whois_history_rejects_traversal(self, client):
        with pytest.raises(ValueError, match="path separator"):
            client.whois_history("../../secret")

    def test_hosting_history_rejects_traversal(self, client):
        with pytest.raises(ValueError, match="path separator"):
            client.hosting_history("../evil")

    def test_parsed_whois_rejects_traversal(self, client):
        with pytest.raises(ValueError, match="path separator"):
            client.parsed_whois("../evil")

    def test_parsed_domain_rdap_rejects_traversal(self, client):
        with pytest.raises(ValueError, match="path separator"):
            client.parsed_domain_rdap("../evil")

    def test_reverse_ip_rejects_traversal(self, client):
        with pytest.raises(ValueError, match="path separator"):
            client.reverse_ip(domain="../evil")

    def test_reverse_name_server_rejects_traversal(self, client):
        with pytest.raises(ValueError, match="path separator"):
            client.reverse_name_server("../evil")

    def test_normal_domain_accepted(self, client):
        """Standard domain names pass through validation and are encoded correctly."""
        client.whois("example.com")
        args = client._results.call_args[0]
        assert args[1] == "/v1/example.com/whois"

    def test_ip_address_accepted(self, client):
        """Bare IP addresses are valid inputs and pass through unchanged."""
        client.whois("1.2.3.4")
        args = client._results.call_args[0]
        assert args[1] == "/v1/1.2.3.4/whois"


class TestParsedResultsRouting:
    """Section D.1 routing tests for parsed WHOIS / RDAP."""

    def test_parsed_domain_rdap(self, client):
        """parsed_domain_rdap() routes to the RDAP parsed path with ParsedDomainRdap class."""
        from domaintools.results import ParsedDomainRdap

        client.parsed_domain_rdap("example.com")
        client._results.assert_called_once_with(
            "parsed-domain-rdap",
            "/v1/example.com/rdap/parsed/",
            cls=ParsedDomainRdap,
        )

    def test_parsed_whois_forwards_kwargs(self, client):
        """parsed_whois() forwards extra kwargs like format through to _results."""
        from domaintools.results import ParsedWhois

        client.parsed_whois("example.com", format="json")
        client._results.assert_called_once_with(
            "parsed-whois",
            "/v1/example.com/whois/parsed",
            cls=ParsedWhois,
            format="json",
        )
