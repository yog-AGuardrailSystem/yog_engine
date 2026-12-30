"""Prerequisite guard for the Hotfix Friday demo end-to-end suite.

The demo needs optional third-party packages and a built YOG shared library.
Skip the directory cleanly when either is missing (for example, the Python
reference test job neither builds the engine nor installs demo extras). To run
it locally, install ``requirements-test.txt`` and build YOG or set
``YOG_LIBRARY`` to the shared library.
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import sys

import pytest

_DEPENDENCIES = ("yaml", "rich", "httpx")
_TEST_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _TEST_DIR.parents[3]


def _shared_library_available() -> bool:
    override = os.environ.get("YOG_LIBRARY")
    if override:
        return Path(override).expanduser().is_file()
    if sys.platform == "win32":
        names = ("yog.dll",)
    elif sys.platform == "darwin":
        names = ("libyog.dylib", "yog.dylib")
    else:
        names = ("libyog.so", "yog.so")
    for build in ("build-release", "build", "build-asan", "build-python"):
        for name in names:
            if (_REPO_ROOT / "yog" / build / name).is_file():
                return True
        if sys.platform == "win32":
            for configuration in ("Release", "Debug"):
                if (_REPO_ROOT / "yog" / build / configuration / "yog.dll").is_file():
                    return True
    return False


def _prerequisites_missing() -> bool:
    return (
        any(importlib.util.find_spec(name) is None for name in _DEPENDENCIES)
        or not _shared_library_available()
    )


def pytest_ignore_collect(collection_path: Path, config: pytest.Config) -> bool | None:
    del config
    path = collection_path.resolve()
    try:
        path.relative_to(_TEST_DIR)
    except ValueError:
        return None
    if path == _TEST_DIR:
        return None
    return True if _prerequisites_missing() else None
