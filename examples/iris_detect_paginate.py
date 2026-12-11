"""Examples for Iris Detect auto-pagination.

Uses DetectAPI directly for full IDE support (autocomplete, go-to-definition).
The umbrella API class also works at runtime but routes calls via __getattr__,
which most IDEs cannot resolve:

    from domaintools import API
    api = API(USER_NAME, KEY)
    api.iris_detect_new_domains(...)   # works at runtime, invisible to IDEs
"""
import asyncio

from domaintools import DetectAPI
from domaintools.auth.dt_auth import DTAuth


auth = DTAuth(USER_NAME, KEY)
dt_api = DetectAPI(auth)
monitor_id = "YOUR_MONITOR_ID"


def sample_auto_pagination_new_domains():
    """
    Fetch all new domains across pages using all_results=True.
    By default only the first page is returned (backward-compatible).
    """
    results = dt_api.iris_detect_new_domains(monitor_id=monitor_id, all_results=True)
    for item in results:
        print(item.get("domain"))
    print(f"Pages fetched: {results.pages_fetched}")


def sample_first_page_only():
    """
    Default behavior: returns the first page only.
    Identical to pre-v3 behavior -- no breaking change.
    """
    results = dt_api.iris_detect_new_domains(monitor_id=monitor_id)
    for item in results:
        print(item.get("domain"))
    print(f"Pages fetched: {results.pages_fetched}")  # always 1


def sample_all_monitors():
    """
    Fetch all monitors across pages.
    """
    results = dt_api.iris_detect_monitors(all_results=True)
    for monitor in results:
        print(monitor.get("id"), monitor.get("name"))
    print(f"Total monitors fetched: {results.pages_fetched} page(s)")


def sample_iter_pages():
    """
    Use iter_pages() to process one page at a time without accumulating
    all results in memory.
    """
    results = dt_api.iris_detect_new_domains(monitor_id=monitor_id, all_results=True)
    for page in results.iter_pages():
        for item in page:
            print(item.get("domain"))
        print(f"-- end of page --")


def sample_aiter_pages():
    """
    Use aiter_pages() for async page-by-page access.
    """
    async def run():
        results = dt_api.iris_detect_new_domains(monitor_id=monitor_id, all_results=True)
        async for page in results.aiter_pages():
            for item in page:
                print(item.get("domain"))

    asyncio.run(run())


def sample_max_pages():
    """
    Cap how many pages are fetched with max_pages.
    """
    results = dt_api.iris_detect_new_domains(
        monitor_id=monitor_id, all_results=True, max_pages=2
    )
    for item in results:
        print(item.get("domain"))
    print(f"Pages fetched: {results.pages_fetched}")  # at most 2


def sample_watched_domains_all_pages():
    """
    Fetch all watched domains across pages, one page at a time.
    Iterating with for-loop keeps only one page in memory at a time.
    """
    results = dt_api.iris_detect_watched_domains(monitor_id=monitor_id, all_results=True)
    for item in results:
        print(item.get("domain"))
    print(f"Pages fetched: {results.pages_fetched}")


def sample_manual_offset_loop():
    """
    Manual pagination loop using offset -- v2-style.
    Works unchanged; all_results=False is the default.
    """
    offset = 0
    limit = 100
    all_items = []
    while True:
        page = dt_api.iris_detect_new_domains(
            monitor_id=monitor_id, offset=offset, limit=limit
        )
        data = page.data()
        items = data.get("watchlist_domains", [])
        all_items.extend(items)
        total = data.get("total_count", 0)
        if len(items) < limit or offset + len(items) >= total:
            break
        offset += len(items)
    print(f"Total domains: {len(all_items)}")


sample_auto_pagination_new_domains()
sample_first_page_only()
sample_all_monitors()
sample_iter_pages()
sample_aiter_pages()
sample_max_pages()
sample_watched_domains_all_pages()
sample_manual_offset_loop()
