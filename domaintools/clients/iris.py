from domaintools.auth.dt_auth import AuthMode
from domaintools.clients.base import BaseClient
from domaintools.decorators import api_endpoint, auto_patch_docstrings
from domaintools.filters import (
    DTResultFilter,
    filter_by_date_updated_after,
    filter_by_expire_date,
    filter_by_field,
    filter_by_riskscore,
)


@auto_patch_docstrings
class IrisAPI(BaseClient):
    DEFAULT_AUTH_MODE = AuthMode.HMAC
    SPEC_NAMES = ["iris"]

    def __call__(self, *args, **kwargs):
        import warnings

        warnings.warn(
            "api.iris() is deprecated. Use api.iris_investigate() or api.iris_enrich() instead.",
            DeprecationWarning,
            stacklevel=2,
        )

    def iris(
        self,
        domain=None,
        ip=None,
        email=None,
        nameserver=None,
        registrar=None,
        registrant=None,
        registrant_org=None,
        **kwargs,
    ):
        """Performs a search for the provided search terms ANDed together,
        returning the pivot engine row data for the resulting domains.
        """
        if (
            not domain
            and not ip
            and not email
            and not nameserver
            and not registrar
            and not registrant
            and not registrant_org
            and not kwargs
        ):
            raise ValueError("At least one search term must be specified")

        return self._results(
            "iris",
            "/v1/iris",
            domain=domain,
            ip=ip,
            email=email,
            nameserver=nameserver,
            registrar=registrar,
            registrant=registrant,
            registrant_org=registrant_org,
            items_path=("results",),
            **kwargs,
        )

    def iris_enrich(self, *domains, **kwargs):
        """Returns back enriched data related to the specified domains using our Iris Enrich service
        each domain should be passed in as an un-named argument to the method:
            iris_enrich('domaintools.com', 'google.com')
        """
        if not domains:
            raise ValueError("One or more domains to enrich must be provided")

        domains = ",".join(domains)
        data_updated_after = kwargs.get("data_updated_after", None)
        if hasattr(data_updated_after, "strftime"):
            data_updated_after = data_updated_after.strftime("%Y-%m-%d")

        results = self._results(
            "iris-enrich",
            "/v1/iris-enrich/",
            domain=domains,
            data_updated_after=data_updated_after,
            items_path=("results",),
            **kwargs,
        )

        if results.kwargs.get("format", "json") not in ("json", "jsonl"):
            return results

        risk_score = kwargs.pop("risk_score", {}) or None
        younger_than_date = kwargs.pop("younger_than_date", {}) or None
        older_than_date = kwargs.pop("older_than_date", {}) or None
        updated_after = kwargs.pop("updated_after", {}) or None
        include_domains_with_missing_field = kwargs.pop("include_domains_with_missing_field", {}) or None
        exclude_domains_with_missing_field = kwargs.pop("exclude_domains_with_missing_field", {}) or None

        filtered_results = DTResultFilter(result_set=results).by(
            [
                filter_by_riskscore(threshold=risk_score),
                filter_by_expire_date(date=younger_than_date, lookup_type="before"),
                filter_by_expire_date(date=older_than_date, lookup_type="after"),
                filter_by_date_updated_after(date=updated_after),
                filter_by_field(field=include_domains_with_missing_field, filter_type="include"),
                filter_by_field(field=exclude_domains_with_missing_field, filter_type="exclude"),
            ]
        )

        results["results"] = filtered_results
        results["results_count"] = len(filtered_results)

        return results

    def iris_enrich_cli(self, domains=None, **kwargs):
        """Returns back enriched data related to the specified domains using our Iris Enrich service.
        This is a CLI version of the iris_enrich method to help maintain backwards compatibility.
        """
        if not domains:
            raise ValueError("One or more domains to enrich must be provided")

        if isinstance(domains, (list, tuple)):
            domains = ",".join(domains)
        data_updated_after = kwargs.get("data_updated_after", None)
        if hasattr(data_updated_after, "strftime"):
            data_updated_after = data_updated_after.strftime("%Y-%m-%d")

        return self._results(
            "iris-enrich",
            "/v1/iris-enrich/",
            domain=domains,
            data_updated_after=data_updated_after,
            items_path=("results",),
            **kwargs,
        )

    @api_endpoint(spec_name="iris", path="/v1/iris-investigate/", methods="post")
    def iris_investigate(
        self,
        domains=None,
        data_updated_after=None,
        expiration_date=None,
        create_date=None,
        active=None,
        search_hash=None,
        risk_score_threshold=None,
        younger_than_date=None,
        older_than_date=None,
        updated_after=None,
        include_domains_with_missing_field=None,
        exclude_domains_with_missing_field=None,
        irisql=None,
        **kwargs,
    ):
        """Returns back a list of domains based on the provided filters."""
        if domains is None and "domain" in kwargs:
            domains = kwargs.pop("domain")

        if irisql is not None:
            if domains:
                print(
                    "Warning: irisql is set — ignoring 'domains' and other search parameters. "
                    "IrisQL query takes precedence."
                )
            return self._results(
                "iris-investigate",
                "/v1/iris-investigate/",
                items_path=("results",),
                irisql=irisql,
                **kwargs,
            )

        if search_hash:
            kwargs["search_hash"] = search_hash

        if not (kwargs or domains):
            raise ValueError("Need to define investigation using kwarg filters or domains")

        if isinstance(domains, (list, tuple)):
            domains = ",".join(domains)
        if hasattr(data_updated_after, "strftime"):
            data_updated_after = data_updated_after.strftime("%Y-%m-%d")
        if hasattr(expiration_date, "strftime"):
            expiration_date = expiration_date.strftime("%Y-%m-%d")
        if hasattr(create_date, "strftime"):
            create_date = create_date.strftime("%Y-%m-%d")
        if isinstance(active, bool):
            kwargs["active"] = str(active).lower()

        results = self._results(
            "iris-investigate",
            "/v1/iris-investigate/",
            domain=domains,
            data_updated_after=data_updated_after,
            expiration_date=expiration_date,
            create_date=create_date,
            items_path=("results",),
            **kwargs,
        )

        if results.kwargs.get("format", "json") not in ("json", "jsonl"):
            return results

        filtered_results = DTResultFilter(result_set=results).by(
            [
                filter_by_riskscore(threshold=risk_score_threshold),
                filter_by_expire_date(date=younger_than_date, lookup_type="before"),
                filter_by_expire_date(date=older_than_date, lookup_type="after"),
                filter_by_date_updated_after(date=updated_after),
                filter_by_field(field=include_domains_with_missing_field, filter_type="include"),
                filter_by_field(field=exclude_domains_with_missing_field, filter_type="exclude"),
            ]
        )

        results["results"] = filtered_results
        results["results_count"] = len(filtered_results)

        return results
