"""Tests for domaintools.clients.certs — CertsAPI endpoint methods."""

import pytest
from unittest.mock import MagicMock

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.certs import CertsAPI


@pytest.fixture
def auth():
    """DTAuth instance for tests that need a real auth object."""
    return DTAuth("test_user", "test_key")


@pytest.fixture
def client(auth):
    """CertsAPI with _results mocked out so no HTTP is made."""
    c = CertsAPI(auth)
    c._results = MagicMock()
    return c


class TestCertsAPIAuthMode:
    """CertsAPI default auth mode is HEADER and can be overridden."""

    def test_default_auth_mode_is_header(self, auth):
        """Default auth mode is HEADER (X-Api-Key), not HMAC."""
        c = CertsAPI(auth)
        assert c.auth_mode == AuthMode.HEADER

    def test_auth_mode_override_works(self, auth):
        """Explicit auth_mode= kwarg overrides the HEADER default."""
        c = CertsAPI(auth, auth_mode=AuthMode.HMAC)
        assert c.auth_mode == AuthMode.HMAC

    def test_constructs_without_username(self):
        """CertsAPI can be constructed with username=None (HEADER mode needs no username)."""
        c = CertsAPI(DTAuth(None, "k"))
        assert c is not None


class TestCertsAPIPublicSurface:
    """CertsAPI exposes exactly the public endpoint methods."""

    def test_public_method_set(self, auth):
        """Public method set is exactly the three certificates_* endpoint methods."""
        import inspect

        c = CertsAPI(auth)
        public_methods = {
            name
            for name, obj in inspect.getmembers(c, predicate=inspect.ismethod)
            if not name.startswith("_")
            and name
            not in (
                "auth_mode",
                "key",
                "rate_limit",
                "limits",
                "verify_ssl",
                "proxy_url",
                "header_authentication",
                "extra_request_params",
            )
        }
        assert public_methods == {"certificates_search", "certificates_events", "certificates_search_schema"}


class TestCertificatesSearch:
    """Unit tests for certificates_search routing and validation."""

    VALID_QUERY = "# CertsQL-1.0\nsha256=abc"

    def test_basic_routing(self, client):
        """certificates_search calls _results with the search URL and items_path=('hits',)."""
        client.certificates_search(self.VALID_QUERY)
        client._results.assert_called_once_with(
            "certificate-search",
            "/v1/certificates/search",
            items_path=("hits",),
            response_path=(),
            json_body={"query_string": self.VALID_QUERY},
        )

    def test_select_list_in_body(self, client):
        """select=['a','b'] and limit=10 appear in json_body with native types."""
        client.certificates_search(self.VALID_QUERY, select=["a", "b"], limit=10, cursor="c1")
        _, kwargs = client._results.call_args
        body = kwargs["json_body"]
        assert body["select"] == ["a", "b"]
        assert body["limit"] == 10
        assert body["cursor"] == "c1"
        assert isinstance(body["limit"], int)

    def test_select_string_split(self, client):
        """select='a, b,,c' is split on comma, stripped, and empty items dropped."""
        client.certificates_search(self.VALID_QUERY, select="a, b,,c")
        _, kwargs = client._results.call_args
        assert kwargs["json_body"]["select"] == ["a", "b", "c"]

    def test_sort_string_parsed(self, client):
        """sort='validity_not_before:DESC,sha256' is parsed into list-of-dicts with lowercased order."""
        client.certificates_search(self.VALID_QUERY, sort="validity_not_before:DESC,sha256")
        _, kwargs = client._results.call_args
        assert kwargs["json_body"]["sort"] == [
            {"field": "validity_not_before", "order": "desc"},
            {"field": "sha256"},
        ]

    def test_sort_list_passthrough(self, client):
        """sort=[{"field": "x", "order": "asc"}] passes through unchanged."""
        sort_val = [{"field": "x", "order": "asc"}]
        client.certificates_search(self.VALID_QUERY, sort=sort_val)
        _, kwargs = client._results.call_args
        assert kwargs["json_body"]["sort"] == sort_val

    def test_sort_invalid_order_raises(self, client):
        """sort with an invalid order value raises ValueError before calling _results."""
        with pytest.raises(ValueError):
            client.certificates_search(self.VALID_QUERY, sort="x:sideways")
        client._results.assert_not_called()

    def test_extra_kwarg_bool_preserved(self, client):
        """Extra kwarg foo=True is stored in json_body as a bool, not a string."""
        client.certificates_search(self.VALID_QUERY, foo=True)
        _, kwargs = client._results.call_args
        assert kwargs["json_body"]["foo"] is True

    def test_extra_kwarg_none_omitted(self, client):
        """Extra kwarg foo=None is not added to json_body."""
        client.certificates_search(self.VALID_QUERY, foo=None)
        _, kwargs = client._results.call_args
        assert "foo" not in kwargs["json_body"]

    @pytest.mark.parametrize("bad_input", [None, "", "   ", 123])
    def test_missing_or_invalid_query_raises(self, client, bad_input):
        """None, empty string, whitespace, and non-str values raise ValueError."""
        with pytest.raises(ValueError):
            client.certificates_search(bad_input)
        client._results.assert_not_called()

    @pytest.mark.parametrize(
        "bad_query",
        ["sha256=abc", "# IrisQL-1.0\nx"],
    )
    def test_missing_certsql_header_raises(self, client, bad_query):
        """Queries without '# CertsQL-1.0' as the first line raise ValueError."""
        with pytest.raises(ValueError, match="CertsQL-1.0"):
            client.certificates_search(bad_query)
        client._results.assert_not_called()

    def test_multiline_query_forwarded_verbatim(self, client):
        """A multi-line query with trailing whitespace is forwarded byte-for-byte."""
        query = "# CertsQL-1.0\r\na = 1\n  "
        client.certificates_search(query)
        _, kwargs = client._results.call_args
        assert kwargs["json_body"]["query_string"] == query


