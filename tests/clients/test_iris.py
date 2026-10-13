"""Tests for domaintools.clients.iris — auth mode, __call__, and routing."""

from unittest.mock import MagicMock, patch

import pytest

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.iris import IrisAPI


@pytest.fixture
def auth():
    return DTAuth("test_user", "test_key")


@pytest.fixture
def client(auth):
    c = IrisAPI(auth)
    c._results = MagicMock(name="_results")
    return c


class TestIrisAPIAuthMode:
    """IrisAPI defaults to HMAC auth."""

    def test_default_auth_mode(self, auth):
        """IrisAPI constructs with HMAC auth mode by default."""
        assert IrisAPI(auth).auth_mode == AuthMode.HMAC


class TestIrisAPICall:
    """IrisAPI.__call__ is deprecated — emits DeprecationWarning and returns None."""

    def test_call_emits_deprecation_warning(self, client):
        """__call__ emits a DeprecationWarning mentioning iris_investigate and iris_enrich."""
        import warnings

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = client(domain="example.com")
        assert len(caught) == 1
        assert issubclass(caught[0].category, DeprecationWarning)
        assert "iris_investigate" in str(caught[0].message)
        assert "iris_enrich" in str(caught[0].message)

    def test_call_returns_none(self, client):
        """__call__ always returns None rather than forwarding to an iris method."""
        import warnings

        with warnings.catch_warnings(record=True):
            warnings.simplefilter("always")
            result = client(domain="example.com")
        assert result is None

    def test_call_does_not_invoke_iris_method(self, client):
        """__call__ does not delegate to self.iris so callers cannot rely on that path."""
        import warnings

        client.iris = MagicMock(name="iris")
        with warnings.catch_warnings(record=True):
            warnings.simplefilter("always")
            client(domain="example.com")
        client.iris.assert_not_called()


class TestIrisMethod:
    """iris() validates at least one search term and routes correctly."""

    def test_no_terms_raises(self, client):
        """iris() raises ValueError when called with no search terms."""
        with pytest.raises(ValueError, match="At least one search term"):
            client.iris()

    def test_with_domain(self, client):
        """iris() forwards domain and sets items_path to ('results',)."""
        client.iris(domain="example.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["domain"] == "example.com"
        assert call_kwargs["items_path"] == ("results",)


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


from datetime import date, datetime


class FakeResults(dict):
    def __init__(self, results, fmt=None):
        super().__init__(results=list(results), results_count=len(results))
        self.kwargs = {} if fmt is None else {"format": fmt}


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

    @pytest.mark.xfail(
        strict=True,
        reason="spec validation rejects date/datetime objects before strftime coercion runs; coercion is currently dead code for create_date and expiration_date",
    )
    @pytest.mark.parametrize(
        "param,value",
        [
            ("create_date", date(2024, 1, 2)),
            ("expiration_date", datetime(2024, 1, 2, 10, 0)),
        ],
    )
    def test_iris_investigate_date_params_coerced_to_string(self, client, param, value):
        """date/datetime values for create_date and expiration_date should be coerced to YYYY-MM-DD strings."""
        client._results.return_value = FakeResults([])
        client.iris_investigate(domains="e.com", **{param: value})
        call_kwargs = client._results.call_args[1]
        assert call_kwargs[param] == "2024-01-02"

    def test_iris_investigate_date_params_currently_rejected_by_spec(self, client):
        """spec validation currently rejects date objects for create_date before strftime coercion runs."""
        with pytest.raises(ValueError, match="Expected string, got date"):
            client.iris_investigate(domains="e.com", create_date=date(2024, 1, 2))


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


