"""Tests for the API umbrella class — composition, flat delegation, auth mode resolution."""

import pytest

from domaintools import API, AccountsAPI, CertsAPI, DetectAPI, DomainsAPI, FeedsAPI, IpsAPI, IrisAPI
from domaintools.auth.dt_auth import AuthMode, DTAuth
from domaintools.clients import METHOD_REGISTRY


class TestAPIConstruction:
    """API constructs all sub-clients sharing one DTAuth and one RateLimiter."""

    def test_constructs_without_error(self):
        API("user", "key")

    def test_sub_client_types(self):
        api = API("user", "key")
        assert isinstance(api.domains, DomainsAPI)
        assert isinstance(api.ips, IpsAPI)
        assert isinstance(api.iris, IrisAPI)
        assert isinstance(api.accounts, AccountsAPI)
        assert isinstance(api.detect, DetectAPI)
        assert isinstance(api.feeds, FeedsAPI)
        assert isinstance(api.certs, CertsAPI)

    def test_all_clients_share_same_auth(self):
        api = API("user", "key")
        auth = api._auth
        assert api.domains.auth is auth
        assert api.ips.auth is auth
        assert api.iris.auth is auth
        assert api.feeds.auth is auth
        assert api.detect.auth is auth
        assert api.accounts.auth is auth

    def test_all_clients_share_same_rate_limiter(self):
        api = API("user", "key")
        rl = api.domains._rate_limiter
        assert api.ips._rate_limiter is rl
        assert api.iris._rate_limiter is rl
        assert api.feeds._rate_limiter is rl
        assert api.detect._rate_limiter is rl
        assert api.accounts._rate_limiter is rl

    def test_feeds_rate_limit_disabled_by_default(self):
        api = API("user", "key")
        assert api.feeds.rate_limit is False

    def test_feeds_rate_limit_disabled_even_when_rate_limit_true(self):
        api = API("user", "key", rate_limit=True)
        assert api.feeds.rate_limit is False

    def test_standard_clients_inherit_rate_limit_flag(self):
        api_on = API("user", "key", rate_limit=True)
        assert api_on.domains.rate_limit is True
        api_off = API("user", "key", rate_limit=False)
        assert api_off.domains.rate_limit is False


class TestAPIAuthModeResolution:
    """API resolves auth modes per the v2 truth table (B1)."""

    def test_default_none_none_header_for_all(self):
        api = API("u", "k")
        assert api.domains.auth_mode == AuthMode.HEADER
        assert api.feeds.auth_mode == AuthMode.HEADER

    def test_false_false_plain_key_for_all(self):
        api = API("u", "k", always_sign_api_key=False, header_authentication=False)
        assert api.domains.auth_mode == AuthMode.PLAIN_KEY
        assert api.ips.auth_mode == AuthMode.PLAIN_KEY
        assert api.iris.auth_mode == AuthMode.PLAIN_KEY
        assert api.detect.auth_mode == AuthMode.PLAIN_KEY
        assert api.accounts.auth_mode == AuthMode.PLAIN_KEY
        assert api.feeds.auth_mode == AuthMode.PLAIN_KEY

    def test_sign_true_hmac_for_all(self):
        api = API("u", "k", always_sign_api_key=True)
        assert api.domains.auth_mode == AuthMode.HMAC
        assert api.feeds.auth_mode == AuthMode.HMAC

    def test_header_true_header_for_all(self):
        api = API("u", "k", header_authentication=True)
        assert api.domains.auth_mode == AuthMode.HEADER
        assert api.feeds.auth_mode == AuthMode.HEADER

    def test_sign_true_header_false_hmac_for_all(self):
        api = API("u", "k", always_sign_api_key=True, header_authentication=False)
        assert api.domains.auth_mode == AuthMode.HMAC
        assert api.feeds.auth_mode == AuthMode.HMAC

    def test_sign_false_header_none_plain_key_standard_header_feeds(self):
        api = API("u", "k", always_sign_api_key=False)
        assert api.domains.auth_mode == AuthMode.PLAIN_KEY
        assert api.feeds.auth_mode == AuthMode.HEADER

    def test_sign_false_header_true_header_for_all(self):
        api = API("u", "k", always_sign_api_key=False, header_authentication=True)
        assert api.domains.auth_mode == AuthMode.HEADER
        assert api.feeds.auth_mode == AuthMode.HEADER

    def test_sign_none_header_false_hmac_standard_plain_key_feeds(self):
        api = API("u", "k", header_authentication=False)
        assert api.domains.auth_mode == AuthMode.HMAC
        assert api.feeds.auth_mode == AuthMode.PLAIN_KEY

    def test_sign_true_and_header_true_raises(self):
        with pytest.raises(ValueError):
            API("u", "k", always_sign_api_key=True, header_authentication=True)


