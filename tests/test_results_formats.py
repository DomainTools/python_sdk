"""Unit tests for Results format behavior (xml/html raw strings)"""

import pytest
from unittest.mock import MagicMock, patch

from domaintools.base_results import Results
from domaintools.results import GroupedIterable
from domaintools.exceptions import UnsupportedFormatOperation, ServiceException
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


# ---------------------------------------------------------------------------
# 1. data() / response() / str() return raw string for xml and html
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fmt,body", [("xml", XML_BODY), ("html", HTML_BODY)])
def test_raw_format_data_returns_string(fmt, body):
    r = _preloaded(fmt, body)
    assert r.data() == body


@pytest.mark.parametrize("fmt,body", [("xml", XML_BODY), ("html", HTML_BODY)])
def test_raw_format_response_returns_string(fmt, body):
    r = _preloaded(fmt, body)
    assert r.response() == body


@pytest.mark.parametrize("fmt,body", [("xml", XML_BODY), ("html", HTML_BODY)])
def test_raw_format_str_returns_string(fmt, body):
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
    body = "<xml><contact>admin@example.com</contact></xml>"
    r = _preloaded("xml", body)
    assert "admin@example.com" in r.emails()


# ---------------------------------------------------------------------------
# 4. B4 — format properties do not mutate source kwargs
# ---------------------------------------------------------------------------


def test_xml_property_does_not_mutate_source():
    r = _preloaded("json", '{"response": {}}')
    r._data = None  # not yet fetched; simulates a fresh result
    r.kwargs["format"] = "json"
    _ = r.xml
    assert r.kwargs.get("format") == "json", "r.xml must not remove format from r.kwargs"


def test_html_property_does_not_mutate_source():
    r = _preloaded("json", None)
    r._data = None
    r.kwargs["format"] = "json"
    _ = r.html
    assert r.kwargs.get("format") == "json"


def test_json_property_returns_self_when_data_loaded():
    r = _preloaded("json", {"response": {"x": 1}})
    assert r.json is r


def test_xml_property_returns_new_instance_with_correct_format():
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
    r = _preloaded("html", HTML_BODY)
    # must not raise ServiceException
    r.check_limit_exceeded()


def test_xml_limit_exceeded_raises():
    r = _preloaded("xml", XML_LIMIT_EXCEEDED)
    with pytest.raises(ServiceException) as exc_info:
        r.check_limit_exceeded()
    assert "Maximum 10000 returned" in str(exc_info.value)


def test_dict_limit_exceeded_via_response_key_raises():
    r = _preloaded("json", {"response": {"limit_exceeded": True, "message": "over limit"}})
    with pytest.raises(ServiceException):
        r.check_limit_exceeded()


def test_dict_top_level_limit_exceeded_raises():
    r = _preloaded("json", {"response": {}, "limit_exceeded": "yes"})
    with pytest.raises(ServiceException):
        r.check_limit_exceeded()


# ---------------------------------------------------------------------------
# 6. GroupedIterable with raw format raises UnsupportedFormatOperation
# ---------------------------------------------------------------------------


def test_grouped_iterable_raw_format_raises():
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
    mock_response = _xml_iris_mock_response()
    with patch("domaintools.base_results.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.post.return_value = mock_response
        result = api.iris_investigate(domain="example.com", format="xml")
        assert str(result) == XML_BODY


def test_iris_enrich_xml_returns_raw():
    mock_response = _xml_iris_mock_response()
    with patch("domaintools.base_results.Client") as mock_client:
        mock_client.return_value.__enter__.return_value.post.return_value = mock_response
        result = api.iris_enrich("example.com", format="xml")
        assert str(result) == XML_BODY
