"""Transparent framework detection from dependencies, paths, and source signals."""

from __future__ import annotations

from typing import TYPE_CHECKING

from verirepo.repository.manifests import dependency_key

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

_DEPENDENCY_SIGNALS: dict[str, tuple[str, ...]] = {
    "FastAPI": ("fastapi",),
    "Django": ("django",),
    "Flask": ("flask",),
    "Typer": ("typer",),
    "Click": ("click",),
    "pytest": ("pytest",),
    "SQLAlchemy": ("sqlalchemy",),
    "Pydantic": ("pydantic",),
}

_SOURCE_SIGNALS: dict[str, tuple[str, ...]] = {
    "FastAPI": ("FastAPI(", "from fastapi", "import fastapi"),
    "Django": ("DJANGO_SETTINGS_MODULE", "from django", "import django"),
    "Flask": ("Flask(", "from flask", "import flask"),
    "Typer": ("Typer(", "import typer", "from typer"),
    "Click": ("@click.", "import click", "from click"),
    "pytest": ("import pytest", "from pytest"),
    "SQLAlchemy": ("import sqlalchemy", "from sqlalchemy"),
    "Pydantic": ("from pydantic", "import pydantic"),
}

_FILE_SIGNALS: dict[str, tuple[str, ...]] = {
    "Django": ("manage.py",),
    "pytest": ("pytest.ini", "conftest.py"),
}


def detect_source_frameworks(*, file_path: str, source: str) -> dict[str, str]:
    """Return framework matches from one Python source file only."""

    matches: dict[str, str] = {}
    for framework, signals in _SOURCE_SIGNALS.items():
        matched = next((signal for signal in signals if signal in source), None)
        if matched is not None:
            matches[framework] = f"source: {matched} in {file_path}"
    return matches


def detect_frameworks(
    *,
    dependencies: Iterable[str],
    file_paths: Iterable[str],
    source_matches: Mapping[str, str],
) -> dict[str, str]:
    """Combine explicit signals, preferring dependencies over weaker heuristics."""

    dependency_keys = {
        key for dependency in dependencies if (key := dependency_key(dependency)) is not None
    }
    detected: dict[str, str] = {}

    for framework, signals in _DEPENDENCY_SIGNALS.items():
        for signal in signals:
            if signal in dependency_keys:
                detected[framework] = f"dependency: {signal}"
                break

    paths = tuple(file_paths)
    for framework, signals in _FILE_SIGNALS.items():
        if framework in detected:
            continue
        for signal in signals:
            if any(path.endswith(signal) for path in paths):
                detected[framework] = f"file: {signal}"
                break

    for framework, signal in sorted(source_matches.items()):
        detected.setdefault(framework, signal)

    return dict(sorted(detected.items()))