class TestAPIFlatDelegation:
    """Flat method calls resolve to the correct sub-client."""

    def test_flat_domain_search_is_callable(self):
        api = API("u", "k")
        assert callable(api.domain_search)

    def test_flat_nod_is_callable(self):
        api = API("u", "k")
        assert callable(api.nod)

    def test_flat_iris_investigate_is_callable(self):
        api = API("u", "k")
        assert callable(api.iris_investigate)

    def test_flat_iris_detect_monitors_is_callable(self):
        api = API("u", "k")
        assert callable(api.iris_detect_monitors)

    def test_flat_account_information_is_callable(self):
        api = API("u", "k")
        assert callable(api.account_information)

    def test_unknown_attr_raises_attribute_error(self):
        api = API("u", "k")
        with pytest.raises(AttributeError):
            _ = api.nonexistent_method_xyz

    def test_flat_delegate_targets_correct_client(self):
        from unittest.mock import patch

        api = API("u", "k")
        with patch.object(api.domains, "domain_search") as mock_ds:
            api.domain_search("test")
            mock_ds.assert_called_once_with("test")

        with patch.object(api.feeds, "nod") as mock_nod:
            api.nod(sessionID="x", after=-60)
            mock_nod.assert_called_once_with(sessionID="x", after=-60)


class TestAPIIrisNamespace:
    """api.iris is the IrisAPI instance, callable via __call__."""

    def test_iris_is_iris_api_instance(self):
        api = API("u", "k")
        assert isinstance(api.iris, IrisAPI)

    def test_iris_is_callable(self):
        api = API("u", "k")
        assert callable(api.iris)

    def test_iris_investigate_accessible_flat(self):
        api = API("u", "k")
        assert callable(api.iris_investigate)


class TestAPICompatProperties:
    """Compat read-only properties on the umbrella (G4)."""

    def test_limits_proxies_rate_limiter(self):
        api = API("u", "k")
        assert isinstance(api.limits, dict)

    def test_https_is_true(self):
        assert API("u", "k").https is True

    def test_rate_limit_property(self):
        api = API("u", "k", rate_limit=False)
        assert api.rate_limit is False

    def test_always_sign_api_key_proxy(self):
        api = API("u", "k")
        assert api.always_sign_api_key is False

        api2 = API("u", "k", always_sign_api_key=True)
        assert api2.always_sign_api_key is True

    def test_header_authentication_proxy(self):
        api = API("u", "k")
        assert api.header_authentication is True

        api2 = API("u", "k", header_authentication=False)
        assert api2.header_authentication is False


class TestMethodRegistry:
    """METHOD_REGISTRY is collision-free and covers expected methods."""

    def test_no_duplicate_method_names(self):
        seen = {}
        for name, client_attr in METHOD_REGISTRY.items():
            assert name not in seen, f"Collision: '{name}' on both '{seen.get(name)}' and '{client_attr}'"
            seen[name] = client_attr

    def test_domain_methods_point_to_domains(self):
        assert METHOD_REGISTRY["domain_search"] == "domains"
        assert METHOD_REGISTRY["whois"] == "domains"
        assert METHOD_REGISTRY["risk"] == "domains"

    def test_feeds_methods_point_to_feeds(self):
        assert METHOD_REGISTRY["nod"] == "feeds"
        assert METHOD_REGISTRY["nad"] == "feeds"
        assert METHOD_REGISTRY["noh"] == "feeds"

    def test_iris_methods_point_to_iris(self):
        assert METHOD_REGISTRY["iris_investigate"] == "iris"
        assert METHOD_REGISTRY["iris_enrich"] == "iris"
        assert METHOD_REGISTRY["iris_enrich_cli"] == "iris"

    def test_detect_methods_point_to_detect(self):
        assert METHOD_REGISTRY["iris_detect_monitors"] == "detect"
        assert METHOD_REGISTRY["iris_detect_new_domains"] == "detect"

    def test_ip_methods_point_to_ips(self):
        assert METHOD_REGISTRY["host_domains"] == "ips"
        assert METHOD_REGISTRY["reverse_ip_whois"] == "ips"

    def test_account_methods_point_to_accounts(self):
        assert METHOD_REGISTRY["account_information"] == "accounts"
        assert METHOD_REGISTRY["available_api_calls"] == "accounts"


