"""Shared by the tests. Those of the integration need Home Assistant and are passed over without it."""

import importlib.util
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent.parent / "custom_components" / "tvguideapi"

try:
    import homeassistant  # noqa: F401
    HAS_HOME_ASSISTANT = True
except ImportError:
    HAS_HOME_ASSISTANT = False
    collect_ignore = ["test_integration.py"]


@pytest.fixture
def listings():
    """The part that works without Home Assistant, by its path: the folder has a calendar.py that would hide Python's own."""
    spec = importlib.util.spec_from_file_location("listings", HERE / "listings.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["listings"] = module
    spec.loader.exec_module(module)
    return module
