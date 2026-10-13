"""Unit tests for Results format behavior (xml/html raw strings)"""

import pytest
from unittest.mock import MagicMock, patch
from collections import OrderedDict

from domaintools.base_results import Results
from domaintools.results import GroupedIterable, ParsedWhois, ParsedDomainRdap, Reputation, FeedsResults
from domaintools.exceptions import UnsupportedFormatOperation, ServiceException, NotAuthorizedException
from domaintools.constants import RTTF_PRODUCTS_LIST
from tests.settings import api

XML_BODY = "<response><results><domain>google.com</domain></results></response>"
HTML_BODY = (
    "<html><head><title>Results</title></head>" "<body>some response body limit_exceeded text</body></html>"
)
XML_LIMIT_EXCEEDED = """<response>
  <limit_exceeded>1</limit_exceeded>
  <message>Maximum 10000 returned</message>
</response>"""


def _make_mock_api():
    mock_api = MagicMock()
    mock_api.rate_limit = False
    mock_api.verify_ssl = True
    mock_api.proxy_url = None
    mock_api.extra_request_params = {}
    mock_api.header_authentication = False
    mock_api.limits = {}
    return mock_api


def _preloaded(fmt, body):
    """Return a Results instance with _data already set (no HTTP needed)."""
    r = Results(
        api=_make_mock_api(),
        product="domain-search",
        url="https://api.domaintools.com/v1/domain-search/",
        format=fmt,
    )
    r._data = body
    r._status = 200
    return r


FEED_PRODUCT = "newly-observed-domains-feed-(api)"


def _parsed(cls, top_key, payload):
    """Return a ParsedWhois/ParsedDomainRdap with _data preloaded (no HTTP)."""
    r = cls(api=_make_mock_api(), product="parsed-whois", url="https://api.domaintools.com/v1/x/")
    r._data = {"response": {top_key: payload}}
    r._status = 200
    return r


def _stream_cm(status_code, lines, text="err"):
    cm = MagicMock()
    resp = cm.__enter__.return_value
    resp.status_code = status_code
    resp.iter_lines.return_value = iter(lines)
    resp.text = text
    return cm


# ---------------------------------------------------------------------------
# 1. data() / response() / str() return raw string for xml and html
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fmt,body", [("xml", XML_BODY), ("html", HTML_BODY)])
def test_raw_format_data_returns_string(fmt, body):
    """data() returns the raw string body unchanged for xml and html formats."""
    r = _preloaded(fmt, body)
    assert r.data() == body


@pytest.mark.parametrize("fmt,body", [("xml", XML_BODY), ("html", HTML_BODY)])
def test_raw_format_response_returns_string(fmt, body):
    """response() returns the raw string body unchanged for xml and html formats."""
    r = _preloaded(fmt, body)
    assert r.response() == body


@pytest.mark.parametrize("fmt,body", [("xml", XML_BODY), ("html", HTML_BODY)])
def test_raw_format_str_returns_string(fmt, body):
    """str() coercion returns the raw string body unchanged for xml and html formats."""
    r = _preloaded(fmt, body)
    assert str(r) == body


# ---------------------------------------------------------------------------
# 2. Dict/list ops raise UnsupportedFormatOperation (TypeError subclass)
# ---------------------------------------------------------------------------


def _xml_result():
    return _preloaded("xml", XML_BODY)


@pytest.mark.parametrize(
    "op,fn",
    [
        ("__getitem__", lambda r: r["x"]),
        ("__setitem__", lambda r: r.__setitem__("x", 1)),
        ("__delitem__", lambda r: r.__delitem__("x")),
        ("iteration via list()", lambda r: list(r)),
        ("__len__", lambda r: len(r)),
        ("items", lambda r: r.items()),
        ("values", lambda r: r.values()),
        ("get via Mapping.get", lambda r: r.get("x")),
        ("__contains__", lambda r: "x" in r),
        ("as_list", lambda r: r.as_list()),
    ],
)
def test_structured_ops_raise_on_raw_format(op, fn):
    """All dict/list operations raise UnsupportedFormatOperation (a TypeError) on xml results."""
    r = _xml_result()
    with pytest.raises(UnsupportedFormatOperation) as exc_info:
        fn(r)
    assert isinstance(
        exc_info.value, TypeError
    ), f"UnsupportedFormatOperation must be a TypeError for op={op!r}"


