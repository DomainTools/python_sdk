from domaintools.auth.dt_auth import AuthMode
from domaintools.clients.base import BaseClient


class CertsAPI(BaseClient):
    """Client for the DomainTools Certs API.

    Exposes certificate search and event endpoints using X-Api-Key header authentication.
    Auth is pinned to HEADER mode and is not affected by ``always_sign_api_key`` or
    ``header_authentication`` on the parent ``API`` instance.
    """

    DEFAULT_AUTH_MODE = AuthMode.HEADER

    def certificates_search(self, query_string, select=None, sort=None, limit=None, cursor=None, **kwargs):
        """Search certificates using a CertsQL query string.

        The query is sent as a JSON POST body to ``/v1/certificates/search``.
        Authentication uses the ``X-Api-Key`` header.

        ``query_string`` must begin with the ``# CertsQL-1.0`` header line::

            results = api.certs.certificates_search(
                '# CertsQL-1.0\nsha256 equals "abc123..."'
            )

        ``select`` — a comma-separated string or list of field names to include in the
        response. String form: ``"sha256,validity_not_before"`` is split on ``,`` and stripped.

        ``sort`` — a comma-separated string of ``field`` or ``field:asc|desc`` items, e.g.
        ``"validity_not_before:desc,sha256"``. A list of dicts (``[{"field": "x", "order": "asc"}]``)
        is forwarded unchanged. ``order`` must be ``asc`` or ``desc`` (case-insensitive);
        other values raise ``ValueError``. The server validates sort fields and raises
        ``BadRequestException`` (code ``invalid_sort_field``) for unsupported fields. Sortable
        fields: ``sha256``, ``validity_not_before``, ``validity_not_after``,
        ``validity_duration_days``, ``public_key_bits``, ``issuer_common_name``,
        ``subject_common_name``, ``issuer_organization``, ``subject_organization``,
        ``issuer_locality``, ``subject_locality``, ``issuer_state_or_province``,
        ``subject_state_or_province``. Use ``certificates_search_schema()`` for the
        authoritative list.

        **Response fields** (all accessible via ``results["key"]`` or ``results.data()["key"]``):

        - ``results["hits"]`` — list of matching certificate records (same as ``list(results)``).
        - ``results["total"]["value"]`` — match count as an integer.
        - ``results["total"]["relation"]`` — ``"eq"`` when the count is exact;
          ``"gte"`` when there are at least 10,000 matches (server stops counting at 10,000).
          Always check ``relation`` before treating the count as exact.
        - ``results["cursor"]`` — opaque continuation token, or ``None`` on the last page.

        Pagination is manual. Pass ``results["cursor"]`` back as ``cursor=`` with the same
        query and sort to retrieve the next page. Continue until ``cursor`` is ``None``.
        The SDK does not auto-paginate.

        The ``format`` kwarg is not supported; certs responses are JSON-only. Passing it
        forwards it into the request body, which the server may reject.

        :param query_string: CertsQL expression starting with ``# CertsQL-1.0``.
        :param select: Field names to include (string or list).
        :param sort: Sort specification (string or list of dicts).
        :param limit: Maximum number of results to return.
        :param cursor: Opaque pagination cursor from a previous response.
        :param kwargs: Additional body parameters forwarded as native JSON types.
        :raises ValueError: If ``query_string`` is missing, empty, or lacks the required header.
        :raises ValueError: If ``sort`` contains an invalid order value.
        :raises BadRequestException: If the server rejects the CertsQL query (e.g. invalid sort field,
            unsupported operator, negation-only query, or multiple predicates on one line).
        """
        if not isinstance(query_string, str) or not query_string.strip():
            raise ValueError("A CertsQL query string must be provided")
        if query_string.splitlines()[0].strip() != "# CertsQL-1.0":
            raise ValueError("query_string must begin with the '# CertsQL-1.0' header line")

        if select is not None:
            if isinstance(select, str):
                select = [item.strip() for item in select.split(",") if item.strip()]
            else:
                select = list(select)

        if sort is not None:
            if isinstance(sort, str):
                parsed_sort = []
                for item in sort.split(","):
                    item = item.strip()
                    if not item:
                        continue
                    if ":" in item:
                        field, order = item.split(":", 1)
                        order = order.lower()
                        if order not in ("asc", "desc"):
                            raise ValueError(
                                f"Invalid sort order {order!r} in {item!r}; must be 'asc' or 'desc'"
                            )
                        parsed_sort.append({"field": field, "order": order})
                    else:
                        parsed_sort.append({"field": item})
                sort = parsed_sort

        body = {"query_string": query_string}
        if select is not None:
            body["select"] = select
        if sort is not None:
            body["sort"] = sort
        if limit is not None:
            body["limit"] = limit
        if cursor is not None:
            body["cursor"] = cursor
        for k, v in kwargs.items():
            if v is not None:
                body[k] = v

        return self._results(
            "certificate-search",
            "/v1/certificates/search",
            items_path=("hits",),
            response_path=(),
            json_body=body,
        )

    def certificates_events(self, sha256=None, hostname=None, ip=None, ctl=False, **kwargs):
        """Retrieve certificate events by hostname, IP address, or SHA-256 fingerprint.

        Routes to one of four sub-endpoints based on the primary input:

        - ``hostname`` → ``POST /v1/certificates/events/hostname``
        - ``ip``       → ``POST /v1/certificates/events/ip``
        - ``sha256``   → ``POST /v1/certificates/events/sha256``
        - ``ctl=True`` + ``sha256`` → ``POST /v1/certificates/events/ctl``

        When multiple of ``sha256``, ``hostname``, and ``ip`` are provided, routing uses
        priority order: ``ip`` > ``sha256`` > ``hostname``.  The primary key determines the
        sub-endpoint; the remaining provided values are included in the request body as filters.
        At least one of the three must be provided.
        ``ctl=True`` requires ``sha256`` and no other primary input.

        Server defaults (not enforced by the SDK): limit 500 (range 1–10,000),
        time window last 30 days for hostname/ip/sha256 sub-endpoints.

        Pagination is manual. Check ``results.data()["pagination"]`` for the next cursor.

        Optional kwargs (forwarded as native JSON types):

        - hostname sub-endpoint: ``include_subdomains``, ``start_time``, ``end_time``,
          ``limit``, ``cursor``
        - ip sub-endpoint: ``domain``, ``hostname``, ``start_time``, ``end_time``,
          ``limit``, ``cursor``
        - sha256 sub-endpoint: ``domain``, ``hostname``, ``start_time``, ``end_time``,
          ``limit``, ``cursor``
        - ctl sub-endpoint: ``limit`` only (no time window, no cursor)

        ``domain`` is an optional filter for the ``ip`` and ``sha256`` sub-endpoints,
        not a primary input — pass it via ``**kwargs``.

        :param sha256: SHA-256 certificate fingerprint.
        :param hostname: Hostname to look up.
        :param ip: IP address to look up.
        :param ctl: If ``True``, route to the CTL sub-endpoint (requires ``sha256``).
        :param kwargs: Additional body parameters forwarded as native JSON types.
        :raises ValueError: If the routing inputs are invalid (missing, ambiguous, or ctl conflict).
        """

        def _is_provided(val):
            return val is not None and (not isinstance(val, str) or val.strip())

        _primary = {"sha256": sha256, "hostname": hostname, "ip": ip}
        provided = [n for n in ("sha256", "hostname", "ip") if _is_provided(_primary[n])]

        if ctl:
            if "sha256" not in provided:
                raise ValueError("ctl=True requires sha256")
            extras = [n for n in provided if n != "sha256"]
            if extras:
                raise ValueError(f"ctl=True accepts only sha256; got also: {', '.join(extras)}")
            url = "/v1/certificates/events/ctl"
            items_path = ("ctl_events",)
            primary_name = "sha256"
        else:
            if len(provided) == 0:
                raise ValueError("Exactly one of sha256, hostname, or ip must be provided")
            for candidate in ("ip", "sha256", "hostname"):
                if _is_provided(_primary[candidate]):
                    primary_name = candidate
                    break
            url = f"/v1/certificates/events/{primary_name}"
            items_path = ("active_events",) if primary_name == "sha256" else ("events",)

        body = {}
        for k, v in {"sha256": sha256, "hostname": hostname, "ip": ip}.items():
            if _is_provided(v):
                body[k] = v
        if ctl:
            body = {primary_name: _primary[primary_name]}
        for k, v in kwargs.items():
            if v is not None:
                body[k] = v

        return self._results(
            "certificate-events",
            url,
            items_path=items_path,
            response_path=(),
            json_body=body,
        )

    def certificates_search_schema(self):
        """Return the field schema for the certificates search endpoint.

        Routes to ``GET /v1/certificates/search/schema``.
        """
        return self._results(
            "certificates-search-schema",
            "/v1/certificates/search/schema",
            response_path=(),
        )
