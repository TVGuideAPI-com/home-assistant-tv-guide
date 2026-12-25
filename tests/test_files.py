"""The files Home Assistant and HACS read."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
HERE = ROOT / "custom_components" / "tvguideapi"


def test_manifest() -> None:
    m = json.loads((HERE / "manifest.json").read_text())
    assert m["domain"] == HERE.name and m["config_flow"] and m["requirements"] == []
    # Home Assistant wants the domain and name first, and the rest in order.
    assert list(m) == ["domain", "name", *sorted(k for k in m if k not in ("domain", "name"))]
    assert m["version"] == re.search(r'^version = "(.+)"', (ROOT / "pyproject.toml").read_text(), re.M)[1]
    assert json.loads((ROOT / "hacs.json").read_text())["name"] == m["name"]


def test_words() -> None:
    words = json.loads((HERE / "translations" / "en.json").read_text())
    flow = (HERE / "config_flow.py").read_text()
    for step in {*words["config"]["step"], *words["options"]["step"]}:
        assert f"async_step_{step}" in flow
    for error in words["config"]["error"]:
        assert f'"{error}"' in flow
