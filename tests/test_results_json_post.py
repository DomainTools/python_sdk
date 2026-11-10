"""Transport tests for the JSON POST branch in Results and AsyncResults.

Verifies that certificates-search/certificates-events products use session.post with a JSON
body, that transport params stay on the query string, and that non-certs products still use GET.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from domaintools.auth.dt_auth import DTAuth
from domaintools.clients.certs import CertsAPI
from domaintools.clients.domains import DomainsAPI


@pytest.fixture
def certs_client():
    """CertsAPI with rate_limit=False so no account prefetch happens."""
    return CertsAPI(DTAuth("u", "k"), rate_limit=False)


@pytest.fixture
def search_results(certs_client):
    """A lazy Results object for certificates_search without triggering HTTP."""
    return certs_client.certificates_search("# CertsQL-1.0\nx", limit=5)


class TestSyncJsonPost:
    """Results._make_request uses session.post with json= for JSON-POST products."""

    def test_post_called_not_get(self, search_results):
        """session.post is called; session.get is not called for a certs search."""
        with patch("domaintools.base_results.Client") as mock_client:
            session = mock_client.return_value.__enter__.return_value
            session.post.return_value = MagicMock(status_code=200, json=lambda: {"hits": []})
            search_results._make_request()
            session.post.assert_called_once()
            session.get.assert_not_called()

    def test_json_body_correct(self, search_results):
        """The json= kwarg in session.post contains the correct body dict."""
        with patch("domaintools.base_results.Client") as mock_client:
            session = mock_client.return_value.__enter__.return_value
            session.post.return_value = MagicMock(status_code=200, json=lambda: {"hits": []})
            search_results._make_request()
            _, call_kwargs = session.post.call_args
            assert call_kwargs["json"] == {"query_string": "# CertsQL-1.0\nx", "limit": 5}

    def test_transport_params_on_query_string_not_body(self, search_results):
        """app_name is in params; json_body and format are NOT in params."""
        with patch("domaintools.base_results.Client") as mock_client:
            session = mock_client.return_value.__enter__.return_value
            session.post.return_value = MagicMock(status_code=200, json=lambda: {"hits": []})
            search_results._make_request()
            _, call_kwargs = session.post.call_args
            params = call_kwargs["params"]
            assert "app_name" in params
            assert "json_body" not in params
            assert "format" not in params

    def test_x_api_key_header_sent(self, search_results):
        """X-Api-Key header is present in the POST request headers."""
        with patch("domaintools.base_results.Client") as mock_client:
            session = mock_client.return_value.__enter__.return_value
            session.post.return_value = MagicMock(status_code=200, json=lambda: {"hits": []})
            search_results._make_request()
            _, call_kwargs = session.post.call_args
            assert call_kwargs["headers"]["X-Api-Key"] == "k"


class TestAsyncJsonPost:
    """AsyncResults._make_async_request uses session.post for JSON-POST products."""

    @pytest.mark.asyncio
    async def test_async_post_called(self, search_results):
        """session.post is awaited and the response is returned; _data is set by __awaitable__, not here."""
        mock_session = AsyncMock()
        mock_response = MagicMock(status_code=200)
        mock_response.json.return_value = {"hits": []}
        mock_session.post.return_value = mock_response

        result = await search_results._make_async_request(mock_session)

        mock_session.post.assert_awaited_once()
        assert result.json() == {"hits": []}

    @pytest.mark.asyncio
    async def test_async_json_body_correct(self, search_results):
        """The json= kwarg in the async post contains the correct body dict."""
        mock_session = AsyncMock()
        mock_response = MagicMock(status_code=200)
        mock_response.json.return_value = {"hits": []}
        mock_session.post.return_value = mock_response

        await search_results._make_async_request(mock_session)

        _, call_kwargs = mock_session.post.call_args
        assert call_kwargs["json"] == {"query_string": "# CertsQL-1.0\nx", "limit": 5}


class TestIterationWithJsonPost:
    """Iteration and item access work correctly with response_path=() for certs results."""

    def test_iteration_uses_hits(self, search_results):
        """Iterating the results yields items from the 'hits' key."""
        with patch("domaintools.base_results.Client") as mock_client:
            session = mock_client.return_value.__enter__.return_value
            session.post.return_value = MagicMock(
                status_code=200,
                json=lambda: {"hits": [{"sha256": "a"}], "cursor": "n"},
            )
            result_list = list(search_results)
        assert result_list == [{"sha256": "a"}]

    def test_top_level_key_access(self, search_results):
        """results['cursor'] returns the top-level cursor value (response_path=())."""
        with patch("domaintools.base_results.Client") as mock_client:
            session = mock_client.return_value.__enter__.return_value
            session.post.return_value = MagicMock(
                status_code=200,
                json=lambda: {"hits": [{"sha256": "a"}], "cursor": "n"},
            )
            _ = list(search_results)
        assert search_results["cursor"] == "n"


class TestRegressionNonCertsProductUsesGet:
    """Non-certs products still use GET, not POST — the new branch is additive only."""

    def test_domain_search_uses_get(self):
        """domain_search calls session.get, not session.post."""
        client = DomainsAPI(DTAuth("u", "k"), rate_limit=False)
        results = client.domain_search("example")
        with patch("domaintools.base_results.Client") as mock_client:
            session = mock_client.return_value.__enter__.return_value
            session.get.return_value = MagicMock(
                status_code=200,
                json=lambda: {"response": {"results": []}},
            )
            results._make_request()
            session.get.assert_called_once()
            session.post.assert_not_called()