class TestCertificatesEvents:
    """Unit tests for certificates_events routing and validation."""

    @pytest.mark.parametrize("field", ["hostname", "ip"])
    def test_single_primary_input_routing(self, client, field):
        """hostname and ip route to the correct sub-endpoint URL with events items_path."""
        client.certificates_events(**{field: "v"})
        client._results.assert_called_once_with(
            "certificate-events",
            f"/v1/certificates/events/{field}",
            items_path=("events",),
            response_path=(),
            json_body={field: "v"},
        )

    def test_sha256_routing(self, client):
        """sha256 routes to /sha256 with active_events items_path (not events)."""
        client.certificates_events(sha256="v")
        client._results.assert_called_once_with(
            "certificate-events",
            "/v1/certificates/events/sha256",
            items_path=("active_events",),
            response_path=(),
            json_body={"sha256": "v"},
        )

    def test_ctl_routing(self, client):
        """ctl=True + sha256 routes to /ctl with ctl_events items_path; no ctl key in body."""
        client.certificates_events(ctl=True, sha256="abc")
        client._results.assert_called_once_with(
            "certificate-events",
            "/v1/certificates/events/ctl",
            items_path=("ctl_events",),
            response_path=(),
            json_body={"sha256": "abc"},
        )

    def test_ctl_without_sha256_raises(self, client):
        """ctl=True without sha256 raises ValueError."""
        with pytest.raises(ValueError, match="requires sha256"):
            client.certificates_events(ctl=True)

    def test_ctl_with_hostname_raises(self, client):
        """ctl=True with hostname raises ValueError mentioning hostname."""
        with pytest.raises(ValueError, match="hostname"):
            client.certificates_events(ctl=True, sha256="abc", hostname="h")

    def test_ctl_with_ip_raises(self, client):
        """ctl=True with ip raises ValueError mentioning ip."""
        with pytest.raises(ValueError, match="ip"):
            client.certificates_events(ctl=True, sha256="abc", ip="1.2.3.4")

    def test_no_primary_input_raises(self, client):
        """Providing no primary input raises ValueError."""
        with pytest.raises(ValueError, match="Exactly one"):
            client.certificates_events()

    @pytest.mark.parametrize(
        "kwargs,expected_url",
        [
            ({"ip": "1.2.3.4", "hostname": "foo.com"}, "/v1/certificates/events/ip"),
            ({"ip": "1.2.3.4", "sha256": "abc"}, "/v1/certificates/events/ip"),
            ({"sha256": "abc", "hostname": "foo.com"}, "/v1/certificates/events/sha256"),
            ({"sha256": "abc", "hostname": "foo.com", "ip": "1.2.3.4"}, "/v1/certificates/events/ip"),
        ],
    )
    def test_multiple_inputs_routes_by_priority(self, client, kwargs, expected_url):
        """Multiple primary inputs route by priority (ip > sha256 > hostname); no error is raised."""
        client.certificates_events(**kwargs)
        _, call_kwargs = client._results.call_args
        assert call_kwargs["json_body"] is not None
        positional_args = client._results.call_args[0]
        assert positional_args[1] == expected_url

    def test_events_ip_with_hostname_filter(self, client):
        """ip+hostname routes to /events/ip; body contains both ip and hostname."""
        client.certificates_events(ip="1.2.3.4", hostname="foo.com")
        _, call_kwargs = client._results.call_args
        assert client._results.call_args[0][1] == "/v1/certificates/events/ip"
        assert call_kwargs["json_body"] == {"ip": "1.2.3.4", "hostname": "foo.com"}

    def test_events_ip_with_sha256_filter(self, client):
        """ip+sha256 routes to /events/ip; body contains both ip and sha256."""
        client.certificates_events(ip="1.2.3.4", sha256="abc")
        _, call_kwargs = client._results.call_args
        assert client._results.call_args[0][1] == "/v1/certificates/events/ip"
        assert call_kwargs["json_body"] == {"ip": "1.2.3.4", "sha256": "abc"}

    def test_events_sha256_with_hostname_filter(self, client):
        """sha256+hostname routes to /events/sha256; body contains both sha256 and hostname."""
        client.certificates_events(sha256="abc", hostname="foo.com")
        _, call_kwargs = client._results.call_args
        assert client._results.call_args[0][1] == "/v1/certificates/events/sha256"
        assert call_kwargs["json_body"] == {"sha256": "abc", "hostname": "foo.com"}

    def test_optional_kwargs_in_body(self, client):
        """Optional kwargs appear in the body; None values are omitted."""
        client.certificates_events(ip="1.2.3.4", domain="example.com", limit=50, start_time=None)
        _, kwargs = client._results.call_args
        assert kwargs["json_body"] == {"ip": "1.2.3.4", "domain": "example.com", "limit": 50}

    def test_empty_sha256_not_counted_as_primary(self, client):
        """Empty sha256 is not treated as a provided primary input; hostname takes over."""
        client.certificates_events(sha256="", hostname="h")
        _, kwargs = client._results.call_args
        assert kwargs["json_body"] == {"hostname": "h"}

    def test_whitespace_only_hostname_raises(self, client):
        """hostname='   ' is not a valid primary input and raises ValueError."""
        with pytest.raises(ValueError, match="Exactly one"):
            client.certificates_events(hostname="   ")


