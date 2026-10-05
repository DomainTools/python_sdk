from domaintools.auth.dt_auth import AuthMode
from domaintools.clients.base import BaseClient


class CertsAPI(BaseClient):
    """Stub client for the Certs API — real endpoints ship in v3.1."""

    DEFAULT_AUTH_MODE = AuthMode.HMAC
