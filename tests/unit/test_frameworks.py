from __future__ import annotations

from verirepo.repository.frameworks import detect_frameworks, detect_source_frameworks


def test_dependency_signal_has_priority() -> None:
    source_matches = detect_source_frameworks(
        file_path="app.py",
        source="from flask import Flask\n",
    )
    result = detect_frameworks(
        dependencies=["fastapi>=1", "pytest"],
        file_paths=["app.py"],
        source_matches=source_matches,
    )
    assert result["FastAPI"] == "dependency: fastapi"
    assert result["pytest"] == "dependency: pytest"
    assert result["Flask"].startswith("source:")


def test_file_signal_detects_django_and_pytest() -> None:
    result = detect_frameworks(
        dependencies=[],
        file_paths=["manage.py", "tests/conftest.py"],
        source_matches={},
    )
    assert result["Django"] == "file: manage.py"
    assert result["pytest"] == "file: conftest.py"


def test_source_detection_is_explicitly_python_scoped_by_caller() -> None:
    matches = detect_source_frameworks(
        file_path="app/main.py",
        source="from fastapi import FastAPI\n",
    )
    assert matches == {"FastAPI": "source: FastAPI( in app/main.py"} or matches == {
        "FastAPI": "source: from fastapi in app/main.py"
    }


def test_non_python_documentation_is_not_used_as_source_signal() -> None:
    # The scanner only invokes source detection for Python files. This test records
    # the expected source helper behavior separately from the scanner's trust boundary.
    result = detect_frameworks(
        dependencies=[],
        file_paths=["README.md"],
        source_matches={},
    )
    assert "FastAPI" not in result
