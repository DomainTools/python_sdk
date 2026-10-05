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
        assert IrisAPI(auth).auth_mode == AuthMode.HMAC


class TestIrisAPICall:
    """IrisAPI.__call__ delegates to self.iris()."""

    def test_call_invokes_iris_method(self, client):
        client.iris = MagicMock(name="iris")
        client(domain="example.com")
        client.iris.assert_called_once_with(domain="example.com")

    def test_call_forwards_positional_args(self, client):
        client.iris = MagicMock(name="iris")
        client("example.com")
        client.iris.assert_called_once_with("example.com")


class TestIrisMethod:
    """iris() validates at least one search term and routes correctly."""

    def test_no_terms_raises(self, client):
        with pytest.raises(ValueError, match="At least one search term"):
            client.iris()

    def test_with_domain(self, client):
        client.iris(domain="example.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["domain"] == "example.com"
        assert call_kwargs["items_path"] == ("results",)


class TestIrisEnrich:
    """iris_enrich() validates domains and applies post-fetch filters."""

    def test_no_domains_raises(self, client):
        with pytest.raises(ValueError, match="One or more domains"):
            client.iris_enrich()

    def test_single_domain(self, client):
        mock_result = MagicMock()
        mock_result.__getitem__ = MagicMock(return_value=[])
        mock_result.__setitem__ = MagicMock()
        client._results.return_value = mock_result
        client.iris_enrich("example.com")
        call_kwargs = client._results.call_args[1]
        assert "example.com" in call_kwargs["domain"]

    def test_multiple_domains_joined(self, client):
        mock_result = MagicMock()
        mock_result.__getitem__ = MagicMock(return_value=[])
        mock_result.__setitem__ = MagicMock()
        client._results.return_value = mock_result
        client.iris_enrich("a.com", "b.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["domain"] == "a.com,b.com"


class TestIrisEnrichCLI:
    """iris_enrich_cli() is the CLI-compatible variant."""

    def test_no_domains_raises(self, client):
        with pytest.raises(ValueError, match="One or more domains"):
            client.iris_enrich_cli()

    def test_list_of_domains_joined(self, client):
        client.iris_enrich_cli(domains=["a.com", "b.com"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["domain"] == "a.com,b.com"

    def test_single_string_domain(self, client):
        client.iris_enrich_cli(domains="a.com")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["domain"] == "a.com"


class TestIrisInvestigate:
    """iris_investigate() validates, handles irisql, and routes correctly."""

    def test_no_domains_no_kwargs_raises(self, client):
        with pytest.raises(ValueError):
            client.iris_investigate()

    def test_irisql_bypasses_domain_requirement(self, client):
        mock_result = MagicMock()
        mock_result.__getitem__ = MagicMock(return_value=[])
        mock_result.__setitem__ = MagicMock()
        client._results.return_value = mock_result
        client.iris_investigate(irisql="# IrisQL-1.0\nDOMAIN contains 'phishing'")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["irisql"] == "# IrisQL-1.0\nDOMAIN contains 'phishing'"

    def test_with_domain(self, client):
        mock_result = MagicMock()
        mock_result.__getitem__ = MagicMock(return_value=[])
        mock_result.__setitem__ = MagicMock()
        client._results.return_value = mock_result
        client.iris_investigate(domains="example.com")
        client._results.assert_called_once()

    def test_list_domains_joined(self, client):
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
        c = IrisAPI(auth)
        assert "iris" in c.specs
        assert isinstance(c.specs["iris"], dict)
