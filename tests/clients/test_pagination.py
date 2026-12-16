"""Unit tests for PaginatedResults, CursorPaginatedResults, and OffsetPaginatedResults.

No real HTTP is used. domaintools.base_results.Client is patched with a side_effect
sequence so each page fetch consumes the next mock response.
"""

import asyncio
import pytest
from unittest.mock import MagicMock, AsyncMock, patch

from domaintools.auth.dt_auth import DTAuth
from domaintools.clients.iris import IrisAPI
from domaintools.clients.detect import DetectAPI
from domaintools.exceptions import BadRequestException
from domaintools.results import CursorPaginatedResults, OffsetPaginatedResults, Results

# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _auth():
    return DTAuth("test_user", "test_key")


def _iris_api():
    return IrisAPI(_auth(), rate_limit=False)


def _detect_api():
    return DetectAPI(_auth(), rate_limit=False)


def _mock_response(status_code=200, body=None):
    r = MagicMock()
    r.status_code = status_code
    if body is None:
        body = {}
    r.json.return_value = body
    r.text = str(body)
    r.headers = {}
    return r


class _FakeResults:
    """Lightweight stand-in for a pre-loaded Results object used in pagination tests.

    Supports both sync (.data() / ._data) and async (await obj) access.
    """

    def __init__(self, data_dict):
        self._data = data_dict

    def data(self):
        return self._data

    def __iter__(self):
        return iter([])

    def __await__(self):
        async def _inner():
            return self

        return _inner().__await__()


def _setup_client_mock(mock_client_cls, responses, method="post"):
    mock_session = MagicMock()
    mock_client_cls.return_value.__enter__ = MagicMock(return_value=mock_session)
    mock_client_cls.return_value.__exit__ = MagicMock(return_value=False)
    getattr(mock_session, method).side_effect = [_mock_response(200, b) for b in responses]
    return mock_session


def _cursor_result(api, all_results=True, max_pages=None, **extra_kwargs):
    return CursorPaginatedResults(
        api=api,
        product="iris-investigate",
        url="https://api.domaintools.com/v1/iris-investigate/",
        path="/v1/iris-investigate/",
        request_kwargs={"domain": "example.com"},
        all_results=all_results,
        max_pages=max_pages,
        response_path=("response",),
        items_path=("results",),
        domain="example.com",
        **extra_kwargs,
    )


def _offset_result(api, items_key, product, path, all_results=True, max_pages=None, **extra_kwargs):
    return OffsetPaginatedResults(
        api=api,
        product=product,
        url=f"https://api.domaintools.com{path}",
        path=path,
        items_key=items_key,
        request_kwargs={},
        all_results=all_results,
        max_pages=max_pages,
        response_path=(),
        items_path=(items_key,),
        **extra_kwargs,
    )


# ---------------------------------------------------------------------------
# Page body builders
# ---------------------------------------------------------------------------


def _cursor_page(results, has_more=False, position=None, total_count=10):
    body = {
        "response": {
            "results": results,
            "results_count": len(results),
            "has_more_results": has_more,
            "total_count": total_count,
        }
    }
    if position:
        body["response"]["position"] = position
    return body


class _PreloadedPage:
    """Minimal awaitable page stand-in for async tests.

    Returned by the api._results mock for pages 2+. ``await page`` returns
    self, and ``._data`` holds the already-parsed page dict.
    """

    def __init__(self, data):
        self._data = data

    def __await__(self):
        return self._coro().__await__()

    async def _coro(self):
        return self


def _offset_page(items_key, items, total_count=None, limit=100, offset=0):
    body = {
        items_key: items,
        "limit": limit,
        "offset": offset,
    }
    if items_key == "watchlist_domains":
        body["count"] = len(items)
    if total_count is not None:
        body["total_count"] = total_count
    return body


# ---------------------------------------------------------------------------
# CursorPaginatedResults tests
# ---------------------------------------------------------------------------