class TestCertsRegistryAndDelegation:
    """METHOD_REGISTRY maps certs methods to 'certs'; flat delegation forwards correctly."""

    def test_registry_certificates_search(self):
        """METHOD_REGISTRY maps certificates_search to 'certs'."""
        assert METHOD_REGISTRY["certificates_search"] == "certs"

    def test_registry_certificates_events(self):
        """METHOD_REGISTRY maps certificates_events to 'certs'."""
        assert METHOD_REGISTRY["certificates_events"] == "certs"

    def test_certificates_search_is_callable_on_api(self):
        """API instance exposes certificates_search as a callable attribute."""
        assert hasattr(API, "certificates_search")
        api = API("u", "k")
        assert callable(api.certificates_search)

    def test_certificates_events_is_callable_on_api(self):
        """API instance exposes certificates_events as a callable attribute."""
        assert hasattr(API, "certificates_events")
        api = API("u", "k")
        assert callable(api.certificates_events)

    def test_flat_delegate_forwards_to_certs_client(self):
        """api.certificates_search() is forwarded to api.certs.certificates_search()."""
        from unittest.mock import patch

        api = API("u", "k")
        with patch.object(api.certs, "certificates_search") as mock_cs:
            api.certificates_search("# CertsQL-1.0\nx")
            mock_cs.assert_called_once_with("# CertsQL-1.0\nx")

    def test_flat_delegate_events_forwards_to_certs_client(self):
        """api.certificates_events() is forwarded to api.certs.certificates_events()."""
        from unittest.mock import patch

        api = API("u", "k")
        with patch.object(api.certs, "certificates_events") as mock_ce:
            api.certificates_events(hostname="example.com")
            mock_ce.assert_called_once_with(hostname="example.com")


class TestCertsAuthPinning:
    """api.certs.auth_mode is always HEADER regardless of umbrella auth flags."""

    @pytest.mark.parametrize(
        "kwargs",
        [
            {},
            {"always_sign_api_key": True},
            {"always_sign_api_key": False},
            {"always_sign_api_key": False, "header_authentication": False},
            {"header_authentication": False},
            {"header_authentication": True},
        ],
    )
    def test_certs_auth_is_always_header(self, kwargs):
        """api.certs.auth_mode == HEADER for all umbrella auth constructor combinations."""
        api = API("u", "k", **kwargs)
        assert api.certs.auth_mode == AuthMode.HEADER

    def test_certs_auth_pinned_after_always_sign_setter(self):
        """Setting api.always_sign_api_key = True does not change certs to HMAC."""
        api = API("u", "k")
        api.always_sign_api_key = True
        assert api.certs.auth_mode == AuthMode.HEADER

    def test_certs_auth_pinned_after_header_authentication_setter(self):
        """Setting api.header_authentication = False does not change certs from HEADER."""
        api = API("u", "k")
        api.header_authentication = False
        assert api.certs.auth_mode == AuthMode.HEADER

    def test_verify_ssl_propagates_to_certs(self):
        """api.verify_ssl = False still propagates to api.certs."""
        api = API("u", "k")
        api.verify_ssl = False
        assert api.certs.verify_ssl is False


