"""Tests for domaintools.clients.detect."""

from unittest.mock import MagicMock

import pytest

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.detect import DetectAPI


@pytest.fixture
def auth():
    return DTAuth("test_user", "test_key")


@pytest.fixture
def client(auth):
    c = DetectAPI(auth)
    c._results = MagicMock(name="_results")
    return c


class TestDetectAPIAuthMode:
    """DetectAPI defaults to HMAC."""

    def test_default_auth_mode(self, auth):
        assert DetectAPI(auth).auth_mode == AuthMode.HMAC


class TestIrisDetectMonitors:
    """iris_detect_monitors() validates include_counts dependency."""

    def test_include_counts_without_since_raises(self, client):
        with pytest.raises(ValueError, match="datetime_counts_since"):
            client.iris_detect_monitors(include_counts=True)

    def test_routes_to_correct_path(self, client):
        client.iris_detect_monitors()
        args = client._results.call_args[0]
        assert args[1] == "/v1/iris-detect/monitors/"

    def test_items_path_is_monitors(self, client):
        client.iris_detect_monitors()
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["items_path"] == ("monitors",)


class TestIrisDetectNewDomains:
    """iris_detect_new_domains() routes correctly."""

    def test_routes_to_new_domains_path(self, client):
        client.iris_detect_new_domains()
        args = client._results.call_args[0]
        assert args[1] == "/v1/iris-detect/domains/new/"

    def test_items_path_is_watchlist_domains(self, client):
        client.iris_detect_new_domains()
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["items_path"] == ("watchlist_domains",)


class TestIrisDetectManageWatchlist:
    """iris_detect_manage_watchlist_domains() splits comma-string IDs."""

    def test_string_ids_split(self, client):
        client.iris_detect_manage_watchlist_domains("id1,id2", "watched")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["watchlist_domain_ids"] == ["id1", "id2"]

    def test_list_ids_passed_through(self, client):
        client.iris_detect_manage_watchlist_domains(["id1", "id2"], "ignored")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["watchlist_domain_ids"] == ["id1", "id2"]


class TestIrisDetectEscalateDomains:
    """iris_detect_escalate_domains() sets watchlist_domain_ids[] kwarg."""

    def test_escalation_path(self, client):
        client.iris_detect_escalate_domains(["id1"], "blocked")
        args = client._results.call_args[0]
        assert args[1] == "/v1/iris-detect/escalations/"