class TestCursorThreePages:
    def test_merged_results_length(self):
        """3 pages with 2 items each merge into 6 total items."""
        api = _iris_api()
        page1 = _cursor_page([{"d": "a1"}, {"d": "a2"}], has_more=True, position="p1")
        page2 = _cursor_page([{"d": "b1"}, {"d": "b2"}], has_more=True, position="p2")
        page3 = _cursor_page([{"d": "c1"}, {"d": "c2"}], has_more=False)

        with patch("domaintools.base_results.Client") as mc:
            sess = _setup_client_mock(mc, [page1, page2, page3], method="post")
            result = _cursor_result(api)
            result.data()

        assert len(result["results"]) == 6
        assert result["results_count"] == 6
        assert result["has_more_results"] is False
        assert "position" not in result.response()
        assert result.pages_fetched == 3

    def test_page2_carries_position_p1(self):
        """Page 2 request includes position=p1 from page 1."""
        api = _iris_api()
        page1 = _cursor_page([{"d": "a"}], has_more=True, position="p1")
        page2 = _cursor_page([{"d": "b"}], has_more=True, position="p2")
        page3 = _cursor_page([{"d": "c"}], has_more=False)

        with patch("domaintools.base_results.Client") as mc:
            sess = _setup_client_mock(mc, [page1, page2, page3], method="post")
            result = _cursor_result(api)
            result.data()

        # 3 POST calls total
        assert sess.post.call_count == 3
        # Page 2 POST data includes position=p1
        _, kw2 = sess.post.call_args_list[1]
        assert kw2.get("data", {}).get("position") == "p1"
        # Page 3 POST data includes position=p2
        _, kw3 = sess.post.call_args_list[2]
        assert kw3.get("data", {}).get("position") == "p2"

    def test_all_results_false_single_request(self):
        """all_results=False fetches only 1 page and sends no position or pagination kwargs on the wire."""
        api = _iris_api()
        page1 = _cursor_page([{"d": "a"}], has_more=True, position="p1")

        with patch("domaintools.base_results.Client") as mc:
            sess = _setup_client_mock(mc, [page1], method="post")
            result = _cursor_result(api, all_results=False)
            result.data()

        assert sess.post.call_count == 1
        assert result.pages_fetched == 1
        _, kw = sess.post.call_args
        sent = kw.get("data", {})
        assert "position" not in sent
        assert "all_results" not in sent
        assert "max_pages" not in sent

    def test_max_pages_cap_stops_early(self):
        """max_pages=2 stops after 2 pages even when page 2 says has_more_results=True."""
        api = _iris_api()
        page1 = _cursor_page([{"d": "a"}], has_more=True, position="p1")
        page2 = _cursor_page([{"d": "b"}], has_more=True, position="p2")

        with patch("domaintools.base_results.Client") as mc:
            sess = _setup_client_mock(mc, [page1, page2], method="post")
            result = _cursor_result(api, max_pages=2)
            result.data()

        assert sess.post.call_count == 2
        assert result.pages_fetched == 2
        assert len(result["results"]) == 2

    def test_max_pages_cap_logs_warning(self, caplog):
        """When max_pages cap is hit, a warning is logged with product name and page count."""
        import logging

        api = _iris_api()
        page1 = _cursor_page([{"d": "a"}], has_more=True, position="p1")
        page2 = _cursor_page([{"d": "b"}], has_more=True, position="p2")

        with patch("domaintools.base_results.Client") as mc:
            _setup_client_mock(mc, [page1, page2], method="post")
            result = _cursor_result(api, max_pages=2)
            with caplog.at_level(logging.WARNING, logger="domaintools.results"):
                result.data()

        assert "max_pages" in caplog.text

    def test_repeated_cursor_stops_and_warns(self, caplog):
        """Repeated position value from server stops pagination and logs a warning."""
        import logging

        api = _iris_api()
        page1 = _cursor_page([{"d": "a"}], has_more=True, position="same")
        page2 = _cursor_page([{"d": "b"}], has_more=True, position="same")

        with patch("domaintools.base_results.Client") as mc:
            sess = _setup_client_mock(mc, [page1, page2], method="post")
            result = _cursor_result(api)
            with caplog.at_level(logging.WARNING, logger="domaintools.results"):
                result.data()

        assert sess.post.call_count == 2
        assert "same position" in caplog.text

    def test_error_on_page2_raises_and_discards(self):
        """A 400 on page 2 raises BadRequestException; partial page-1 data is discarded."""
        api = _iris_api()
        page1 = _cursor_page([{"d": "a"}], has_more=True, position="p1")
        err_resp = _mock_response(400, {"error": {"message": "Bad request"}})

        with patch("domaintools.base_results.Client") as mc:
            sess = MagicMock()
            mc.return_value.__enter__ = MagicMock(return_value=sess)
            mc.return_value.__exit__ = MagicMock(return_value=False)
            sess.post.side_effect = [_mock_response(200, page1), err_resp]
            result = _cursor_result(api)
            with pytest.raises(BadRequestException):
                result.data()

        assert result._data is None

    def test_xml_format_single_page_no_merge(self):
        """format='xml' fetches exactly 1 page and returns raw string without merging."""
        api = _iris_api()
        xml_body = "<xml><response>hello</response></xml>"

        with patch("domaintools.base_results.Client") as mc:
            sess = MagicMock()
            mc.return_value.__enter__ = MagicMock(return_value=sess)
            mc.return_value.__exit__ = MagicMock(return_value=False)
            xml_resp = MagicMock()
            xml_resp.status_code = 200
            xml_resp.text = xml_body
            xml_resp.headers = {}
            sess.post.return_value = xml_resp
            result = _cursor_result(api, format="xml")
            data = result.data()

        assert data == xml_body
        assert sess.post.call_count == 1
        assert result.pages_fetched == 1

    def test_max_pages_zero_raises(self):
        """max_pages=0 raises ValueError at construction time."""
        with pytest.raises(ValueError, match="max_pages must be"):
            _cursor_result(_iris_api(), max_pages=0)