# ---------------------------------------------------------------------------
# 3. emails() works on raw text (no guard)
# ---------------------------------------------------------------------------


def test_emails_works_on_raw_format():
    """emails() extracts addresses from raw xml text without requiring dict parsing."""
    body = "<xml><contact>admin@example.com</contact></xml>"
    r = _preloaded("xml", body)
    assert "admin@example.com" in r.emails()


# ---------------------------------------------------------------------------
# 4. B4 — format properties do not mutate source kwargs
# ---------------------------------------------------------------------------


def test_xml_property_does_not_mutate_source():
    """Accessing r.xml does not remove or overwrite 'format' in the source result's kwargs."""
    r = _preloaded("json", '{"response": {}}')
    r._data = None  # not yet fetched; simulates a fresh result
    r.kwargs["format"] = "json"
    _ = r.xml
    assert r.kwargs.get("format") == "json", "r.xml must not remove format from r.kwargs"


def test_html_property_does_not_mutate_source():
    """Accessing r.html does not remove or overwrite 'format' in the source result's kwargs."""
    r = _preloaded("json", None)
    r._data = None
    r.kwargs["format"] = "json"
    _ = r.html
    assert r.kwargs.get("format") == "json"


def test_json_property_returns_self_when_data_loaded():
    """r.json returns the same object when the result is already loaded as json."""
    r = _preloaded("json", {"response": {"x": 1}})
    assert r.json is r


def test_xml_property_returns_new_instance_with_correct_format():
    """r.xml returns a new Results instance configured with format='xml'."""
    r = _preloaded("json", None)
    r._data = None
    r.kwargs["format"] = "json"
    xml_r = r.xml
    assert xml_r is not r
    assert xml_r.kwargs.get("format") == "xml"


# ---------------------------------------------------------------------------
# 5. check_limit_exceeded — HTML body with "response"+"limit_exceeded" does NOT raise
# ---------------------------------------------------------------------------


def test_html_body_with_limit_words_does_not_raise():
    """HTML body containing 'response' and 'limit_exceeded' as substrings does not trigger the limit check."""
    r = _preloaded("html", HTML_BODY)
    # must not raise ServiceException
    r.check_limit_exceeded()


def test_xml_limit_exceeded_raises():
    """XML body with a <limit_exceeded> element raises ServiceException with the embedded message."""
    r = _preloaded("xml", XML_LIMIT_EXCEEDED)
    with pytest.raises(ServiceException) as exc_info:
        r.check_limit_exceeded()
    assert "Maximum 10000 returned" in str(exc_info.value)


def test_dict_limit_exceeded_via_response_key_raises():
    """Dict response with limit_exceeded inside 'response' key raises ServiceException."""
    r = _preloaded("json", {"response": {"limit_exceeded": True, "message": "over limit"}})
    with pytest.raises(ServiceException):
        r.check_limit_exceeded()


def test_dict_top_level_limit_exceeded_raises():
    """Dict response with limit_exceeded at the top level (outside 'response') raises ServiceException."""
    r = _preloaded("json", {"response": {}, "limit_exceeded": "yes"})
    with pytest.raises(ServiceException):
        r.check_limit_exceeded()


# ---------------------------------------------------------------------------
# 6. GroupedIterable with raw format raises UnsupportedFormatOperation
# ---------------------------------------------------------------------------


