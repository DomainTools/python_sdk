"""DomainTools Official Python API"""

from domaintools._version import current
from domaintools.api import API
from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients import (
    AccountsAPI,
    CertsAPI,
    DetectAPI,
    DomainsAPI,
    FeedsAPI,
    IpsAPI,
    IrisAPI,
)

__version__ = current

__all__ = [
    "API",
    "DTAuth",
    "AuthMode",
    "DomainsAPI",
    "IpsAPI",
    "IrisAPI",
    "AccountsAPI",
    "DetectAPI",
    "FeedsAPI",
    "CertsAPI",
]