# ---------------------------------------------------------------------------
# Async CursorPaginatedResults tests
# ---------------------------------------------------------------------------


class TestCursorAsyncThreePages:
    @pytest.mark.asyncio
    async def test_async_merged_results_matches_sync(self):
        """Awaiting a 3-page CursorPaginatedResults yields the same merged result as the sync path.

        Page 1 goes through httpx.AsyncClient (imported inside PaginatedResults.__awaitable__).
        Pages 2+ are served by mocking api._results to return _PreloadedPage objects so
        domaintools_async.AsyncClient (captured at import time) is never called.
        """
        api = _iris_api()
        page1 = _cursor_page([{"d": "a1"}, {"d": "a2"}], has_more=True, position="p1")
        page2 = _cursor_page([{"d": "b1"}, {"d": "b2"}], has_more=True, position="p2")
        page3 = _cursor_page([{"d": "c1"}, {"d": "c2"}], has_more=False)

        later_pages = iter([_PreloadedPage(page2), _PreloadedPage(page3)])

        with patch("httpx.AsyncClient") as mc:
            sess = AsyncMock()
            mc.return_value.__aenter__ = AsyncMock(return_value=sess)
            mc.return_value.__aexit__ = AsyncMock(return_value=False)
            sess.post.return_value = _mock_response(200, page1)
            with patch.object(api, "_results", side_effect=lambda *a, **kw: next(later_pages)):
                result = _cursor_result(api)
                await result

        assert len(result["results"]) == 6
        assert result["has_more_results"] is False
        assert result.pages_fetched == 3


# ---------------------------------------------------------------------------
# OffsetPaginatedResults tests
# ---------------------------------------------------------------------------


OFFSET_PARAMS = [
    ("monitors", "iris-detect-monitors", "/v1/iris-detect/monitors/"),
    ("watchlist_domains", "iris-detect-new-domains", "/v1/iris-detect/domains/new/"),
    ("watchlist_domains", "iris-detect-watched-domains", "/v1/iris-detect/domains/watched/"),
    ("watchlist_domains", "iris-detect-ignored-domains", "/v1/iris-detect/domains/ignored/"),
]


