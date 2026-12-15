"""Tests for domaintools.clients.detect."""

import inspect
from datetime import date, datetime, timezone
from unittest.mock import MagicMock

import pytest

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.detect import DetectAPI
from domaintools.results import OffsetPaginatedResults


@pytest.fixture
def auth():
    return DTAuth("test_user", "test_key")


@pytest.fixture
def client(auth):
    c = DetectAPI(auth)
    c._results = MagicMock(name="_results")
    return c


LIST_METHODS = [
    ("iris_detect_new_domains", "iris-detect-new-domains", "/v1/iris-detect/domains/new/"),
    ("iris_detect_watched_domains", "iris-detect-watched-domains", "/v1/iris-detect/domains/watched/"),
    ("iris_detect_ignored_domains", "iris-detect-ignored-domains", "/v1/iris-detect/domains/ignored/"),
]
ESCALATION_METHODS = LIST_METHODS[1:]  # watched + ignored only


class TestDetectAPIAuthMode:
    """DetectAPI defaults to HEADER."""

    def test_default_auth_mode(self, auth):
        """DetectAPI initializes with HEADER auth mode."""
        assert DetectAPI(auth).auth_mode == AuthMode.HEADER


class TestIrisDetectMonitors:
    """iris_detect_monitors() validates include_counts dependency."""

    def test_include_counts_without_since_raises(self, client):
        """Raises ValueError when include_counts=True is passed without datetime_counts_since."""
        with pytest.raises(ValueError, match="datetime_counts_since"):
            client.iris_detect_monitors(include_counts=True)

    def test_routes_to_correct_path(self, client):
        """Verifies the monitors endpoint URL is /v1/iris-detect/monitors/."""
        client.iris_detect_monitors()
        args = client._results.call_args[0]
        assert args[1] == "/v1/iris-detect/monitors/"

    def test_items_path_is_monitors(self, client):
        """items_path kwarg is set to ('monitors',) so results are extracted correctly."""
        client.iris_detect_monitors()
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["items_path"] == ("monitors",)

    def test_include_counts_with_datetime(self, client):
        """datetime value for datetime_counts_since is coerced to local-timezone string."""
        dt = datetime(2024, 1, 2, tzinfo=timezone.utc)
        client.iris_detect_monitors(include_counts=True, datetime_counts_since=dt)
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["include_counts"] == "true"
        assert call_kwargs["datetime_counts_since"] == str(dt.astimezone())

    def test_include_counts_with_string(self, client):
        """String datetime_counts_since is passed through unchanged."""
        client.iris_detect_monitors(include_counts=True, datetime_counts_since="2024-01-02")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["datetime_counts_since"] == "2024-01-02"

    def test_sort_expanded_to_array_key(self, client):
        """sort list is forwarded under the sort[] array key."""
        client.iris_detect_monitors(sort=["domain_counts_changed"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["sort[]"] == ["domain_counts_changed"]

    def test_defaults(self, client):
        """Default values: order='desc', offset=0, limit=None, include_counts absent."""
        client.iris_detect_monitors()
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["order"] == "desc"
        assert call_kwargs["offset"] == 0
        assert call_kwargs["limit"] is None
        assert "include_counts" not in call_kwargs


class TestIrisDetectNewDomains:
    """iris_detect_new_domains() routes correctly."""

    def test_routes_to_new_domains_path(self, client):
        """iris_detect_new_domains routes to /v1/iris-detect/domains/new/."""
        client.iris_detect_new_domains()
        args = client._results.call_args[0]
        assert args[1] == "/v1/iris-detect/domains/new/"

    def test_items_path_is_watchlist_domains(self, client):
        """items_path is ('watchlist_domains',) so domain records are extracted correctly."""
        client.iris_detect_new_domains()
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["items_path"] == ("watchlist_domains",)


class TestIrisDetectListParams:
    """Parametrized param-mapping tests for the three list-style methods."""

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_routes_product_and_path(self, client, method, product, path):
        """Each list method uses the correct product name, URL path, items_path, and response_path."""
        getattr(client, method)()
        args = client._results.call_args[0]
        call_kwargs = client._results.call_args[1]
        assert args[0] == product
        assert args[1] == path
        assert call_kwargs["items_path"] == ("watchlist_domains",)
        assert call_kwargs["response_path"] == ()

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_defaults_forwarded(self, client, method, product, path):
        """Default parameter values are forwarded and optional array params are absent."""
        getattr(client, method)()
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["offset"] == 0
        assert call_kwargs["limit"] is None
        assert call_kwargs["include_domain_data"] is False
        assert call_kwargs["monitor_id"] is None
        assert call_kwargs["search"] is None
        assert call_kwargs["preview"] is None
        for key in (
            "tlds[]",
            "sort[]",
            "risk_score_ranges[]",
            "order",
            "mx_exists",
            "discovered_since",
            "changed_since",
        ):
            assert key not in call_kwargs

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_offset_limit_pagination(self, client, method, product, path):
        """offset and limit are forwarded as provided for pagination."""
        getattr(client, method)(offset=100, limit=50)
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["offset"] == 100
        assert call_kwargs["limit"] == 50

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    @pytest.mark.parametrize("param", ["discovered_since", "changed_since"])
    def test_datetime_since_coerced(self, client, method, product, path, param):
        """datetime values for *_since params are coerced to local-timezone string via astimezone()."""
        dt = datetime(2024, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
        getattr(client, method)(**{param: dt})
        call_kwargs = client._results.call_args[1]
        assert call_kwargs[param] == str(dt.astimezone())

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    @pytest.mark.parametrize("param", ["discovered_since", "changed_since"])
    def test_naive_datetime_since_coerced(self, client, method, product, path, param):
        """Naive datetime values are also coerced via astimezone() without raising."""
        dt = datetime(2024, 1, 2, 3, 4, 5)
        getattr(client, method)(**{param: dt})
        call_kwargs = client._results.call_args[1]
        assert call_kwargs[param] == str(dt.astimezone())

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    @pytest.mark.parametrize("param", ["discovered_since", "changed_since"])
    def test_string_since_passed_through(self, client, method, product, path, param):
        """String *_since values are passed through unchanged."""
        getattr(client, method)(**{param: "2024-01-02T00:00:00Z"})
        call_kwargs = client._results.call_args[1]
        assert call_kwargs[param] == "2024-01-02T00:00:00Z"

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    @pytest.mark.parametrize("param", ["discovered_since", "changed_since"])
    def test_date_since_silently_dropped(self, client, method, product, path, param):
        """A plain date (not datetime) is silently dropped; the param is not forwarded to the API."""
        getattr(client, method)(**{param: date(2024, 1, 2)})
        call_kwargs = client._results.call_args[1]
        assert param not in call_kwargs

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_tlds_expanded_to_array_key(self, client, method, product, path):
        """tlds list is forwarded under tlds[] and the original tlds key is absent."""
        getattr(client, method)(tlds=["com", "net"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["tlds[]"] == ["com", "net"]
        assert "tlds" not in call_kwargs

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_sort_expanded_to_array_key(self, client, method, product, path):
        """sort list is forwarded under sort[] and the original sort key is absent."""
        getattr(client, method)(sort=["risk_score"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["sort[]"] == ["risk_score"]
        assert "sort" not in call_kwargs

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_risk_score_ranges_expanded_to_array_key(self, client, method, product, path):
        """risk_score_ranges list is forwarded under risk_score_ranges[] array key."""
        getattr(client, method)(risk_score_ranges=["0-0", "70-99"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["risk_score_ranges[]"] == ["0-0", "70-99"]

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_order_forwarded_when_set(self, client, method, product, path):
        """Explicit order value is forwarded as provided."""
        getattr(client, method)(order="asc")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["order"] == "asc"

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    @pytest.mark.parametrize("value", [True, False])
    def test_mx_exists_forwarded_including_false(self, client, method, product, path, value):
        """mx_exists is forwarded for both True and False without being dropped."""
        getattr(client, method)(mx_exists=value)
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["mx_exists"] is value

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_passthrough_kwargs(self, client, method, product, path):
        """include_domain_data, monitor_id, search, and preview kwargs are passed through unchanged."""
        getattr(client, method)(include_domain_data=True, monitor_id="m1", search="paypal", preview=True)
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["include_domain_data"] is True
        assert call_kwargs["monitor_id"] == "m1"
        assert call_kwargs["search"] == "paypal"
        assert call_kwargs["preview"] is True


class TestIrisDetectEscalationParams:
    """Escalation-specific params for watched and ignored domains."""

    @pytest.mark.parametrize("method,product,path", ESCALATION_METHODS)
    def test_escalated_since_datetime_coerced(self, client, method, product, path):
        """datetime escalated_since is coerced to local-timezone string via astimezone()."""
        dt = datetime(2024, 1, 2, tzinfo=timezone.utc)
        getattr(client, method)(escalated_since=dt)
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["escalated_since"] == str(dt.astimezone())

    @pytest.mark.parametrize("method,product,path", ESCALATION_METHODS)
    def test_escalated_since_string_passed_through(self, client, method, product, path):
        """String escalated_since is forwarded unchanged."""
        getattr(client, method)(escalated_since="2024-01-02")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["escalated_since"] == "2024-01-02"

    @pytest.mark.parametrize("method,product,path", ESCALATION_METHODS)
    def test_escalation_types_expanded_to_array_key(self, client, method, product, path):
        """escalation_types list is forwarded under escalation_types[] array key."""
        getattr(client, method)(escalation_types=["blocked", "google_safe"])
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["escalation_types[]"] == ["blocked", "google_safe"]

    def test_new_domains_has_no_escalated_since_param(self):
        """iris_detect_new_domains does not accept escalated_since since it is not an escalation endpoint."""
        assert "escalated_since" not in inspect.signature(DetectAPI.iris_detect_new_domains).parameters


MONITORS_PATH = "/v1/iris-detect/monitors/"
WATCHLIST_PATHS = {
    "iris_detect_new_domains": "/v1/iris-detect/domains/new/",
    "iris_detect_watched_domains": "/v1/iris-detect/domains/watched/",
    "iris_detect_ignored_domains": "/v1/iris-detect/domains/ignored/",
}
WATCHLIST_ITEMS_KEY = "watchlist_domains"


class TestPaginationWiring:
    """The 4 list methods pass cls=OffsetPaginatedResults and a pagination dict to _results()."""

    def test_monitors_uses_offset_paginated_results(self, client):
        """iris_detect_monitors passes cls=OffsetPaginatedResults to _results()."""
        client.iris_detect_monitors()
        assert client._results.call_args[1]["cls"] is OffsetPaginatedResults

    def test_monitors_pagination_dict_present(self, client):
        """iris_detect_monitors passes a pagination dict with all required keys."""
        client.iris_detect_monitors()
        pagination = client._results.call_args[1]["pagination"]
        assert "all_results" in pagination
        assert "max_pages" in pagination
        assert "path" in pagination
        assert "request_kwargs" in pagination
        assert pagination["items_key"] == "monitors"

    def test_monitors_all_results_not_in_wire_kwargs(self, client):
        """all_results and max_pages are not forwarded as top-level wire kwargs."""
        client.iris_detect_monitors(all_results=True, max_pages=5)
        kw = client._results.call_args[1]
        assert "all_results" not in kw
        assert "max_pages" not in kw
        assert kw["pagination"]["all_results"] is True
        assert kw["pagination"]["max_pages"] == 5

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_list_method_uses_offset_paginated_results(self, client, method, product, path):
        """Each list method (new/watched/ignored) passes cls=OffsetPaginatedResults to _results()."""
        getattr(client, method)()
        assert client._results.call_args[1]["cls"] is OffsetPaginatedResults

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_list_method_pagination_items_key(self, client, method, product, path):
        """Each list method sets items_key='watchlist_domains' in the pagination dict."""
        getattr(client, method)()
        pagination = client._results.call_args[1]["pagination"]
        assert pagination["items_key"] == "watchlist_domains"

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_list_method_pagination_path_matches_url(self, client, method, product, path):
        """The pagination dict path matches the URL path passed to _results()."""
        getattr(client, method)()
        kw = client._results.call_args[1]
        pagination = kw["pagination"]
        assert pagination["path"] == path

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_list_method_all_results_not_in_wire_kwargs(self, client, method, product, path):
        """all_results and max_pages are only in the pagination dict, not top-level wire kwargs."""
        getattr(client, method)(all_results=True, max_pages=3)
        kw = client._results.call_args[1]
        assert "all_results" not in kw
        assert "max_pages" not in kw
        assert kw["pagination"]["all_results"] is True
        assert kw["pagination"]["max_pages"] == 3

    @pytest.mark.parametrize("method,product,path", LIST_METHODS)
    def test_list_method_request_kwargs_excludes_pagination_keys(self, client, method, product, path):
        """request_kwargs in pagination does not contain all_results or max_pages."""
        getattr(client, method)(all_results=True, max_pages=2)
        pagination = client._results.call_args[1]["pagination"]
        rk = pagination["request_kwargs"]
        assert "all_results" not in rk
        assert "max_pages" not in rk

    def test_max_pages_zero_raises(self, client):
        """OffsetPaginatedResults raises ValueError when max_pages=0 is supplied."""
        from domaintools.results import OffsetPaginatedResults as OPR

        with pytest.raises(ValueError, match="max_pages"):
            OPR(None, "prod", "http://x", max_pages=0)


class TestIrisDetectManageWatchlist:
    """iris_detect_manage_watchlist_domains() splits comma-string IDs."""

    def test_string_ids_split(self, client):
        """A comma-delimited string of IDs is split into a list before forwarding."""
        client.iris_detect_manage_watchlist_domains("id1,id2", "watched")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["watchlist_domain_ids"] == ["id1", "id2"]

    def test_list_ids_passed_through(self, client):
        """A list of IDs is forwarded as-is without modification."""
        client.iris_detect_manage_watchlist_domains(["id1", "id2"], "ignored")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["watchlist_domain_ids"] == ["id1", "id2"]


class TestIrisDetectEscalateDomains:
    """iris_detect_escalate_domains() sets watchlist_domain_ids[] kwarg."""

    def test_escalation_path(self, client):
        """iris_detect_escalate_domains routes to /v1/iris-detect/escalations/."""
        client.iris_detect_escalate_domains(["id1"], "blocked")
        args = client._results.call_args[0]
        assert args[1] == "/v1/iris-detect/escalations/"

    def test_ids_sent_as_array_key(self, client):
        """Domain IDs are sent as watchlist_domain_ids[] and escalation_type and items_path are set correctly."""
        client.iris_detect_escalate_domains(["id1"], "blocked")
        call_kwargs = client._results.call_args[1]
        assert call_kwargs["watchlist_domain_ids[]"] == ["id1"]
        assert call_kwargs["escalation_type"] == "blocked"
        assert call_kwargs["items_path"] == ("escalations",)
