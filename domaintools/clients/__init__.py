"""domaintools.clients — product client classes and shared method registry."""

import inspect

from domaintools.clients.accounts import AccountsAPI
from domaintools.clients.base import BaseClient, RateLimiter
from domaintools.clients.certs import CertsAPI
from domaintools.clients.detect import DetectAPI
from domaintools.clients.domains import DomainsAPI
from domaintools.clients.feeds import FeedsAPI
from domaintools.clients.ips import IpsAPI
from domaintools.clients.iris import IrisAPI

# ---------------------------------------------------------------------------
# Method registry
# name -> client attribute name on the API umbrella (e.g. "nod" -> "feeds")
# Built once at import time from each client class's public methods.
# A name collision across clients is a hard error (fail fast at import).
# ---------------------------------------------------------------------------

_CLIENT_CLASSES = [
    ("domains", DomainsAPI),
    ("ips", IpsAPI),
    ("iris", IrisAPI),
    ("accounts", AccountsAPI),
    ("detect", DetectAPI),
    ("feeds", FeedsAPI),
    ("certs", CertsAPI),
]

METHOD_REGISTRY: dict = {}

for _client_attr, _client_cls in _CLIENT_CLASSES:
    for _name, _obj in inspect.getmembers(_client_cls, predicate=inspect.isfunction):
        if _name.startswith("_"):
            continue
        if _name in METHOD_REGISTRY:
            raise ImportError(
                f"Method name collision: '{_name}' exists on both "
                f"'{METHOD_REGISTRY[_name]}' and '{_client_attr}' clients."
            )
        METHOD_REGISTRY[_name] = _client_attr

__all__ = [
    "BaseClient",
    "RateLimiter",
    "DomainsAPI",
    "IpsAPI",
    "IrisAPI",
    "AccountsAPI",
    "DetectAPI",
    "FeedsAPI",
    "CertsAPI",
    "METHOD_REGISTRY",
]