def test_grouped_iterable_raw_format_raises():
    """Iterating a GroupedIterable with raw xml format raises UnsupportedFormatOperation."""
    r = GroupedIterable(
        api=_make_mock_api(),
        product="hosting-history",
        url="https://api.domaintools.com/v1/hosting-history/",
        format="xml",
    )
    r._data = XML_BODY
    r._status = 200
    with pytest.raises(UnsupportedFormatOperation):
        list(r)


# ---------------------------------------------------------------------------
# 7. iris_investigate / iris_enrich with format="xml" return without crashing
# ---------------------------------------------------------------------------


def _xml_iris_mock_response(body=XML_BODY):
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = body
    return mock_response


def test_iris_investigate_xml_returns_raw():
    """iris_investigate with format='xml' returns the raw XML string rather than raising."""
    mock_response = _xml_iris_mock_response()
    with patch("domaintools.base_results.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.post.return_value = mock_response
        result = api.iris_investigate(domain="example.com", format="xml")
        assert str(result) == XML_BODY


def test_iris_enrich_xml_returns_raw():
    """iris_enrich with format='xml' returns the raw XML string rather than raising."""
    mock_response = _xml_iris_mock_response()
    with patch("domaintools.base_results.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.post.return_value = mock_response
        result = api.iris_enrich("example.com", format="xml")
        assert str(result) == XML_BODY


def test_parsed_whois_flattened_returns_ordered_dict():
    """flattened() returns an OrderedDict with scalar fields passed through unchanged."""
    r = _parsed(ParsedWhois, "parsed_whois", {"domain": "e.com"})
    result = r.flattened()
    assert isinstance(result, OrderedDict)
    assert result == {"domain": "e.com"}


def test_parsed_whois_top_level_lists_pipe_joined():
    """flattened() joins top-level list fields (statuses, name_servers) with ' | ' and preserves date fields."""
    payload = {
        "domain": "e.com",
        "statuses": ["a", "b"],
        "name_servers": ["ns1", "ns2"],
        "created_date": "2000-01-01",
        "updated_date": "2020-01-01",
        "expired_date": "2030-01-01",
    }
    flat = _parsed(ParsedWhois, "parsed_whois", payload).flattened()
    assert flat["statuses"] == "a | b"
    assert flat["name_servers"] == "ns1 | ns2"
    assert flat["created_date"] == "2000-01-01"
    assert flat["updated_date"] == "2020-01-01"
    assert flat["expired_date"] == "2030-01-01"
    assert list(flat.keys()) == [
        "domain",
        "created_date",
        "updated_date",
        "expired_date",
        "statuses",
        "name_servers",
    ]


def test_parsed_whois_missing_keys_omitted():
    """flattened() returns an empty OrderedDict when the payload has no recognized keys."""
    flat = _parsed(ParsedWhois, "parsed_whois", {}).flattened()
    assert flat == {}


def test_parsed_whois_registrar_whitelisted_keys_only():
    """flattened() includes only whitelisted registrar sub-keys prefixed with 'registrar_'."""
    payload = {
        "registrar": {
            "name": "R",
            "iana_id": "1",
            "url": "u",
            "whois_server": "w",
            "abuse_contact_phone": "p",
            "abuse_contact_email": "e",
            "bogus": "x",
        }
    }
    flat = _parsed(ParsedWhois, "parsed_whois", payload).flattened()
    assert flat["registrar_name"] == "R"
    assert flat["registrar_iana_id"] == "1"
    assert flat["registrar_url"] == "u"
    assert flat["registrar_whois_server"] == "w"
    assert flat["registrar_abuse_contact_phone"] == "p"
    assert flat["registrar_abuse_contact_email"] == "e"
    assert "registrar_bogus" not in flat


def test_parsed_whois_dict_contacts():
    """flattened() prefixes dict-style contacts with role name, joins street lists, and drops unrecognized keys."""
    payload = {
        "contacts": {
            "registrant": {"name": "N", "street": ["a", "b"], "bogus": "x"},
            "admin": {},
        }
    }
    flat = _parsed(ParsedWhois, "parsed_whois", payload).flattened()
    assert flat == {"registrant_name": "N", "registrant_street": "a b"}


def test_parsed_whois_list_contacts_ip_style():
    """flattened() prefixes list-style contacts with their 'type' value and joins street lists with space."""
    payload = {"contacts": [{"type": "abuse", "name": "A", "email": "a@x", "street": ["s1", "s2"]}]}
    flat = _parsed(ParsedWhois, "parsed_whois", payload).flattened()
    assert flat["abuse_name"] == "A"
    assert flat["abuse_email"] == "a@x"
    assert flat["abuse_street"] == "s1 s2"


def test_parsed_whois_contacts_other_type_ignored():
    """flattened() silently ignores contacts when the value is neither a dict nor a list."""
    payload = {"contacts": "unexpected"}
    flat = _parsed(ParsedWhois, "parsed_whois", payload).flattened()
    assert flat == {}


def test_parsed_whois_network_single_key():
    """flattened() maps a single-key network entry to 'network_{id}' with the scalar value."""
    payload = {"networks": [{"id": "N1", "org": "Org"}]}
    flat = _parsed(ParsedWhois, "parsed_whois", payload).flattened()
    assert flat == {"network_N1": "Org"}


def test_parsed_whois_network_list_value_space_joined():
    """flattened() space-joins list values for a network entry keyed as 'network_{id}'."""
    payload = {"networks": [{"id": "N1", "asn": ["1", "2"]}]}
    flat = _parsed(ParsedWhois, "parsed_whois", payload).flattened()
    assert flat["network_N1"] == "1 2"


@pytest.mark.xfail(strict=True, reason="D1: every network key overwrites flat['network_{id}']")
def test_parsed_whois_networks_keep_every_field_d1():
    """Known defect D1: multi-field networks overwrite each other; per-field keys are not produced."""
    payload = {"networks": [{"id": "N1", "range": "1.0.0.0/8", "asn": ["1", "2"], "org": "Org"}]}
    flat = _parsed(ParsedWhois, "parsed_whois", payload).flattened()
    assert flat["network_N1_range"] == "1.0.0.0/8"
    assert flat["network_N1_asn"] == "1 2"
    assert flat["network_N1_org"] == "Org"


@pytest.mark.xfail(strict=True, reason="D2: 'abuse_mailbos' typo drops abuse_mailbox")
def test_parsed_whois_abuse_mailbox_kept_d2():
    """Known defect D2: 'abuse_mailbox' contact field is silently dropped due to a typo in the whitelist."""
    payload = {"contacts": [{"type": "abuse", "abuse_mailbox": "m@x"}]}
    flat = _parsed(ParsedWhois, "parsed_whois", payload).flattened()
    assert flat["abuse_abuse_mailbox"] == "m@x"


# ---------------------------------------------------------------------------
# 9. ParsedDomainRdap.flattened()
# ---------------------------------------------------------------------------


def test_rdap_top_level_lists_pipe_joined():
    """ParsedDomainRdap.flattened() joins list fields with ' | ' and passes scalar fields through."""
    payload = {
        "domain": "e.com",
        "handle": "H",
        "nameservers": ["ns1", "ns2"],
        "domain_statuses": ["active"],
        "emails": ["a@x", "b@x"],
        "dnssec": "unsigned",
    }
    flat = _parsed(ParsedDomainRdap, "parsed_domain_rdap", payload).flattened()
    assert flat["nameservers"] == "ns1 | ns2"
    assert flat["emails"] == "a@x | b@x"
    assert flat["domain_statuses"] == "active"
    assert flat["domain"] == "e.com"
    assert flat["handle"] == "H"
    assert flat["dnssec"] == "unsigned"


def test_rdap_empty_payload():
    """ParsedDomainRdap.flattened() returns an empty dict when the payload has no recognized keys."""
    flat = _parsed(ParsedDomainRdap, "parsed_domain_rdap", {}).flattened()
    assert flat == {}


def test_rdap_registrar_all_keys_prefixed():
    """ParsedDomainRdap.flattened() prefixes all registrar scalar keys with 'registrar_' without filtering."""
    payload = {"registrar": {"name": "R", "iana_id": "1", "anything": "x"}}
    flat = _parsed(ParsedDomainRdap, "parsed_domain_rdap", payload).flattened()
    assert flat == {"registrar_name": "R", "registrar_iana_id": "1", "registrar_anything": "x"}


def test_rdap_single_registrar_contact():
    """flattened() expands a single registrar contact into 'registrar_contacts_{field}' keys."""
    payload = {"registrar": {"contacts": [{"roles": ["abuse", "tech"], "email": "a@x"}]}}
    flat = _parsed(ParsedDomainRdap, "parsed_domain_rdap", payload).flattened()
    assert flat["registrar_contacts_roles"] == "abuse | tech"
    assert flat["registrar_contacts_email"] == "a@x"
    assert "registrar_contacts" not in flat


def test_rdap_contacts_indexed_from_one():
    """flattened() indexes multiple contacts starting at 1 as 'contact_{field}_{n}'."""
    payload = {
        "contacts": [
            {"roles": ["registrant"], "name": "N"},
            {"roles": ["admin"], "name": "M"},
        ]
    }
    flat = _parsed(ParsedDomainRdap, "parsed_domain_rdap", payload).flattened()
    assert flat == {
        "contact_roles_1": "registrant",
        "contact_name_1": "N",
        "contact_roles_2": "admin",
        "contact_name_2": "M",
    }


def test_rdap_empty_contacts_list():
    """flattened() returns an empty dict when the contacts list is empty."""
    payload = {"contacts": []}
    flat = _parsed(ParsedDomainRdap, "parsed_domain_rdap", payload).flattened()
    assert flat == {}


@pytest.mark.xfail(strict=True, reason="D3: registrar contacts have no index; last one wins")
def test_rdap_registrar_contacts_indexed_d3():
    """Known defect D3: multiple registrar contacts are not indexed so later entries overwrite earlier ones."""
    payload = {"registrar": {"contacts": [{"email": "a@x"}, {"email": "t@x"}]}}
    flat = _parsed(ParsedDomainRdap, "parsed_domain_rdap", payload).flattened()
    assert flat["registrar_contacts_email_1"] == "a@x"
    assert flat["registrar_contacts_email_2"] == "t@x"


@pytest.mark.parametrize("cls,key", [(ParsedWhois, "parsed_whois"), (ParsedDomainRdap, "parsed_domain_rdap")])
def test_flattened_raises_on_xml(cls, key):
    """flattened() raises UnsupportedFormatOperation when the result format is xml."""
    r = cls(api=_make_mock_api(), product="p", url="u", format="xml")
    r._data = XML_BODY
    r._status = 200
    with pytest.raises(UnsupportedFormatOperation):
        r.flattened()


# ---------------------------------------------------------------------------
# 10. Other result classes: Reputation, GroupedIterable, FeedsResults
# ---------------------------------------------------------------------------


def test_reputation_float_int():
    """Reputation supports float() and int() coercion from the risk_score field."""
    r = Reputation(api=_make_mock_api(), product="risk", url="u")
    r._data = {"response": {"risk_score": 42.7}}
    r._status = 200
    assert float(r) == 42.7
    assert int(r) == 42


def test_grouped_iterable_chains_lists():
    """GroupedIterable iteration yields (key, item) tuples chained across all list-valued response keys."""
    r = GroupedIterable(api=_make_mock_api(), product="hosting-history", url="u")
    r._data = {
        "response": {
            "ip_history": [{"a": 1}],
            "ns_history": [{"b": 2}, {"c": 3}],
            "domain": "x",
        }
    }
    r._status = 200
    assert list(r) == [
        ("ip_history", {"a": 1}),
        ("ns_history", {"b": 2}),
        ("ns_history", {"c": 3}),
    ]


def test_feeds_single_request_without_session():
    """FeedsResults without a sessionID makes exactly one request and stops even when the response is 206."""
    with patch("domaintools.results.httpx.stream") as stream:
        stream.side_effect = [_stream_cm(206, ["a"]), _stream_cm(200, ["b"])]
        r = FeedsResults(_make_mock_api(), FEED_PRODUCT, "u", response_path=(), after=-60)
        assert list(r.response()) == ["a"]
        assert stream.call_count == 1


def test_feeds_repeats_on_206_with_session_and_drops_from_beginning():
    """FeedsResults with sessionID repeats on 206 and removes fromBeginning from kwargs after first request."""
    with patch("domaintools.results.httpx.stream") as stream:
        stream.side_effect = [_stream_cm(206, ["a"]), _stream_cm(200, ["b"])]
        r = FeedsResults(
            _make_mock_api(), FEED_PRODUCT, "u", response_path=(), sessionID="s1", fromBeginning=True
        )
        assert list(r.response()) == ["a", "b"]
        assert stream.call_count == 2
        assert stream.call_args_list[0][1]["params"]["sessionID"] == "s1"
        assert stream.call_args_list[0][1]["params"]["fromBeginning"] is True
        assert "fromBeginning" not in r.kwargs
        assert r._status is None


def test_feeds_sets_identity_encoding_and_api_key_header():
    """FeedsResults sets Accept-Encoding: identity and X-Api-Key header when header_authentication is True."""
    api = _make_mock_api()
    api.header_authentication = True
    api.key = "k"
    with patch("domaintools.results.httpx.stream") as stream:
        stream.return_value = _stream_cm(200, [])
        list(FeedsResults(api, FEED_PRODUCT, "u", response_path=(), after=-60).response())
        headers = stream.call_args[1]["headers"]
        assert headers["Accept-Encoding"] == "identity"
        assert headers["X-Api-Key"] == "k"
        assert stream.call_args[0] == ("GET", "u")
        assert stream.call_args[1]["timeout"] is None


def test_feeds_csv_sets_accept_and_int_headers_param():
    """FeedsResults with output_format='csv' sets Accept: text/csv and converts headers=True to 1 in params."""
    with patch("domaintools.results.httpx.stream") as stream:
        stream.return_value = _stream_cm(200, [])
        r = FeedsResults(
            _make_mock_api(),
            FEED_PRODUCT,
            "u",
            response_path=(),
            after=-60,
            output_format="csv",
            headers=True,
        )
        list(r.response())
        headers = stream.call_args[1]["headers"]
        params = stream.call_args[1]["params"]
        assert headers["accept"] == "text/csv"
        assert params["headers"] == 1
        assert "output_format" not in params


def test_feeds_error_status_raises_with_body():
    """FeedsResults raises the appropriate ServiceException subclass with code and body on non-2xx status."""
    with patch("domaintools.results.httpx.stream") as stream:
        stream.return_value = _stream_cm(403, [], text="denied")
        r = FeedsResults(_make_mock_api(), FEED_PRODUCT, "u", response_path=(), after=-60)
        with pytest.raises(NotAuthorizedException) as exc_info:
            list(r.response())
        assert exc_info.value.code == 403
        assert exc_info.value.reason == "denied"
        assert stream.return_value.__enter__.return_value.read.called


def test_feeds_str():
    """str() on a FeedsResults returns a human-readable string with the product name."""
    r = FeedsResults(_make_mock_api(), FEED_PRODUCT, "u")
    assert str(r) == f"FeedsResults - {FEED_PRODUCT}"
