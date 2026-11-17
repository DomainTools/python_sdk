from urllib.parse import quote

from domaintools.clients.base import BaseClient
from domaintools.results import GroupedIterable, ParsedDomainRdap, ParsedWhois, Reputation
from domaintools.utils import validate_domain_or_ip


def delimited(items, character="|"):
    return character.join(items) if type(items) in (list, tuple, set) else items


class DomainsAPI(BaseClient):
    def brand_monitor(self, query, exclude=None, domain_status=None, days_back=None, **kwargs):
        """Pass in one or more terms as a list or separated by the pipe character ( | )"""
        if exclude is None:
            exclude = []
        return self._results(
            "mark-alert",
            "/v1/mark-alert",
            query=delimited(query),
            exclude=delimited(exclude),
            domain_status=domain_status,
            days_back=days_back,
            items_path=("alerts",),
            **kwargs,
        )

    def domain_profile(self, query, **kwargs):
        """Returns a profile for the specified domain name"""
        return self._results("domain-profile", "/v1/{}".format(quote(validate_domain_or_ip(str(query)), safe="")))

    def domain_history(
        self,
        query,
        include_fields=None,
        exclude_fields=None,
        page_size=None,
        offset=None,
        next=None,
        parsed_whois=None,
        parsed_domain_rdap=None,
        **kwargs,
    ):
        """Returns the history of changes for a given domain name."""
        return self._results(
            "domain-history",
            "/v1/domain-history",
            domain=query,
            include_fields=include_fields,
            exclude_fields=exclude_fields,
            page_size=page_size,
            offset=offset,
            next=next,
            parsed_whois=parsed_whois,
            parsed_domain_rdap=parsed_domain_rdap,
            items_path=("changes",),
            **kwargs,
        )

    def domain_search(
        self,
        query,
        exclude_query=None,
        max_length=25,
        min_length=2,
        has_hyphen=True,
        has_number=True,
        active_only=False,
        deleted_only=False,
        anchor_left=False,
        anchor_right=False,
        page=1,
        **kwargs,
    ):
        """Each term in the query string must be at least three characters long."""
        if exclude_query is None:
            exclude_query = []
        return self._results(
            "domain-search",
            "/v2/domain-search",
            query=delimited(query, " "),
            exclude_query=delimited(exclude_query, " "),
            max_length=max_length,
            min_length=min_length,
            has_hyphen=has_hyphen,
            has_number=has_number,
            active_only=active_only,
            deleted_only=deleted_only,
            anchor_left=anchor_left,
            anchor_right=anchor_right,
            page=page,
            items_path=("results",),
            **kwargs,
        )

    def hosting_history(self, query, **kwargs):
        """Returns the hosting history from the given domain name"""
        return self._results(
            "hosting-history",
            "/v1/{}/hosting-history".format(quote(validate_domain_or_ip(str(query)), safe="")),
            cls=GroupedIterable,
            **kwargs,
        )

    def name_server_monitor(self, query, days_back=0, page=1, **kwargs):
        """Pass in the hostname of the Name Server you wish to query ( i.e. dynect.net )."""
        return self._results(
            "name-server-monitor",
            "/v1/name-server-monitor",
            query=query,
            days_back=days_back,
            page=page,
            items_path=("alerts",),
            **kwargs,
        )

    def parsed_whois(self, query, **kwargs):
        """Pass in a domain name"""
        return self._results(
            "parsed-whois",
            "/v1/{}/whois/parsed".format(quote(validate_domain_or_ip(str(query)), safe="")),
            cls=ParsedWhois,
            **kwargs,
        )

    def parsed_domain_rdap(self, query, **kwargs):
        """Pass in a domain name to see the most recent Domain-RDAP registration record"""
        return self._results(
            "parsed-domain-rdap",
            "/v1/{}/rdap/parsed/".format(quote(validate_domain_or_ip(str(query)), safe="")),
            cls=ParsedDomainRdap,
            **kwargs,
        )

    def registrant_monitor(self, query, exclude=None, days_back=0, limit=None, **kwargs):
        """One or more terms as a Python list or separated by the pipe character ( | )."""
        if exclude is None:
            exclude = []
        return self._results(
            "registrant-alert",
            "/v1/registrant-alert",
            query=delimited(query),
            exclude=delimited(exclude),
            days_back=days_back,
            limit=limit,
            items_path=("alerts",),
            **kwargs,
        )

    def reputation(self, query, include_reasons=False, **kwargs):
        """Pass in a domain name to see its reputation score"""
        return self._results(
            "reputation",
            "/v1/reputation",
            domain=query,
            include_reasons=include_reasons,
            cls=Reputation,
            **kwargs,
        )

    def reverse_ip(self, domain=None, limit=None, **kwargs):
        """Pass in a domain name."""
        return self._results("reverse-ip", "/v1/{}/reverse-ip".format(quote(validate_domain_or_ip(str(domain)), safe="")), limit=limit, **kwargs)

    def reverse_name_server(self, query, limit=None, **kwargs):
        """Pass in a domain name or a name server."""
        return self._results(
            "reverse-name-server",
            "/v1/{}/name-server-domains".format(quote(validate_domain_or_ip(str(query)), safe="")),
            items_path=("primary_domains",),
            limit=limit,
            **kwargs,
        )

    def reverse_whois(self, query, exclude=None, scope="current", mode="purchase", **kwargs):
        """List of one or more terms to search for in the Whois record."""
        if exclude is None:
            exclude = []
        return self._results(
            "reverse-whois",
            "/v1/reverse-whois",
            terms=delimited(query),
            exclude=delimited(exclude),
            scope=scope,
            mode=mode,
            **kwargs,
        )

    def whois(self, query, **kwargs):
        """Pass in a domain name or an IP address to perform a whois lookup."""
        return self._results("whois", "/v1/{}/whois".format(quote(validate_domain_or_ip(str(query)), safe="")), **kwargs)

    def whois_history(self, query, mode=None, sort=None, offset=None, limit=None, **kwargs):
        """Pass in a domain name."""
        return self._results(
            "whois-history",
            "/v1/{}/whois/history".format(quote(validate_domain_or_ip(str(query)), safe="")),
            mode=mode,
            sort=sort,
            offset=offset,
            limit=limit,
            items_path=("history",),
            **kwargs,
        )

    def risk(self, domain, **kwargs):
        """Returns back the risk score for a given domain"""
        return self._results(
            "risk",
            "/v1/risk",
            items_path=("components",),
            domain=domain,
            cls=Reputation,
            **kwargs,
        )

    def risk_evidence(self, domain, **kwargs):
        """Returns back the detailed risk evidence associated with a given domain"""
        return self._results(
            "risk-evidence",
            "/v1/risk/evidence/",
            items_path=("components",),
            domain=domain,
            **kwargs,
        )
