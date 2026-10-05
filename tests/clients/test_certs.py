"""Tests for domaintools.clients.certs — stub class."""

import pytest

from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients.certs import CertsAPI


@pytest.fixture
def auth():
    return DTAuth("test_user", "test_key")


class TestCertsAPIStub:
    """CertsAPI is a valid BaseClient stub with no endpoint methods."""

    def test_constructs_without_error(self, auth):
        c = CertsAPI(auth)
        assert c is not None

    def test_default_auth_mode_is_hmac(self, auth):
        c = CertsAPI(auth)
        assert c.auth_mode == AuthMode.HMAC

    def test_has_no_public_endpoint_methods(self, auth):
        import inspect

        c = CertsAPI(auth)
        public_methods = [
            name
            for name, obj in inspect.getmembers(c, predicate=inspect.ismethod)
            if not name.startswith("_")
            and name not in ("auth_mode", "key", "rate_limit", "limits", "verify_ssl", "proxy_url",
                             "header_authentication", "extra_request_params")
        ]
        assert public_methods == []