class TestCertsRequestBuilding:
    """Inspect lazy Results objects without mocking _results and without making HTTP calls."""

    @pytest.fixture
    def no_net_client(self):
        """CertsAPI with rate_limit=False; Results are lazy so no HTTP is made."""
        return CertsAPI(DTAuth("u", "k"), rate_limit=False)

    def test_search_url(self, no_net_client):
        """certificates_search builds the correct full URL."""
        r = no_net_client.certificates_search("# CertsQL-1.0\nx")
        assert r.url == "https://api.domaintools.com/v1/certificates/search"

    def test_events_hostname_url(self, no_net_client):
        """certificates_events(hostname=...) builds the correct hostname sub-path URL."""
        r = no_net_client.certificates_events(hostname="example.com")
        assert r.url == "https://api.domaintools.com/v1/certificates/events/hostname"

    def test_events_ip_url(self, no_net_client):
        """certificates_events(ip=...) builds the correct ip sub-path URL."""
        r = no_net_client.certificates_events(ip="1.2.3.4")
        assert r.url == "https://api.domaintools.com/v1/certificates/events/ip"

    def test_events_sha256_url(self, no_net_client):
        """certificates_events(sha256=...) builds the correct sha256 sub-path URL."""
        r = no_net_client.certificates_events(sha256="deadbeef")
        assert r.url == "https://api.domaintools.com/v1/certificates/events/sha256"

    def test_events_ctl_url(self, no_net_client):
        """certificates_events(sha256=..., ctl=True) builds the correct ctl sub-path URL."""
        r = no_net_client.certificates_events(sha256="deadbeef", ctl=True)
        assert r.url == "https://api.domaintools.com/v1/certificates/events/ctl"

    def test_search_body_contains_query_string(self, no_net_client):
        """json_body in kwargs contains the exact query_string."""
        query = "# CertsQL-1.0\nfoo=bar"
        r = no_net_client.certificates_search(query)
        assert r.kwargs["json_body"]["query_string"] == query

    def test_x_api_key_header_present(self, no_net_client):
        """_get_session_params_and_headers includes X-Api-Key with the client key."""
        r = no_net_client.certificates_search("# CertsQL-1.0\nx")
        session_info = r._get_session_params_and_headers()
        assert session_info["headers"]["X-Api-Key"] == "k"

    def test_no_hmac_params_in_kwargs(self, no_net_client):
        """HMAC auth params are not present in kwargs (HEADER mode, not HMAC)."""
        r = no_net_client.certificates_search("# CertsQL-1.0\nx")
        for param in ("signature", "timestamp", "api_username", "api_key"):
            assert param not in r.kwargs

    def test_response_path_is_empty_tuple(self, no_net_client):
        """response_path=() so certs results don't look for a 'response' envelope."""
        r = no_net_client.certificates_search("# CertsQL-1.0\nx")
        assert r.response_path == ()


class TestCertsExceptionMessages:
    """ServiceException extracts a clean message from the new nested error shape."""

    def test_new_object_shape_str(self):
        """str(e) returns the message string, not the full dict."""
        from domaintools.exceptions import BadRequestException

        e = BadRequestException(400, {"error": {"code": "invalid_value", "message": "time window must not exceed 366 days"}})
        assert str(e) == "time window must not exceed 366 days"

    def test_new_object_shape_message_property(self):
        """e.message returns the same clean message."""
        from domaintools.exceptions import BadRequestException

        e = BadRequestException(400, {"error": {"code": "invalid_cursor", "message": "cursor is expired"}})
        assert e.message == "cursor is expired"

    def test_reason_dict_preserved(self):
        """e.reason still holds the full dict for callers who need the error code."""
        from domaintools.exceptions import BadRequestException

        reason = {"error": {"code": "invalid_value", "message": "bad input"}}
        e = BadRequestException(400, reason)
        assert e.reason == reason
        assert e.reason["error"]["code"] == "invalid_value"

    def test_plain_string_reason_unchanged(self):
        """A plain string reason (non-dict) is preserved as-is."""
        from domaintools.exceptions import BadRequestException

        e = BadRequestException(400, "something went wrong")
        assert str(e) == "something went wrong"