class TestOffsetThreePages:
    @pytest.mark.parametrize("items_key,product,path", OFFSET_PARAMS)
    def test_total_count_250_fetches_three_pages(self, items_key, product, path):
        """total_count=250 with limit=100 triggers 3 GET requests and merges 250 items."""
        api = _detect_api()
        items_p1 = [{"id": i} for i in range(100)]
        items_p2 = [{"id": i} for i in range(100, 200)]
        items_p3 = [{"id": i} for i in range(200, 250)]
        page1 = _offset_page(items_key, items_p1, total_count=250, limit=100, offset=0)
        page2 = _offset_page(items_key, items_p2, total_count=250, limit=100, offset=100)
        page3 = _offset_page(items_key, items_p3, total_count=250, limit=100, offset=200)

        with patch("domaintools.base_results.Client") as mc:
            sess = _setup_client_mock(mc, [page1, page2, page3], method="get")
            result = _offset_result(api, items_key, product, path)
            result.data()

        assert sess.get.call_count == 3
        assert len(result[items_key]) == 250
        assert result.pages_fetched == 3

    @pytest.mark.parametrize("items_key,product,path", OFFSET_PARAMS)
    def test_short_page_stops_without_total_count(self, items_key, product, path):
        """When total_count is absent, a page shorter than limit signals the last page."""
        api = _detect_api()
        items_p1 = [{"id": i} for i in range(100)]
        items_p2 = [{"id": i} for i in range(100, 160)]
        page1 = _offset_page(items_key, items_p1, total_count=None, limit=100, offset=0)
        page2 = _offset_page(items_key, items_p2, total_count=None, limit=100, offset=100)

        with patch("domaintools.base_results.Client") as mc:
            sess = _setup_client_mock(mc, [page1, page2], method="get")
            result = _offset_result(api, items_key, product, path)
            result.data()

        assert sess.get.call_count == 2
        assert len(result[items_key]) == 160
        assert result.pages_fetched == 2

    @pytest.mark.parametrize("items_key,product,path", OFFSET_PARAMS)
    def test_empty_first_page_no_additional_requests(self, items_key, product, path):
        """An empty first page produces 1 request and an empty merged list."""
        api = _detect_api()
        page1 = _offset_page(items_key, [], total_count=0, limit=100, offset=0)

        with patch("domaintools.base_results.Client") as mc:
            sess = _setup_client_mock(mc, [page1], method="get")
            result = _offset_result(api, items_key, product, path)
            result.data()

        assert sess.get.call_count == 1
        assert result[items_key] == []
        assert result.pages_fetched == 1

    @pytest.mark.parametrize("items_key,product,path", OFFSET_PARAMS)
    def test_all_results_false_single_request(self, items_key, product, path):
        """all_results=False fetches only 1 page regardless of total_count."""
        api = _detect_api()
        page1 = _offset_page(items_key, [{"id": 1}] * 100, total_count=500, limit=100, offset=0)

        with patch("domaintools.base_results.Client") as mc:
            sess = _setup_client_mock(mc, [page1], method="get")
            result = _offset_result(api, items_key, product, path, all_results=False)
            result.data()

        assert sess.get.call_count == 1
        assert result.pages_fetched == 1

    @pytest.mark.parametrize("items_key,product,path", OFFSET_PARAMS)
    def test_merge_preserves_total_count(self, items_key, product, path):
        """After merge, total_count from the server is kept at the original value."""
        api = _detect_api()
        items_p1 = [{"id": i} for i in range(100)]
        items_p2 = [{"id": i} for i in range(100, 150)]
        page1 = _offset_page(items_key, items_p1, total_count=150, limit=100, offset=0)
        page2 = _offset_page(items_key, items_p2, total_count=150, limit=100, offset=100)

        with patch("domaintools.base_results.Client") as mc:
            sess = _setup_client_mock(mc, [page1, page2], method="get")
            result = _offset_result(api, items_key, product, path)
            result.data()

        assert result["total_count"] == 150
        assert len(result[items_key]) == 150


class TestOffsetAsync:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("items_key,product,path", OFFSET_PARAMS[:1])
    async def test_async_250_items_three_pages(self, items_key, product, path):
        """Awaiting an OffsetPaginatedResults over 250 items fetches 3 pages asynchronously.

        Page 1 goes through httpx.AsyncClient (local import in PaginatedResults.__awaitable__).
        Pages 2+ use _PreloadedPage mocks returned by api._results so no real HTTP is made.
        """
        api = _detect_api()
        items_p1 = [{"id": i} for i in range(100)]
        items_p2 = [{"id": i} for i in range(100, 200)]
        items_p3 = [{"id": i} for i in range(200, 250)]
        page1 = _offset_page(items_key, items_p1, total_count=250, limit=100, offset=0)
        page2 = _offset_page(items_key, items_p2, total_count=250, limit=100, offset=100)
        page3 = _offset_page(items_key, items_p3, total_count=250, limit=100, offset=200)

        later_pages = iter([_PreloadedPage(page2), _PreloadedPage(page3)])

        with patch("httpx.AsyncClient") as mc:
            sess = AsyncMock()
            mc.return_value.__aenter__ = AsyncMock(return_value=sess)
            mc.return_value.__aexit__ = AsyncMock(return_value=False)
            sess.get.return_value = _mock_response(200, page1)
            with patch.object(api, "_results", side_effect=lambda *a, **kw: next(later_pages)):
                result = _offset_result(api, items_key, product, path)
                await result

        assert len(result[items_key]) == 250
        assert result.pages_fetched == 3


