"""Keep hardware tests opt-in even when pytest's default addopts are cleared."""
import pytest


def pytest_collection_modifyitems(config, items):
    if config.getoption("-m"):
        return
    skip = pytest.mark.skip(reason="manual test (use -m manual)")
    for item in items:
        if "manual" in item.keywords:
            item.add_marker(skip)
