"""Tests for domaintools.auth.dt_auth — pure unit tests, no HTTP."""

from unittest.mock import patch
from datetime import datetime, timezone

import pytest

from domaintools.auth.dt_auth import AuthMode, DTAuth

FROZEN_TIMESTAMP = "2024-01-01T00:00:00Z"
FROZEN_DT = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

# Pre-computed golden values derived from the v2 algorithm (api.py:217-224):
#   HMAC(key, username + timestamp + normalized_path, digestmod=hash).hexdigest()
GOLDEN_SHA256_STANDARD = "b012d602a8eb7ab94edffea9f7e72e0cc228957c6a4449b34ff48393bc17479c"
GOLDEN_SHA1_STANDARD = "a2165202170c1ccc26d767c583d35c560ad62d6f"
GOLDEN_SHA256_RTTF = "1de75b69372eacf58eb6cb940fba812f51a7ef4983f772c29e8559076856a542"


@pytest.fixture
def auth_sha256():
    return DTAuth("test_user", "test_key", key_sign_hash="sha256")


@pytest.fixture
def auth_sha1():
    return DTAuth("test_user", "test_key", key_sign_hash="sha1")


@pytest.fixture
def frozen_now():
    """Patches datetime.now() so sign() produces a deterministic timestamp."""
    with patch("domaintools.auth.dt_auth.datetime") as mock_dt:
        mock_dt.now.return_value.strftime.return_value = FROZEN_TIMESTAMP
        yield mock_dt


class TestConstruction:
    """Construction and eager key_sign_hash validation."""

    def test_invalid_key_sign_hash_raises_at_construction(self):
        with pytest.raises(ValueError, match="Invalid value 'md5'"):
            DTAuth("user", "key", key_sign_hash="md5")

    def test_valid_key_sign_hashes_construct_without_error(self):
        DTAuth("user", "key", key_sign_hash="sha256")
        DTAuth("user", "key", key_sign_hash="sha1")

    def test_none_username_constructs_without_error(self):
        DTAuth(None, "key")


class TestSign:
    """sign() — golden signature vectors and purity."""

    def test_sha256_standard_path(self, auth_sha256, frozen_now):
        result = auth_sha256.sign("/v1/iris-investigate/", {})
        assert result["signature"] == GOLDEN_SHA256_STANDARD
        assert result["timestamp"] == FROZEN_TIMESTAMP
        assert result["api_username"] == "test_user"

    def test_sha1_standard_path(self, auth_sha1, frozen_now):
        result = auth_sha1.sign("/v1/iris-investigate/", {})
        assert result["signature"] == GOLDEN_SHA1_STANDARD
        assert result["timestamp"] == FROZEN_TIMESTAMP

    def test_normalizes_slashless_rttf_path(self, auth_sha256, frozen_now):
        """Path without leading slash must be normalized before signing."""
        result = auth_sha256.sign("v1/feed/nod/", {})
        assert result["signature"] == GOLDEN_SHA256_RTTF

    def test_does_not_mutate_input_params(self, auth_sha256, frozen_now):
        original = {"foo": "bar"}
        auth_sha256.sign("/v1/iris-investigate/", original)
        assert original == {"foo": "bar"}


class TestApplyHMAC:
    """apply() — HMAC mode."""

    def test_adds_signature_params(self, auth_sha256, frozen_now):
        params, headers = auth_sha256.apply("/v1/iris-investigate/", {}, mode=AuthMode.HMAC)
        assert "timestamp" in params
        assert "signature" in params
        assert "api_username" in params
        assert params["api_username"] == "test_user"
        assert "X-Api-Key" not in headers


class TestApplyHeader:
    """apply() — HEADER mode."""

    def test_sets_x_api_key_header(self, auth_sha256):
        params, headers = auth_sha256.apply("/v1/feed/nod/", {}, mode=AuthMode.HEADER)
        assert headers.get("X-Api-Key") == "test_key"

    def test_omits_api_username_from_params(self, auth_sha256):
        params, headers = auth_sha256.apply("/v1/feed/nod/", {}, mode=AuthMode.HEADER)
        assert "api_username" not in params
        assert "timestamp" not in params
        assert "signature" not in params

    def test_none_username_works_for_header_mode(self):
        auth = DTAuth(None, "test_key")
        params, headers = auth.apply("/v1/feed/nod/", {}, mode=AuthMode.HEADER)
        assert headers.get("X-Api-Key") == "test_key"


class TestApplyPlainKey:
    """apply() — PLAIN_KEY mode."""

    def test_sets_api_key_in_params(self, auth_sha256):
        params, headers = auth_sha256.apply("/v1/iris-investigate/", {}, mode=AuthMode.PLAIN_KEY)
        assert params.get("api_key") == "test_key"

    def test_sets_api_username_in_params(self, auth_sha256):
        params, headers = auth_sha256.apply("/v1/iris-investigate/", {}, mode=AuthMode.PLAIN_KEY)
        assert params.get("api_username") == "test_user"

    def test_has_no_x_api_key_header(self, auth_sha256):
        params, headers = auth_sha256.apply("/v1/iris-investigate/", {}, mode=AuthMode.PLAIN_KEY)
        assert "X-Api-Key" not in headers

    def test_has_no_signature(self, auth_sha256):
        params, headers = auth_sha256.apply("/v1/iris-investigate/", {}, mode=AuthMode.PLAIN_KEY)
        assert "timestamp" not in params
        assert "signature" not in params


class TestNoneUsername:
    """Behaviour when username=None — allowed for HEADER, rejected for HMAC/PLAIN_KEY."""

    def test_hmac_raises_without_username(self):
        auth = DTAuth(None, "test_key")
        with pytest.raises(ValueError, match="username is required for HMAC"):
            auth.apply("/v1/iris-investigate/", {}, mode=AuthMode.HMAC)

    def test_plain_key_raises_without_username(self):
        auth = DTAuth(None, "test_key")
        with pytest.raises(ValueError, match="username is required for PLAIN_KEY"):
            auth.apply("/v1/iris-investigate/", {}, mode=AuthMode.PLAIN_KEY)

    def test_sign_raises_without_username(self):
        auth = DTAuth(None, "test_key")
        with pytest.raises(ValueError, match="username is required for HMAC"):
            auth.sign("/v1/iris-investigate/", {})


class TestApplyPurity:
    """apply() never mutates the caller's params dict."""

    def test_does_not_mutate_input_params(self, auth_sha256, frozen_now):
        original = {"existing": "value"}
        for mode in AuthMode:
            auth_sha256.apply("/v1/iris-investigate/", dict(original), mode=mode)
        assert original == {"existing": "value"}