# ---------------------------------------------------------------------------
# _clone regression tests
# ---------------------------------------------------------------------------


class TestCloneRegression:
    def test_cursor_clone_carries_pagination_kwargs(self):
        """CursorPaginatedResults._clone passes all_results and max_pages to the new instance."""
        api = _iris_api()
        result = _cursor_result(api, all_results=False, max_pages=5)
        cloned = result._clone(format="json")
        assert isinstance(cloned, CursorPaginatedResults)
        assert cloned._all_results is False
        assert cloned._max_pages == 5

    def test_offset_clone_carries_items_key(self):
        """OffsetPaginatedResults._clone passes items_key to the new instance."""
        api = _detect_api()
        result = _offset_result(api, "monitors", "iris-detect-monitors", "/v1/iris-detect/monitors/")
        cloned = result._clone(format="json")
        assert isinstance(cloned, OffsetPaginatedResults)
        assert cloned._items_key == "monitors"

    def test_base_results_clone_format_json(self):
        """Plain Results._clone(format='json') produces a new instance with format='json' in kwargs."""
        from domaintools_async import AsyncResults

        api = _iris_api()
        r = AsyncResults(
            api=api,
            product="domain-profile",
            url="https://api.domaintools.com/v1/example.com",
        )
        cloned = r._clone(format="json")
        assert cloned.kwargs.get("format") == "json"
        assert isinstance(cloned, AsyncResults)


# ---------------------------------------------------------------------------
# iter_pages() tests
# ---------------------------------------------------------------------------


class TestIterPages:
    def test_iter_pages_three_pages_yields_results_objects(self):
        """iter_pages() on a 3-page cursor result yields 3 Results objects."""
        api = _iris_api()
        page1 = _cursor_page([{"d": "a"}], has_more=True, position="p1")
        page2 = _cursor_page([{"d": "b"}], has_more=True, position="p2")
        page3 = _cursor_page([{"d": "c"}], has_more=False)

        with patch.object(
            api,
            "_results",
            side_effect=[
                _FakeResults(page1),
                _FakeResults(page2),
                _FakeResults(page3),
            ],
        ):
            result = _cursor_result(api)
            pages = list(result.iter_pages())

        assert len(pages) == 3
        assert all(hasattr(p, "_data") for p in pages)
        assert result.pages_fetched == 3

    def test_iter_pages_all_results_false_yields_one_page(self):
        """iter_pages() with all_results=False yields exactly 1 page."""
        api = _iris_api()
        page1 = _cursor_page([{"d": "a"}], has_more=True, position="p1")

        with patch.object(api, "_results", return_value=_FakeResults(page1)) as mock_results:
            result = _cursor_result(api, all_results=False)
            pages = list(result.iter_pages())

        assert len(pages) == 1
        assert mock_results.call_count == 1
        assert result.pages_fetched == 1

    def test_iter_pages_max_pages_cap_stops_early(self):
        """iter_pages() with max_pages=2 on 3 available pages yields 2 pages and logs warning."""
        import logging

        api = _iris_api()
        page1 = _cursor_page([{"d": "a"}], has_more=True, position="p1")
        page2 = _cursor_page([{"d": "b"}], has_more=True, position="p2")

        with patch.object(
            api,
            "_results",
            side_effect=[
                _FakeResults(page1),
                _FakeResults(page2),
            ],
        ):
            result = _cursor_result(api, max_pages=2)
            pages = list(result.iter_pages())

        assert len(pages) == 2
        assert result.pages_fetched == 2

    def test_iter_pages_max_pages_logs_warning(self, caplog):
        """iter_pages() logs a warning when the max_pages cap is reached."""
        import logging

        api = _iris_api()
        page1 = _cursor_page([{"d": "a"}], has_more=True, position="p1")
        page2 = _cursor_page([{"d": "b"}], has_more=True, position="p2")

        with patch.object(
            api,
            "_results",
            side_effect=[
                _FakeResults(page1),
                _FakeResults(page2),
            ],
        ):
            result = _cursor_result(api, max_pages=2)
            with caplog.at_level(logging.WARNING, logger="domaintools.results"):
                list(result.iter_pages())

        assert "max_pages" in caplog.text

    def test_iter_pages_offset_three_pages(self):
        """iter_pages() on a 3-page offset result yields 3 Results objects with correct pages_fetched."""
        api = _detect_api()
        items_key, product, path = "monitors", "iris-detect-monitors", "/v1/iris-detect/monitors/"
        p1 = _offset_page(items_key, [{"id": i} for i in range(100)], total_count=250, limit=100, offset=0)
        p2 = _offset_page(
            items_key, [{"id": i} for i in range(100, 200)], total_count=250, limit=100, offset=100
        )
        p3 = _offset_page(
            items_key, [{"id": i} for i in range(200, 250)], total_count=250, limit=100, offset=200
        )

        with patch.object(
            api,
            "_results",
            side_effect=[
                _FakeResults(p1),
                _FakeResults(p2),
                _FakeResults(p3),
            ],
        ):
            result = _offset_result(api, items_key, product, path)
            pages = list(result.iter_pages())

        assert len(pages) == 3
        assert result.pages_fetched == 3


