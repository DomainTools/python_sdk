from urllib.parse import quote

from domaintools.clients.base import BaseClient
from domaintools.utils import validate_domain_or_ip


class IpsAPI(BaseClient):
    def ip_monitor(self, query, days_back=0, page=1, **kwargs):
        """Pass in the IP Address you wish to query ( i.e. 199.30.228.112 )."""
        return self._results(
            "ip-monitor",
            "/v1/ip-monitor",
            query=query,
            days_back=days_back,
            page=page,
            items_path=("alerts",),
            **kwargs,
        )

    def ip_registrant_monitor(
        self,
        query,
        days_back=0,
        search_type="all",
        server=None,
        country=None,
        org=None,
        page=1,
        include_total_count=False,
        **kwargs,
    ):
        """Query based on free text query terms"""
        return self._results(
            "ip-registrant-monitor",
            "/v1/ip-registrant-monitor",
            query=query,
            days_back=days_back,
            search_type=search_type,
            server=server,
            country=country,
            org=org,
            page=page,
            include_total_count=include_total_count,
            **kwargs,
        )

    def host_domains(self, ip=None, limit=None, **kwargs):
        """Pass in an IP address."""
        return self._results("reverse-ip", "/v1/{}/host-domains".format(quote(validate_domain_or_ip(str(ip)), safe="")), limit=limit, **kwargs)

    def reverse_ip_whois(
        self,
        query=None,
        ip=None,
        country=None,
        server=None,
        include_total_count=False,
        page=1,
        **kwargs,
    ):
        """Pass in an IP address or a list of free text query terms."""
        if (ip and query) or not (ip or query):
            raise ValueError("Query or IP Address (but not both) must be defined")

        return self._results(
            "reverse-ip-whois",
            "/v1/reverse-ip-whois",
            query=query,
            ip=ip,
            country=country,
            server=server,
            include_total_count=include_total_count,
            page=page,
            items_path=("records",),
            **kwargs,
        )