class TestFlatCallParityWithV2:
    """Every v2 public method (except bare 'iris') is accessible on the umbrella."""

    V2_FLAT_METHODS = [
        "account_information",
        "available_api_calls",
        "brand_monitor",
        "domain_history",
        "domain_profile",
        "domain_search",
        "domainhotlist",
        "domainrdap",
        "domaindiscovery",
        "host_domains",
        "hosting_history",
        "ip_monitor",
        "ip_registrant_monitor",
        "iphotlist",
        "iprisk",
        "iris_detect_escalate_domains",
        "iris_detect_ignored_domains",
        "iris_detect_manage_watchlist_domains",
        "iris_detect_monitors",
        "iris_detect_new_domains",
        "iris_detect_watched_domains",
        "iris_enrich",
        "iris_enrich_cli",
        "iris_investigate",
        "name_server_monitor",
        "nod",
        "nad",
        "noh",
        "parsed_domain_rdap",
        "parsed_whois",
        "domain_risk",
        "realtime_domain_risk",
        "registrant_monitor",
        "reputation",
        "reverse_ip",
        "reverse_ip_whois",
        "reverse_name_server",
        "reverse_whois",
        "risk",
        "risk_evidence",
        "whois",
        "whois_history",
    ]

    def test_all_v2_methods_callable_on_umbrella(self):
        api = API("u", "k")
        missing = [m for m in self.V2_FLAT_METHODS if not callable(getattr(api, m, None))]
        assert missing == [], f"Missing or non-callable methods: {missing}"

    def test_iris_is_iris_api_not_a_plain_method(self):
        api = API("u", "k")
        assert isinstance(api.iris, IrisAPI)


class TestAPINewRateLimitKwargs:
    """New rate-limiting kwargs are forwarded to sub-clients and do not leak into default_parameters."""

    def test_new_kwargs_do_not_appear_in_default_parameters(self):
        """rate_limit_headroom, max_retries, retry_delay, strict_rate_limit are not query params."""
        api = API(
            "u",
            "k",
            rate_limit_headroom=0.8,
            max_retries=3,
            retry_delay=30.0,
            strict_rate_limit=True,
        )
        for name in ("rate_limit_headroom", "max_retries", "retry_delay", "strict_rate_limit"):
            assert name not in api.domains._default_parameters

    def test_max_retries_forwarded_to_sub_clients(self):
        """max_retries is accessible on sub-clients."""
        api = API("u", "k", max_retries=5)
        assert api.domains.max_retries == 5
        assert api.iris.max_retries == 5

    def test_retry_delay_forwarded(self):
        """retry_delay is forwarded to sub-clients."""
        api = API("u", "k", retry_delay=30.0)
        assert api.domains.retry_delay == 30.0

    def test_custom_rate_limiter_shared_across_non_feeds_clients(self):
        """A rate_limiter passed to API is shared across all non-feeds standard clients."""
        from domaintools.clients.base import RateLimiter

        custom_rl = RateLimiter()
        api = API("u", "k", rate_limiter=custom_rl)
        for client in (api.domains, api.ips, api.iris, api.accounts, api.detect, api.certs):
            assert client._rate_limiter is custom_rl

    def test_custom_rate_limiter_duck_typed_works(self):
        """A duck-typed rate_limiter (not a subclass) is accepted if it has the required methods."""

        class DuckLimiter:
            limits_set = False
            limits = {}

            def acquire(self, product):
                return 0

            def penalize(self, product, seconds):
                pass

            def set_limits(self, limits):
                pass

            def has_limits(self):
                return False

        dl = DuckLimiter()
        api = API("u", "k", rate_limiter=dl)
        assert api.domains._rate_limiter is dl

    def test_rate_limiter_missing_acquire_raises_type_error(self):
        """A rate_limiter missing the 'acquire' method raises TypeError at API construction."""

        class BadLimiter:
            limits_set = False
            limits = {}

            def penalize(self, product, seconds):
                pass

            def set_limits(self, limits):
                pass

            def has_limits(self):
                return False

        with pytest.raises(TypeError, match="acquire"):
            API("u", "k", rate_limiter=BadLimiter())

    def test_limits_and_limits_set_back_compat(self):
        """API.limits and API.limits_set back-compat properties still work."""
        api = API("u", "k")
        assert isinstance(api.limits, dict)
        assert api.limits_set is False
