"""Examples for iris_investigate auto-pagination.

Uses IrisAPI directly for full IDE support (autocomplete, go-to-definition).
The umbrella API class also works at runtime but routes calls via __getattr__,
which most IDEs cannot resolve:

    from domaintools import API
    api = API(USER_NAME, KEY)
    api.iris_investigate(...)   # works at runtime, invisible to IDEs
"""
import asyncio

from domaintools import IrisAPI
from domaintools.auth.dt_auth import DTAuth


auth = DTAuth(USER_NAME, KEY)
dt_api = IrisAPI(auth)
domain = "domaintools.com"


def sample_auto_pagination():
    """
    Fetch all pages automatically using all_results=True.
    By default only the first page is returned (backward-compatible).
    """
    results = dt_api.iris_investigate(domain, all_results=True)
    for item in results:
        print(item.get("domain"))
    print(f"Pages fetched: {results.pages_fetched}")


def sample_first_page_only():
    """
    Default behavior: returns the first page only.
    Identical to v2 behavior -- no breaking change.
    """
    results = dt_api.iris_investigate(domain)
    for item in results:
        print(item.get("domain"))
    print(f"Pages fetched: {results.pages_fetched}")  # always 1


def sample_iter_pages():
    """
    Use iter_pages() to process one page at a time without accumulating
    all results in memory.
    """
    results = dt_api.iris_investigate(domain, all_results=True)
    for page in results.iter_pages():
        for item in page:
            print(item.get("domain"))
        print(f"-- end of page --")


def sample_aiter_pages():
    """
    Use aiter_pages() for async page-by-page access.
    """
    async def run():
        results = dt_api.iris_investigate(domain, all_results=True)
        async for page in results.aiter_pages():
            for item in page:
                print(item.get("domain"))

    asyncio.run(run())


def sample_max_pages():
    """
    Cap how many pages are fetched with max_pages.
    Useful when you only need the top N pages of results.
    """
    results = dt_api.iris_investigate(domain, all_results=True, max_pages=2)
    for item in results:
        print(item.get("domain"))
    print(f"Pages fetched: {results.pages_fetched}")  # at most 2


def sample_page_size():
    """
    Control the number of results per page with page_size.
    Server default is 500; use a smaller value to test pagination locally.
    """
    results = dt_api.iris_investigate(domain, all_results=True, page_size=100)
    for item in results:
        print(item.get("domain"))
    print(f"Pages fetched: {results.pages_fetched}")


def sample_manual_pagination():
    """
    Manual pagination loop using position cursor -- v2-style.
    Works unchanged; all_results=False is the default.
    """
    position = None
    all_items = []
    while True:
        kwargs = {}
        if position:
            kwargs["position"] = position
        page = dt_api.iris_investigate(domain, **kwargs)
        data = page.data()
        response = data.get("response", {})
        all_items.extend(response.get("results", []))
        if not response.get("has_more_results"):
            break
        position = response.get("position")
    print(f"Total domains: {len(all_items)}")


sample_auto_pagination()
sample_first_page_only()
sample_iter_pages()
sample_aiter_pages()
sample_max_pages()
sample_page_size()
sample_manual_pagination()
