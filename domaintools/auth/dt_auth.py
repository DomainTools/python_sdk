from datetime import datetime, timezone
from enum import Enum
from hashlib import sha1, sha256
from hmac import new as hmac
from typing import Dict, Optional, Tuple

AVAILABLE_KEY_SIGN_HASHES = ["sha1", "sha256"]

_HASH_MAP = {"sha1": sha1, "sha256": sha256}


class AuthMode(Enum):
    HMAC = "hmac"
    HEADER = "header"
    PLAIN_KEY = "plain_key"


class DTAuth:
    """Owns credentials and the signing algorithm.  Pure — no per-request mutation of self."""

    def __init__(
        self,
        username: Optional[str],
        key: str,
        *,
        key_sign_hash: str = "sha256",
    ):
        if key_sign_hash not in AVAILABLE_KEY_SIGN_HASHES:
            raise ValueError(
                "Invalid value '{0}' for 'key_sign_hash'. "
                "Values available are {1}".format(key_sign_hash, ",".join(AVAILABLE_KEY_SIGN_HASHES))
            )
        self.username = username
        self.key = key
        self.key_sign_hash = key_sign_hash

    def sign(self, path: str, params: Dict) -> Dict:
        """Return a copy of params with api_username, timestamp, and signature added.

        Path is normalized to a leading '/' before signing (v2 parity).
        """
        if self.username is None:
            raise ValueError(
                "username is required for HMAC authentication. "
                "Provide a username via DTAuth(username, key), or pass "
                "auth_mode=AuthMode.HEADER to the client constructor to use header authentication instead."
            )
        sign_path = path if path.startswith("/") else f"/{path}"
        params_copy = dict(params)
        params_copy["api_username"] = self.username
        params_copy["timestamp"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        params_copy["signature"] = hmac(
            self.key.encode("utf8"),
            "".join([self.username, params_copy["timestamp"], sign_path]).encode("utf8"),
            digestmod=_HASH_MAP[self.key_sign_hash],
        ).hexdigest()
        return params_copy

    def apply(self, path: str, params: Dict, *, mode: AuthMode) -> Tuple[Dict, Dict]:
        """Single entry point for auth.  Returns (params_copy, headers).

        Pure function of its arguments — does not mutate self or the caller's params dict.
        """
        params_copy = dict(params)
        headers: Dict[str, str] = {}

        if mode == AuthMode.HMAC:
            params_copy = self.sign(path, params_copy)
        elif mode == AuthMode.HEADER:
            headers["X-Api-Key"] = self.key
        elif mode == AuthMode.PLAIN_KEY:
            if self.username is None:
                raise ValueError("username is required for PLAIN_KEY authentication")
            params_copy["api_username"] = self.username
            params_copy["api_key"] = self.key

        return params_copy, headers
