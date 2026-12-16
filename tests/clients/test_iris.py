"""Tests for domaintools.clients.iris — auth mode and routing."""

from datetime import date, datetime
from unittest.mock import MagicMock, patch

import pytest

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.iris import IrisAPI
from domaintools.results import CursorPaginatedResults


@pytest.fixture
def auth():
    return DTAuth("test_user", "test_key")


@pytest.fixture
def client(auth):
    c = IrisAPI(auth)
    c._results = MagicMock(name="_results")
    return c


class TestIrisAPIAuthMode:
    """IrisAPI defaults to HEADER auth."""

    def test_default_auth_mode(self, auth):
        """IrisAPI constructs with HEADER auth mode by default."""
        assert IrisAPI(auth).auth_mode == AuthMode.HEADER


class TestIrisEnrich:
    """iris_enrich() validates domains and applies post-fetch filters."""

    def test_no_domains_raises(self, client):
        """iris_enrich() raises ValueError when no domains are provided."""
        with pytest.raises(ValueError, match="One or more domains"):
            client.iris_enrich()

    def test_single_domain(self, client):
        """iris_enrich() passes a single positional domain to the domain kwarg."""
        mock_result = MagicMock()
        mock_result.__getitem__ = MagicMock(return_value=[])
        mock_result.__setitem__ = MagicMock()
        client._results.return_value = mock_result
        client.iris_enrich("example.com")
        call_kwargs = client._results.call_args[1]
        assert "example.com" in call_kwargs["domain"]

    def test_multiple_domains_joined(self, client):
        """iris_enrich() joins multiple positional domain args with a comma."""
        mock_result = MagicMock()
        mock_result.__getitem__ = MagicMock(return_value=[])
        mock_result.__setitem__ = MagicMock()
        client._results.return_value = mock_result
        client.iris_enrich("a.com", "b.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["domain"] == "a.com,b.com"

    def test_data_updated_after_date_coerced(self, client):
        """iris_enrich() coerces a date object for data_updated_after to a YYYY-MM-DD string."""
        client._results.return_value = FakeResults([])
        client.iris_enrich("e.com", data_updated_after=date(2024, 1, 2))
        assert client._results.call_args[1]["data_updated_after"] == "2024-01-02"

    def test_data_updated_after_string_passed_through(self, client):
        """iris_enrich() passes a string data_updated_after to the API unchanged."""
        client._results.return_value = FakeResults([])
        client.iris_enrich("e.com", data_updated_after="2024-01-02")
        assert client._results.call_args[1]["data_updated_after"] == "2024-01-02"

    def test_data_updated_after_none_forwarded(self, client):
        """iris_enrich() forwards None for data_updated_after without raising."""
        client._results.return_value = FakeResults([])
        client.iris_enrich("e.com", data_updated_after=None)
        assert client._results.call_args[1]["data_updated_after"] is None


class TestIrisEnrichCLI:
    """iris_enrich_cli() is the CLI-compatible variant."""

    def test_no_domains_raises(self, client):
        """iris_enrich_cli() raises ValueError when no domains kwarg is provided."""
        with pytest.raises(ValueError, match="One or more domains"):
            client.iris_enrich_cli()

    def test_list_of_domains_joined(self, client):
        """iris_enrich_cli() joins a list of domains into a comma-separated string."""
        client.iris_enrich_cli(domains=["a.com", "b.com"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["domain"] == "a.com,b.com"

    def test_single_string_domain(self, client):
        """iris_enrich_cli() passes a plain string domain through unchanged."""
        client.iris_enrich_cli(domains="a.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["domain"] == "a.com"

    def test_data_updated_after_date_coerced(self, client):
        """iris_enrich_cli() coerces a date object for data_updated_after to a YYYY-MM-DD string."""
        client.iris_enrich_cli(domains="a.com", data_updated_after=date(2024, 1, 2))
        assert client._results.call_args[1]["data_updated_after"] == "2024-01-02"


class TestIrisInvestigate:
    """iris_investigate() validates, handles irisql, and routes correctly."""

    def test_no_domains_no_kwargs_raises(self, client):
        """iris_investigate() raises ValueError when called with no domains or kwargs."""
        with pytest.raises(ValueError):
            client.iris_investigate()

    def test_irisql_bypasses_domain_requirement(self, client):
        """Passing irisql satisfies the search-term requirement without a domain."""
        mock_result = MagicMock()
        mock_result.__getitem__ = MagicMock(return_value=[])
        mock_result.__setitem__ = MagicMock()
        client._results.return_value = mock_result
        client.iris_investigate(irisql="# IrisQL-1.0\nDOMAIN contains 'phishing'")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["irisql"] == "# IrisQL-1.0\nDOMAIN contains 'phishing'"

    def test_with_domain(self, client):
        """iris_investigate() calls _results exactly once when a valid domain is given."""
        mock_result = MagicMock()
        mock_result.__getitem__ = MagicMock(return_value=[])
        mock_result.__setitem__ = MagicMock()
        client._results.return_value = mock_result
        client.iris_investigate(domains="example.com")
        client._results.assert_called_once()

    def test_list_domains_joined(self, client):
        """iris_investigate() joins a list passed to domains= into a comma-separated string."""
        mock_result = MagicMock()
        mock_result.__getitem__ = MagicMock(return_value=[])
        mock_result.__setitem__ = MagicMock()
        client._results.return_value = mock_result
        client.iris_investigate(domains=["a.com", "b.com"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["domain"] == "a.com,b.com"


class TestIrisAPISpecsLoaded:
    """IrisAPI loads the iris spec into self.specs at construction."""

    def test_specs_contains_iris(self, auth):
        """IrisAPI populates self.specs['iris'] as a dict from the OpenAPI spec at construction."""
        c = IrisAPI(auth)
        assert "iris" in c.specs
        assert isinstance(c.specs["iris"], dict)


class FakeResults(dict):
    def __init__(self, results, fmt=None):
        super().__init__(results=list(results), results_count=len(results))
        self.kwargs = {} if fmt is None else {"format": fmt}

    def data(self):
        """No-op; FakeResults data is already loaded."""
        return self


SAMPLE = [
    {
        "domain": "low.com",
        "domain_risk": {"risk_score": 10},
        "expiration_date": {"value": "2025-01-01"},
        "data_updated_timestamp": "2024-01-01T00:00:00.000",
        "ip": [],
    },
    {
        "domain": "high.com",
        "domain_risk": {"risk_score": 90},
        "expiration_date": {"value": "2030-01-01"},
        "data_updated_timestamp": "2024-06-01T00:00:00.000",
        "ip": [{"a": 1}],
    },
    {"domain": "none.com"},
]


def _domains(results):
    return [r["domain"] for r in results["results"]]


class TestIrisInvestigateFilters:
    @pytest.mark.parametrize(
        "kwargs,expected",
        [
            ({"risk_score_threshold": 50}, ["high.com"]),
            ({"younger_than_date": "2026-01-01"}, ["high.com"]),
            ({"older_than_date": "2026-01-01"}, ["low.com"]),
            ({"updated_after": "2024-03-01"}, ["high.com"]),
            ({"exclude_domains_with_missing_field": "ip"}, ["high.com"]),
            ({"include_domains_with_missing_field": "ip"}, ["low.com", "high.com", "none.com"]),
            ({}, ["low.com", "high.com", "none.com"]),
        ],
    )
    def test_iris_investigate_filters(self, client, kwargs, expected):
        """Each filter kwarg is applied client-side and not forwarded to the API."""
        client._results.return_value = FakeResults(SAMPLE)
        results = client.iris_investigate(domains="e.com", **kwargs)
        assert _domains(results) == expected
        assert results["results_count"] == len(expected)
        call_kwargs = client._results.call_args[1]
        for key in kwargs:
            assert key not in call_kwargs

    def test_iris_investigate_combined_filters(self, client):
        """Multiple filter kwargs are ANDed together, narrowing results further."""
        client._results.return_value = FakeResults(SAMPLE)
        results = client.iris_investigate(
            domains="e.com", risk_score_threshold=5, older_than_date="2026-01-01"
        )
        assert _domains(results) == ["low.com"]


class TestIrisEnrichFilters:
    @pytest.mark.parametrize(
        "kwargs,expected",
        [
            ({"risk_score": 50}, ["high.com"]),
            ({"younger_than_date": "2026-01-01"}, ["high.com"]),
            ({"older_than_date": "2026-01-01"}, ["low.com"]),
            ({"updated_after": "2024-03-01"}, ["high.com"]),
            ({"exclude_domains_with_missing_field": "ip"}, ["high.com"]),
        ],
    )
    def test_iris_enrich_filters(self, client, kwargs, expected):
        """Each filter kwarg is applied client-side after iris_enrich fetches results."""
        client._results.return_value = FakeResults(SAMPLE)
        results = client.iris_enrich("e.com", **kwargs)
        assert _domains(results) == expected
        assert results["results_count"] == len(expected)

    @pytest.mark.parametrize("fmt", ["xml", "html", "csv"])
    def test_non_json_format_skips_filters(self, client, fmt):
        """Non-JSON formats (xml, html, csv) bypass client-side filtering entirely."""
        client._results.return_value = FakeResults(SAMPLE, fmt=fmt)
        r1 = client.iris_investigate(domains="e.com", risk_score_threshold=50)
        assert r1["results_count"] == 3
        client._results.return_value = FakeResults(SAMPLE, fmt=fmt)
        r2 = client.iris_enrich("e.com", risk_score=50)
        assert r2["results_count"] == 3

    def test_jsonl_format_still_filters(self, client):
        """jsonl format is treated as JSON and client-side filtering is applied."""
        client._results.return_value = FakeResults(SAMPLE, fmt="jsonl")
        results = client.iris_investigate(domains="e.com", risk_score_threshold=50)
        assert results["results_count"] == 1


class TestIrisInvestigateValidation:
    @pytest.mark.parametrize(
        "kwargs,field",
        [
            ({"domains": "e.com", "active": "yes"}, "active"),
            ({"domains": 123}, "domain"),
        ],
    )
    def test_iris_investigate_type_violation_blocks_request(self, client, kwargs, field):
        """A type mismatch in a known field raises ValueError before any HTTP call is made."""
        with pytest.raises(ValueError, match=f"Invalid type for 'body.{field}'"):
            client.iris_investigate(**kwargs)
        client._results.assert_not_called()

    def test_iris_investigate_no_args_fails_validation(self, client):
        """iris_investigate() with no args fails spec validation with a missing-body error."""
        with pytest.raises(ValueError, match="Missing required request body"):
            client.iris_investigate()

    @pytest.mark.parametrize("domains", ["", []])
    def test_iris_investigate_empty_domains_raises_in_method(self, client, domains):
        """An empty string or empty list for domains= raises ValueError in the method body."""
        with pytest.raises(ValueError, match="Need to define investigation"):
            client.iris_investigate(domains=domains)

    def test_iris_investigate_unknown_kwarg_passes_through_pins_d6(self, client):
        """Pins D6. Unknown fields are not rejected. Update when Q2 is decided."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domains="e.com", bogus_field="x")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["bogus_field"] == "x"

    def test_iris_investigate_kwarg_not_type_checked_pins_d6(self, client):
        """Pins D6. Unknown fields are not rejected. Update when Q2 is decided."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domains="e.com", tld=123)
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["tld"] == 123

    def test_iris_investigate_create_date_object_accepted(self, client):
        """date objects for create_date are coerced before spec validation, so no ValueError is raised."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domains="e.com", create_date=date(2024, 1, 2))
        assert client._results.call_args[1]["create_date"] == "2024-01-02"


class TestIrisInvestigateInputHandling:
    def test_iris_investigate_data_updated_after_coerced(self, client):
        """data_updated_after accepts a date object and coerces it to a YYYY-MM-DD string."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domains="e.com", data_updated_after=date(2024, 1, 2))
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["data_updated_after"] == "2024-01-02"

    def test_iris_investigate_string_dates_passed_through(self, client):
        """String-valued date params are forwarded to the API without modification."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domains="e.com", create_date="2024-01-02", expiration_date="2025-01-02")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["create_date"] == "2024-01-02"
        assert call_kwargs["expiration_date"] == "2025-01-02"

    @pytest.mark.parametrize("value,expected", [(True, "true"), (False, "false")])
    def test_iris_investigate_active_bool_lowercased(self, client, value, expected):
        """Boolean values for the active param are coerced to lowercase string 'true'/'false'."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domains="e.com", active=value)
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["active"] == expected

    def test_iris_investigate_search_hash_forwarded(self, client):
        """search_hash alone satisfies the search-term requirement and is forwarded to the API."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(search_hash="abc")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["search_hash"] == "abc"

    def test_iris_investigate_domain_kwarg_alias(self, client):
        """The singular domain= kwarg is accepted as an alias for domains=."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domain="d.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["domain"] == "d.com"

    def test_iris_investigate_irisql_warns_when_domains_given(self, client, capsys):
        """When irisql and domains are both given, irisql wins and a warning is printed."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domains="e.com", irisql="# IrisQL-1.0\nx")
        out = capsys.readouterr().out
        assert "irisql is set" in out
        call_kwargs = client._results.call_args[1]
        assert "domain" not in call_kwargs
        assert call_kwargs["irisql"] == "# IrisQL-1.0\nx"

    @pytest.mark.parametrize(
        "field,value",
        [
            ("data_updated_after", date(2024, 1, 2)),
            ("data_updated_after", datetime(2024, 1, 2, 15, 30)),
            ("expiration_date", date(2024, 1, 2)),
            ("expiration_date", datetime(2024, 1, 2, 15, 30)),
            ("create_date", date(2024, 1, 2)),
            ("create_date", datetime(2024, 1, 2, 15, 30)),
        ],
    )
    def test_iris_investigate_date_params_coerced(self, client, field, value):
        """date and datetime values for date params are coerced to YYYY-MM-DD with no ValueError."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domains="e.com", **{field: value})
        assert client._results.call_args[1][field] == "2024-01-02"

    def test_iris_investigate_date_param_accepted_by_injected_spec(self, client):
        """date passes spec validation and int still fails when spec declares a string date property."""
        props = client.specs["iris"]["components"]["schemas"]["InvestigateRequestParameters"]["properties"]
        props["data_updated_after"] = {"type": "string", "format": "date"}
        try:
            client._results.return_value = FakeResults([])
            client.iris_investigate(domains="e.com", data_updated_after=date(2024, 1, 2))
        finally:
            del props["data_updated_after"]

        with pytest.raises(ValueError, match="Invalid type for 'body.data_updated_after'"):
            props["data_updated_after"] = {"type": "string", "format": "date"}
            try:
                client.iris_investigate(domains="e.com", data_updated_after=20240102)
            finally:
                del props["data_updated_after"]


class TestIrisInvestigatePagination:
    """iris_investigate() uses CursorPaginatedResults and passes pagination config."""

    def test_results_called_with_cursor_paginated_cls(self, client):
        """iris_investigate() passes cls=CursorPaginatedResults to _results."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domains="e.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["cls"] is CursorPaginatedResults

    def test_pagination_dict_present_in_results_call(self, client):
        """iris_investigate() passes a pagination dict containing all_results and max_pages."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domains="e.com", all_results=True, max_pages=5)
        call_kwargs = client._results.call_args[1]
        pagination = call_kwargs["pagination"]
        assert pagination["all_results"] is True
        assert pagination["max_pages"] == 5
        assert pagination["path"] == "/v1/iris-investigate/"

    def test_all_results_not_in_wire_kwargs(self, client):
        """all_results and max_pages are in pagination dict only, not forwarded to the API."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domains="e.com", all_results=True, max_pages=3)
        call_kwargs = client._results.call_args[1]
        assert "all_results" not in call_kwargs
        assert "max_pages" not in call_kwargs
        assert "all_results" not in call_kwargs.get("pagination", {}).get("request_kwargs", {})
        assert "max_pages" not in call_kwargs.get("pagination", {}).get("request_kwargs", {})

    def test_max_pages_zero_raises(self, client):
        """max_pages=0 raises ValueError before any HTTP call is made."""
        with pytest.raises(ValueError):
            client.iris_investigate(domains="e.com", max_pages=0)

    def test_irisql_branch_uses_cursor_paginated_cls(self, client):
        """The irisql branch also passes cls=CursorPaginatedResults to _results."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(irisql="# IrisQL-1.0\nx")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["cls"] is CursorPaginatedResults

    def test_irisql_branch_all_results_not_in_wire_kwargs(self, client):
        """irisql branch: all_results and max_pages are not forwarded as wire kwargs."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(irisql="# IrisQL-1.0\nx", all_results=True, max_pages=2)
        call_kwargs = client._results.call_args[1]
        assert "all_results" not in call_kwargs
        assert "max_pages" not in call_kwargs
        pagination = call_kwargs["pagination"]
        assert pagination["all_results"] is True
        assert pagination["max_pages"] == 2
