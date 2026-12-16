from datetime import datetime

from domaintools.clients.base import BaseClient
from domaintools.results import OffsetPaginatedResults


class DetectAPI(BaseClient):
    def iris_detect_monitors(
        self,
        include_counts=False,
        datetime_counts_since=None,
        sort=None,
        order="desc",
        offset=0,
        limit=None,
        all_results=False,
        max_pages=None,
        **kwargs,
    ):
        """Return monitors in Iris Detect matching the provided filters.

        Pass all_results=True to fetch all pages automatically (default: first page only).
        Use max_pages to cap the number of pages fetched.
        """
        if include_counts:
            if not datetime_counts_since:
                raise ValueError("Need to define datetime_counts_since when include_counts is True")
            if isinstance(datetime_counts_since, datetime):
                datetime_counts_since = str(datetime_counts_since.astimezone())
            elif isinstance(datetime_counts_since, str):
                kwargs["datetime_counts_since"] = datetime_counts_since
            kwargs["include_counts"] = "true"
            kwargs["datetime_counts_since"] = datetime_counts_since
        if sort:
            kwargs["sort[]"] = sort
        _path = "/v1/iris-detect/monitors/"
        _wire_kwargs = dict(
            order=order, offset=offset, limit=limit, items_path=("monitors",), response_path=(), **kwargs
        )
        return self._results(
            "iris-detect-monitors",
            _path,
            cls=OffsetPaginatedResults,
            pagination={
                "all_results": all_results,
                "max_pages": max_pages,
                "path": _path,
                "request_kwargs": _wire_kwargs,
                "items_key": "monitors",
            },
            **_wire_kwargs,
        )

    def iris_detect_new_domains(
        self,
        monitor_id=None,
        tlds=None,
        risk_score_ranges=None,
        mx_exists=None,
        discovered_since=None,
        changed_since=None,
        search=None,
        sort=None,
        order=None,
        include_domain_data=False,
        offset=0,
        limit=None,
        preview=None,
        all_results=False,
        max_pages=None,
        **kwargs,
    ):
        """Return new domains in Iris Detect matching the provided filters.

        Pass all_results=True to fetch all pages automatically (default: first page only).
        Use max_pages to cap the number of pages fetched.
        """
        if discovered_since:
            if isinstance(discovered_since, datetime):
                kwargs["discovered_since"] = str(discovered_since.astimezone())
            elif isinstance(discovered_since, str):
                kwargs["discovered_since"] = discovered_since
        if changed_since:
            if isinstance(changed_since, datetime):
                kwargs["changed_since"] = str(changed_since.astimezone())
            elif isinstance(changed_since, str):
                kwargs["changed_since"] = changed_since
        if tlds:
            kwargs["tlds[]"] = tlds
        if risk_score_ranges:
            kwargs["risk_score_ranges[]"] = risk_score_ranges
        if sort:
            kwargs["sort[]"] = sort
        if order is not None:
            kwargs["order"] = order
        if mx_exists is not None:
            kwargs["mx_exists"] = mx_exists
        _path = "/v1/iris-detect/domains/new/"
        _wire_kwargs = dict(
            monitor_id=monitor_id,
            search=search,
            include_domain_data=include_domain_data,
            preview=preview,
            offset=offset,
            limit=limit,
            items_path=("watchlist_domains",),
            response_path=(),
            **kwargs,
        )
        return self._results(
            "iris-detect-new-domains",
            _path,
            cls=OffsetPaginatedResults,
            pagination={
                "all_results": all_results,
                "max_pages": max_pages,
                "path": _path,
                "request_kwargs": _wire_kwargs,
                "items_key": "watchlist_domains",
            },
            **_wire_kwargs,
        )

    def iris_detect_watched_domains(
        self,
        monitor_id=None,
        escalation_types=None,
        tlds=None,
        risk_score_ranges=None,
        mx_exists=None,
        discovered_since=None,
        changed_since=None,
        escalated_since=None,
        search=None,
        sort=None,
        order=None,
        include_domain_data=False,
        offset=0,
        limit=None,
        preview=None,
        all_results=False,
        max_pages=None,
        **kwargs,
    ):
        """Return watched domains in Iris Detect matching the provided filters.

        Pass all_results=True to fetch all pages automatically (default: first page only).
        Use max_pages to cap the number of pages fetched.
        """
        if discovered_since:
            if isinstance(discovered_since, datetime):
                kwargs["discovered_since"] = str(discovered_since.astimezone())
            elif isinstance(discovered_since, str):
                kwargs["discovered_since"] = discovered_since
        if changed_since:
            if isinstance(changed_since, datetime):
                kwargs["changed_since"] = str(changed_since.astimezone())
            elif isinstance(changed_since, str):
                kwargs["changed_since"] = changed_since
        if escalated_since:
            if isinstance(escalated_since, datetime):
                kwargs["escalated_since"] = str(escalated_since.astimezone())
            elif isinstance(escalated_since, str):
                kwargs["escalated_since"] = escalated_since
        if escalation_types:
            kwargs["escalation_types[]"] = escalation_types
        if tlds:
            kwargs["tlds[]"] = tlds
        if risk_score_ranges:
            kwargs["risk_score_ranges[]"] = risk_score_ranges
        if sort:
            kwargs["sort[]"] = sort
        if order is not None:
            kwargs["order"] = order
        if mx_exists is not None:
            kwargs["mx_exists"] = mx_exists
        _path = "/v1/iris-detect/domains/watched/"
        _wire_kwargs = dict(
            monitor_id=monitor_id,
            search=search,
            include_domain_data=include_domain_data,
            preview=preview,
            offset=offset,
            limit=limit,
            items_path=("watchlist_domains",),
            response_path=(),
            **kwargs,
        )
        return self._results(
            "iris-detect-watched-domains",
            _path,
            cls=OffsetPaginatedResults,
            pagination={
                "all_results": all_results,
                "max_pages": max_pages,
                "path": _path,
                "request_kwargs": _wire_kwargs,
                "items_key": "watchlist_domains",
            },
            **_wire_kwargs,
        )

    def iris_detect_manage_watchlist_domains(self, watchlist_domain_ids, state, **kwargs):
        """Changes the watch state of a list of domains by their Iris Detect domain ID."""
        if isinstance(watchlist_domain_ids, str):
            watchlist_domain_ids = watchlist_domain_ids.split(",")
        return self._results(
            "iris-detect-manage-watchlist-domains",
            "/v1/iris-detect/domains/",
            state=state,
            watchlist_domain_ids=watchlist_domain_ids,
            items_path=("watchlist_domains",),
            response_path=(),
            **kwargs,
        )

    def iris_detect_escalate_domains(self, watchlist_domain_ids, escalation_type, **kwargs):
        """Changes the escalation type of a list of domains by their Iris Detect domain ID."""
        kwargs["watchlist_domain_ids[]"] = watchlist_domain_ids
        return self._results(
            "iris-detect-escalate-domains",
            "/v1/iris-detect/escalations/",
            escalation_type=escalation_type,
            items_path=("escalations",),
            response_path=(),
            **kwargs,
        )

    def iris_detect_ignored_domains(
        self,
        monitor_id=None,
        escalation_types=None,
        tlds=None,
        risk_score_ranges=None,
        mx_exists=None,
        discovered_since=None,
        changed_since=None,
        escalated_since=None,
        search=None,
        sort=None,
        order=None,
        include_domain_data=False,
        offset=0,
        limit=None,
        preview=None,
        all_results=False,
        max_pages=None,
        **kwargs,
    ):
        """Return ignored domains in Iris Detect matching the provided filters.

        Pass all_results=True to fetch all pages automatically (default: first page only).
        Use max_pages to cap the number of pages fetched.
        """
        if discovered_since:
            if isinstance(discovered_since, datetime):
                kwargs["discovered_since"] = str(discovered_since.astimezone())
            elif isinstance(discovered_since, str):
                kwargs["discovered_since"] = discovered_since
        if changed_since:
            if isinstance(changed_since, datetime):
                kwargs["changed_since"] = str(changed_since.astimezone())
            elif isinstance(changed_since, str):
                kwargs["changed_since"] = changed_since
        if escalated_since:
            if isinstance(escalated_since, datetime):
                kwargs["escalated_since"] = str(escalated_since.astimezone())
            elif isinstance(escalated_since, str):
                kwargs["escalated_since"] = escalated_since
        if escalation_types:
            kwargs["escalation_types[]"] = escalation_types
        if tlds:
            kwargs["tlds[]"] = tlds
        if risk_score_ranges:
            kwargs["risk_score_ranges[]"] = risk_score_ranges
        if sort:
            kwargs["sort[]"] = sort
        if order is not None:
            kwargs["order"] = order
        if mx_exists is not None:
            kwargs["mx_exists"] = mx_exists
        _path = "/v1/iris-detect/domains/ignored/"
        _wire_kwargs = dict(
            monitor_id=monitor_id,
            search=search,
            include_domain_data=include_domain_data,
            preview=preview,
            offset=offset,
            limit=limit,
            items_path=("watchlist_domains",),
            response_path=(),
            **kwargs,
        )
        return self._results(
            "iris-detect-ignored-domains",
            _path,
            cls=OffsetPaginatedResults,
            pagination={
                "all_results": all_results,
                "max_pages": max_pages,
                "path": _path,
                "request_kwargs": _wire_kwargs,
                "items_key": "watchlist_domains",
            },
            **_wire_kwargs,
        )