# ---------------------------------------------------------------------------
# aiter_pages() tests
# ---------------------------------------------------------------------------


class TestAiterPages:
    @pytest.mark.asyncio
    async def test_aiter_pages_offset_three_pages(self):
        """aiter_pages() on a 3-page offset result yields 3 pages asynchronously."""
        api = _detect_api()
        items_key, product, path = "monitors", "iris-detect-monitors", "/v1/iris-detect/monitors/"
        p1 = _offset_page(items_key, [{"id": i} for i in range(100)], total_count=250, limit=100, offset=0)
        p2 = _offset_page(
            items_key, [{"id": i} for i in range(100, 200)], total_count=250, limit=100, offset=100
        )
        p3 = _offset_page(
            items_key, [{"id": i} for i in range(200, 250)], total_count=250, limit=100, offset=200
        )

        with patch.object(
            api,
            "_results",
            side_effect=[
                _FakeResults(p1),
                _FakeResults(p2),
                _FakeResults(p3),
            ],
        ):
            result = _offset_result(api, items_key, product, path)
            pages = []
            async for page in result.aiter_pages():
                pages.append(page)

        assert len(pages) == 3
        assert result.pages_fetched == 3

    @pytest.mark.asyncio
    async def test_aiter_pages_cursor_three_pages(self):
        """aiter_pages() on a 3-page cursor result yields 3 pages with correct merged item count."""
        api = _iris_api()
        page1 = _cursor_page([{"d": "a1"}, {"d": "a2"}], has_more=True, position="p1")
        page2 = _cursor_page([{"d": "b1"}, {"d": "b2"}], has_more=True, position="p2")
        page3 = _cursor_page([{"d": "c1"}, {"d": "c2"}], has_more=False)

        with patch.object(
            api,
            "_results",
            side_effect=[
                _FakeResults(page1),
                _FakeResults(page2),
                _FakeResults(page3),
            ],
        ):
            result = _cursor_result(api)
            pages = []
            async for page in result.aiter_pages():
                pages.append(page)

        assert len(pages) == 3
        assert result.pages_fetched == 3
        total_items = sum(len(p.data()["response"]["results"]) for p in pages)
        assert total_items == 6


# ---------------------------------------------------------------------------
# __iter__ streaming tests
# ---------------------------------------------------------------------------


class TestIterStreaming:
    def test_iter_unloaded_streams_items_without_accumulating(self):
        """Iterating an unloaded PaginatedResults streams items page by page; _data stays None."""
        api = _iris_api()
        page1 = _cursor_page([{"d": "a1"}, {"d": "a2"}], has_more=True, position="p1")
        page2 = _cursor_page([{"d": "b1"}, {"d": "b2"}], has_more=True, position="p2")
        page3 = _cursor_page([{"d": "c1"}, {"d": "c2"}], has_more=False)

        with patch.object(
            api,
            "_results",
            side_effect=[
                _FakeResults(page1),
                _FakeResults(page2),
                _FakeResults(page3),
            ],
        ):
            result = _cursor_result(api)
            items = []
            for item in result:
                items.append(item)

        assert len(items) == 6
        assert result._data is None

    def test_iter_already_loaded_falls_back_to_parent(self):
        """Iterating an already-loaded (via data()) PaginatedResults falls back to parent __iter__."""
        api = _iris_api()
        page1 = _cursor_page([{"d": "a"}], has_more=False)

        with patch("domaintools.base_results.Client") as mc:
            _setup_client_mock(mc, [page1], method="post")
            result = _cursor_result(api)
            result.data()

        assert result._data is not None
        items = []
        for item in result:
            items.append(item)
        assert items == [{"d": "a"}]
