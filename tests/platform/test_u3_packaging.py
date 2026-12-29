"""Verification tests for U3 packaging metadata and wheel layout."""
from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_root_pyproject_packages_yog_platform_and_yog_ref():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = data["project"]
    assert project["name"] == "yog-engine"
    assert project["version"] == "1.0.0"
    assert project["dependencies"] == []
    assert project["scripts"]["yog-platform"] == "yog_platform.cli:main"

    setuptools_cfg = data["tool"]["setuptools"]
    for pkg in ("yog_platform", "yog_platform.adapters", "yog_platform.extractors"):
        assert pkg in setuptools_cfg["packages"]
    assert "yog_ref" in setuptools_cfg["py-modules"]
    assert project["license"] == "Apache-2.0"


def test_binding_pyproject_metadata_is_consistent():
    data = tomllib.loads((ROOT / "bindings" / "python" / "pyproject.toml").read_text(encoding="utf-8"))
    project = data["project"]
    assert project["name"] == "yog-policy"
    assert project["version"] == "1.0.0"
    assert "yog" in data["tool"]["setuptools"]["packages"]
