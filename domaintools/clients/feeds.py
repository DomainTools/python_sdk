from domaintools.auth.dt_auth import AuthMode
from domaintools.clients.base import BaseClient
from domaintools.constants import ENDPOINT_TO_SOURCE_MAP, Endpoint, OutputFormat
from domaintools.results import FeedsResults
from domaintools.utils import validate_feeds_parameters


class FeedsAPI(BaseClient):
    DEFAULT_AUTH_MODE = AuthMode.HEADER

    def __init__(self, auth, *, rate_limit: bool = False, **kwargs):
        super().__init__(auth, rate_limit=rate_limit, **kwargs)

    def nod(self, **kwargs) -> FeedsResults:
        """Returns back list of the newly observed domains feed."""
        validate_feeds_parameters(kwargs)
        endpoint = kwargs.pop("endpoint", Endpoint.FEED.value)
        source = ENDPOINT_TO_SOURCE_MAP.get(endpoint)

        if endpoint == Endpoint.DOWNLOAD.value:
            return self._results(
                f"newly-observed-domains-feed-({source.value})",
                f"v1/{endpoint}/nod/",
                response_path=("response",),
                limit=kwargs.get("limit"),
            )

        if kwargs.get("output_format", OutputFormat.JSONL.value) != OutputFormat.CSV.value:
            kwargs.pop("headers", None)

        return self._results(
            f"newly-observed-domains-feed-({source.value})",
            f"v1/{endpoint}/nod/",
            response_path=(),
            cls=FeedsResults,
            **kwargs,
        )

    def nad(self, **kwargs) -> FeedsResults:
        """Returns back list of the newly active domains feed."""
        validate_feeds_parameters(kwargs)
        endpoint = kwargs.pop("endpoint", Endpoint.FEED.value)
        source = ENDPOINT_TO_SOURCE_MAP.get(endpoint).value

        if endpoint == Endpoint.DOWNLOAD.value:
            return self._results(
                f"newly-active-domains-feed-({source})",
                f"v1/{endpoint}/nad/",
                response_path=("response",),
                limit=kwargs.get("limit"),
            )

        if kwargs.get("output_format", OutputFormat.JSONL.value) != OutputFormat.CSV.value:
            kwargs.pop("headers", None)

        return self._results(
            f"newly-active-domains-feed-({source})",
            f"v1/{endpoint}/nad/",
            response_path=(),
            cls=FeedsResults,
            **kwargs,
        )

    def domainrdap(self, **kwargs) -> FeedsResults:
        """Returns changes to global domain registration information."""
        validate_feeds_parameters(kwargs)
        endpoint = kwargs.pop("endpoint", Endpoint.FEED.value)
        source = ENDPOINT_TO_SOURCE_MAP.get(endpoint).value

        if endpoint == Endpoint.DOWNLOAD.value:
            return self._results(
                f"domain-registration-data-access-protocol-feed-({source})",
                f"v1/{endpoint}/domainrdap/",
                response_path=("response",),
                limit=kwargs.get("limit"),
            )

        return self._results(
            f"domain-registration-data-access-protocol-feed-({source})",
            f"v1/{endpoint}/domainrdap/",
            response_path=(),
            cls=FeedsResults,
            **kwargs,
        )

    def domaindiscovery(self, **kwargs) -> FeedsResults:
        """Returns new domains as they are either discovered in domain registration information."""
        validate_feeds_parameters(kwargs)
        endpoint = kwargs.pop("endpoint", Endpoint.FEED.value)
        source = ENDPOINT_TO_SOURCE_MAP.get(endpoint).value

        if endpoint == Endpoint.DOWNLOAD.value:
            return self._results(
                f"real-time-domain-discovery-feed-({source})",
                f"v1/{endpoint}/domaindiscovery/",
                response_path=("response",),
                limit=kwargs.get("limit"),
            )

        if kwargs.get("output_format", OutputFormat.JSONL.value) != OutputFormat.CSV.value:
            kwargs.pop("headers", None)

        return self._results(
            f"real-time-domain-discovery-feed-({source})",
            f"v1/{endpoint}/domaindiscovery/",
            response_path=(),
            cls=FeedsResults,
            **kwargs,
        )

    def noh(self, **kwargs) -> FeedsResults:
        """Returns back list of the newly observed hostnames feed."""
        validate_feeds_parameters(kwargs)
        endpoint = kwargs.pop("endpoint", Endpoint.FEED.value)
        source = ENDPOINT_TO_SOURCE_MAP.get(endpoint).value

        if endpoint == Endpoint.DOWNLOAD.value:
            return self._results(
                f"newly-observed-hosts-feed-({source})",
                f"v1/{endpoint}/noh/",
                response_path=("response",),
                limit=kwargs.get("limit"),
            )

        if kwargs.get("output_format", OutputFormat.JSONL.value) != OutputFormat.CSV.value:
            kwargs.pop("headers", None)

        return self._results(
            f"newly-observed-hosts-feed-({source})",
            f"v1/{endpoint}/noh/",
            response_path=(),
            cls=FeedsResults,
            **kwargs,
        )

    def domain_risk(self, **kwargs) -> FeedsResults:
        """Returns back list of the realtime domain risk feed."""
        validate_feeds_parameters(kwargs)
        endpoint = kwargs.pop("endpoint", Endpoint.FEED.value)
        source = ENDPOINT_TO_SOURCE_MAP.get(endpoint).value

        if endpoint == Endpoint.DOWNLOAD.value:
            return self._results(
                f"real-time-domain-risk-({source})",
                f"v1/{endpoint}/domainrisk/",
                response_path=("response",),
                limit=kwargs.get("limit"),
                page=kwargs.get("page"),
                prefix=kwargs.get("prefix"),
            )

        if kwargs.get("output_format", OutputFormat.JSONL.value) != OutputFormat.CSV.value:
            kwargs.pop("headers", None)

        return self._results(
            f"real-time-domain-risk-({source})",
            f"v1/{endpoint}/domainrisk/",
            response_path=(),
            cls=FeedsResults,
            **kwargs,
        )

    def realtime_domain_risk(self, **kwargs) -> FeedsResults:
        """Deprecated. Use domain_risk() instead. Will be removed in the next major version."""
        import warnings
        warnings.warn(
            "realtime_domain_risk() is deprecated; use domain_risk() instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        return self.domain_risk(**kwargs)

    def domainhotlist(self, **kwargs) -> FeedsResults:
        """Returns back list of domain hotlist feed."""
        validate_feeds_parameters(kwargs)
        endpoint = kwargs.pop("endpoint", Endpoint.FEED.value)
        source = ENDPOINT_TO_SOURCE_MAP.get(endpoint).value

        if endpoint == Endpoint.DOWNLOAD.value:
            return self._results(
                f"real-time-domain-hotlist-({source})",
                f"v1/{endpoint}/domainhotlist/",
                response_path=("response",),
                limit=kwargs.get("limit"),
                page=kwargs.get("page"),
                prefix=kwargs.get("prefix"),
            )

        if kwargs.get("output_format", OutputFormat.JSONL.value) != OutputFormat.CSV.value:
            kwargs.pop("headers", None)

        return self._results(
            f"real-time-domain-hotlist-({source})",
            f"v1/{endpoint}/domainhotlist/",
            response_path=(),
            cls=FeedsResults,
            **kwargs,
        )

    def iphotlist(self, **kwargs) -> FeedsResults:
        """Returns back list of ip hotlist feed."""
        validate_feeds_parameters(kwargs)
        endpoint = kwargs.pop("endpoint", Endpoint.FEED.value)
        source = ENDPOINT_TO_SOURCE_MAP.get(endpoint).value

        if endpoint == Endpoint.DOWNLOAD.value:
            return self._results(
                f"real-time-ip-hotlist-({source})",
                f"v1/{endpoint}/iphotlist/",
                response_path=("response",),
                limit=kwargs.get("limit"),
                page=kwargs.get("page"),
                prefix=kwargs.get("prefix"),
            )

        if kwargs.get("output_format", OutputFormat.JSONL.value) != OutputFormat.CSV.value:
            kwargs.pop("headers", None)

        return self._results(
            f"real-time-ip-hotlist-({source})",
            f"v1/{endpoint}/iphotlist/",
            response_path=(),
            cls=FeedsResults,
            **kwargs,
        )

    def iprisk(self, **kwargs) -> FeedsResults:
        """Returns back list of domain hotlist feed."""
        validate_feeds_parameters(kwargs)
        endpoint = kwargs.pop("endpoint", Endpoint.FEED.value)
        source = ENDPOINT_TO_SOURCE_MAP.get(endpoint).value

        if endpoint == Endpoint.DOWNLOAD.value:
            return self._results(
                f"real-time-ip-risk-({source})",
                f"v1/{endpoint}/iprisk/",
                response_path=("response",),
                limit=kwargs.get("limit"),
                page=kwargs.get("page"),
                prefix=kwargs.get("prefix"),
            )

        if kwargs.get("output_format", OutputFormat.JSONL.value) != OutputFormat.CSV.value:
            kwargs.pop("headers", None)

        return self._results(
            f"real-time-ip-risk-({source})",
            f"v1/{endpoint}/iprisk/",
            response_path=(),
            cls=FeedsResults,
            **kwargs,
        )
