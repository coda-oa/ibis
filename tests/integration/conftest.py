import os

import pytest


def pytest_collection_modifyitems(
    config: pytest.Config,
    items: list[pytest.Item],
) -> None:
    if os.environ.get("FOLIO_TEST_BASE_URL"):
        return
    skip = pytest.mark.skip(reason="FOLIO_TEST_BASE_URL is not set")
    for item in items:
        if "tests/integration" in str(item.fspath):
            item.add_marker(skip)
