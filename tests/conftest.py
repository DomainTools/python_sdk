"""Configuration for test environment"""

import os

import pytest


def pytest_collection_modifyitems(items):
    if os.path.isdir(os.path.join(os.path.dirname(__file__), "fixtures", "vcr")):
        return
    skip = pytest.mark.skip(reason="VCR cassettes not shipped in sdist")
    for item in items:
        if item.get_closest_marker("vcr") or any(
            getattr(m, "name", None) == "vcr" for m in item.own_markers
        ):
            item.add_marker(skip)
        elif hasattr(item, "fixturenames") and "vcr_cassette_dir" in item.fixturenames:
            item.add_marker(skip)
        elif item.fspath and os.path.basename(str(item.fspath)) in ("test_api.py", "test_async.py"):
            item.add_marker(skip)


@pytest.fixture
def test_feeds_params():
    return {
        "sessionID": "test-session-id",
        "after": -60,
        "before": -120,
        "output_format": "csv",
        "endpoint": "download",
    }
