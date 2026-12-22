"""Keep the version in step between the two files that hold it."""

import json
from pathlib import Path
import tomllib

ROOT = Path(__file__).parent.parent


def test_versions_match():
    manifest = ROOT / "custom_components/grandview_screen/manifest.json"
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    assert json.loads(manifest.read_text())["version"] == project["version"]
