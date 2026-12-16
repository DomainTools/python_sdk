"""DomainTools Official Python API"""

from importlib.metadata import version as _pkg_version

__version__ = _pkg_version("domaintools_python_sdk")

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
    RateLimiter,
)
from domaintools.exceptions import RateLimitConfigurationError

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
    "RateLimiter",
    "RateLimitConfigurationError",
]
