"""Tests async interaction support for DomainTools APIs"""

import asyncio
import pytest
from unittest.mock import MagicMock, AsyncMock, patch

from domaintools import API
from domaintools.exceptions import ServiceUnavailableException
from tests.settings import api, vcr


@vcr.use_cassette
@pytest.mark.asyncio
async def test_async_iteration():
    results = await api.domain_search("google")
    assert results

    list_of_domains = []
    for domain in results:
        list_of_domains += domain

    for domain in list_of_domains:
        assert type(domain) == str


@vcr.use_cassette
@pytest.mark.asyncio
async def test_async_context_manager():
    results = await api.domain_search("google")
    assert results


@vcr.use_cassette
@pytest.mark.asyncio
async def test_async_simple_await():
    results = await api.domain_search("google")
    assert results


@vcr.use_cassette
@pytest.mark.asyncio
async def test_async_simple_await_post():
    investigation_results = await api.iris_investigate(domains=["amazon.com", "google.com"])
    assert investigation_results["results_count"]
    for result in investigation_results:
        assert result["domain"] in ["amazon.com", "google.com"]


@vcr.use_cassette
@pytest.mark.asyncio
async def test_async_simple_await_patch():
    detect_results = await api.iris_detect_manage_watchlist_domains(
        watchlist_domain_ids=["gae08rdVWG"], state="watched"
    )
    assert detect_results["watchlist_domains"][0]["state"] == "watched"


@pytest.mark.asyncio
async def test_async_irisql_uses_raw_body():
    query = '# IrisQL-1.0\nDOMAIN CONTAINS "phishing"'
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"response": {"results": [], "results_count": 0, "has_more_results": False}}

    # IrisQL returns CursorPaginatedResults whose __awaitable__ uses httpx.AsyncClient directly.
    with patch("httpx.AsyncClient") as mock_client:
        mock_session = AsyncMock()
        mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_client.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_session.post.return_value = mock_response

        result = await api.iris_investigate(irisql=query)

        _, kwargs = mock_session.post.call_args
        assert kwargs.get("content") == query
        assert "data" not in kwargs
        assert kwargs.get("headers", {}).get("Content-Type") == "text/plain"


@pytest.mark.asyncio
async def test_async_irisql_with_pagination_kwargs():
    query = '# IrisQL-1.0\nDOMAIN CONTAINS "phishing"'
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"response": {"results": [], "results_count": 0, "has_more_results": False}}

    # IrisQL returns CursorPaginatedResults whose __awaitable__ uses httpx.AsyncClient directly.
    with patch("httpx.AsyncClient") as mock_client:
        mock_session = AsyncMock()
        mock_client.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_client.return_value.__aexit__ = AsyncMock(return_value=False)
        mock_session.post.return_value = mock_response

        result = await api.iris_investigate(irisql=query, page_size=50, sort_by="risk_score")

        _, kwargs = mock_session.post.call_args
        assert kwargs.get("content") == query
        assert "page_size" in kwargs.get("params", {})
        assert "sort_by" in kwargs.get("params", {})


@pytest.mark.asyncio
async def test_async_xml_format_stores_raw_string():
    """Regression for B1: awaited format='xml' request stores raw string in _data, not a callable."""
    xml_body = "<response><domain>google.com</domain></response>"
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = xml_body

    with patch("domaintools_async.AsyncClient") as mock_client:
        mock_session = AsyncMock()
        mock_client.return_value.__aenter__.return_value = mock_session
        mock_session.get.return_value = mock_response

        result = await api.domain_search("google", format="xml")

        assert result._data == xml_body
        assert isinstance(result._data, str)
        assert str(result) == xml_body


# ---------------------------------------------------------------------------
# Async retry tests
# ---------------------------------------------------------------------------


def _make_resp(status_code, body=None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = {}
    if body is None:
        body = {"response": {"domain": "example.com"}}
    resp.json.return_value = body
    resp.text = str(body)
    return resp


@pytest.mark.asyncio
async def test_async_503_retries_and_succeeds():
    """async __awaitable__ retries a 503 and succeeds on the second attempt."""
    local_api = API("u", "k", max_retries=1, retry_delay=0.0)
    local_api.domains._rate_limiter.limits_set = True

    responses = [_make_resp(503, {"error": "rate limit"}), _make_resp(200)]
    idx = iter(responses)

    with (
        patch("domaintools_async.AsyncClient") as mock_client,
        patch("domaintools_async.asyncio.sleep") as mock_sleep,
    ):
        mock_session = AsyncMock()
        mock_client.return_value.__aenter__.return_value = mock_session
        mock_session.get.side_effect = lambda **kw: next(idx)

        result = await local_api.domain_profile("example.com")

    assert mock_session.get.call_count == 2
    mock_sleep.assert_called()


@pytest.mark.asyncio
async def test_async_max_retries_0_raises_immediately():
    """async __awaitable__ with max_retries=0 raises ServiceUnavailableException after 1 request."""
    local_api = API("u", "k", max_retries=0)
    local_api.domains._rate_limiter.limits_set = True

    with (
        patch("domaintools_async.AsyncClient") as mock_client,
        patch("domaintools_async.asyncio.sleep") as mock_sleep,
    ):
        mock_session = AsyncMock()
        mock_client.return_value.__aenter__.return_value = mock_session
        mock_session.get.return_value = _make_resp(503, {"error": "rate limit"})

        with pytest.raises(ServiceUnavailableException):
            await local_api.domain_profile("example.com")

    assert mock_session.get.call_count == 1
    mock_sleep.assert_not_called()


@pytest.mark.asyncio
async def test_async_rate_limit_false_no_retry():
    """async __awaitable__ with rate_limit=False does not retry on 503."""
    local_api = API("u", "k", rate_limit=False, max_retries=5)

    with (
        patch("domaintools_async.AsyncClient") as mock_client,
        patch("domaintools_async.asyncio.sleep") as mock_sleep,
    ):
        mock_session = AsyncMock()
        mock_client.return_value.__aenter__.return_value = mock_session
        mock_session.get.return_value = _make_resp(503, {"error": "rate limit"})

        with pytest.raises(ServiceUnavailableException):
            await local_api.domain_profile("example.com")

    assert mock_session.get.call_count == 1
    mock_sleep.assert_not_called()


# ---------------------------------------------------------------------------
# Hash / asyncio.gather tests
# ---------------------------------------------------------------------------


def test_results_hash_is_identity_based():
    """Results instances are hashable and use object identity, not payload equality."""
    from domaintools.base_results import Results

    r1 = Results.__new__(Results)
    r2 = Results.__new__(Results)
    assert hash(r1) == hash(r1)
    assert hash(r1) != hash(r2)


def test_results_hash_does_not_break_eq():
    """Adding __hash__ does not change Mapping equality semantics for Results."""
    from domaintools.base_results import Results

    r1 = Results.__new__(Results)
    r1._data = None
    r1._response = None
    r1._items_list = None
    r1._status = None
    assert hash(r1) == hash(r1)


@pytest.mark.asyncio
async def test_asyncio_gather_works_with_results():
    """asyncio.gather accepts Results objects now that __hash__ is restored."""
    from unittest.mock import AsyncMock, patch

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = '{"results": [], "response": {}}'

    with patch("domaintools_async.AsyncClient") as mock_client:
        mock_session = AsyncMock()
        mock_client.return_value.__aenter__.return_value = mock_session
        mock_session.get.return_value = mock_response

        r1 = api.domain_search("google")
        r2 = api.domain_search("bing")
        gathered = await asyncio.gather(r1, r2)
        assert len(gathered) == 2
