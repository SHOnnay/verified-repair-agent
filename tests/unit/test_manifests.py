from __future__ import annotations

from typing import TYPE_CHECKING

from verirepo.repository.manifests import (
    dependency_key,
    parse_pyproject,
    parse_requirements,
    parse_setup_py,
)

if TYPE_CHECKING:
    from pathlib import Path


def test_dependency_key_is_conservative() -> None:
    assert dependency_key("FastAPI>=0.100") == "fastapi"
    assert dependency_key("my_pkg[extra] ~= 1.2") == "my-pkg"
    assert dependency_key("--index-url x") is None


def test_parse_pyproject_dependencies_and_scripts(tmp_path: Path) -> None:
    path = tmp_path / "pyproject.toml"
    path.write_text(
        """
[project]
dependencies = ["fastapi>=1", "httpx"]
[project.optional-dependencies]
dev = ["pytest"]
[project.scripts]
app = "pkg.cli:main"
""".strip(),
        encoding="utf-8",
    )
    result = parse_pyproject(path)
    assert result.info.dependencies == ("fastapi>=1", "httpx", "pytest")
    assert result.console_scripts == ("pkg.cli:main",)


def test_parse_requirements_ignores_directives(tmp_path: Path) -> None:
    path = tmp_path / "requirements.txt"
    path.write_text("flask>=3  # app\n-r dev.txt\nhttpx\\\n  >=0.27\n", encoding="utf-8")
    result = parse_requirements(path)
    assert result.info.dependencies == ("flask>=3", "httpx >=0.27")
    assert result.info.warning is not None
    assert "-r dev.txt" in result.info.warning


def test_parse_setup_py_literal_metadata(tmp_path: Path) -> None:
    path = tmp_path / "setup.py"
    path.write_text(
        """
from setuptools import setup
setup(
    install_requires=["django>=5"],
    extras_require={"dev": ["pytest"]},
    entry_points={"console_scripts": ["demo=pkg.cli:main"]},
)
""".strip(),
        encoding="utf-8",
    )
    result = parse_setup_py(path)
    assert result.info.dependencies == ("django>=5", "pytest")
    assert result.console_scripts == ("pkg.cli:main",)
    assert result.info.warning is None


def test_parse_setup_py_reports_dynamic_fields(tmp_path: Path) -> None:
    path = tmp_path / "setup.py"
    path.write_text("setup(install_requires=load_deps())", encoding="utf-8")
    result = parse_setup_py(path)
    assert result.info.dependencies == ()
    assert result.info.warning is not None
    assert "dynamic" in result.info.warning


def test_parse_invalid_pyproject_reports_warning(tmp_path: Path) -> None:
    path = tmp_path / "pyproject.toml"
    path.write_text("[project\n", encoding="utf-8")
    result = parse_pyproject(path)
    assert result.info.dependencies == ()
    assert result.info.warning is not None


def test_parse_poetry_dependencies(tmp_path: Path) -> None:
    path = tmp_path / "pyproject.toml"
    path.write_text(
        """
[tool.poetry.dependencies]
python = "^3.11"
flask = "^3"
httpx = { version = ">=0.27", extras = ["http2"] }
local = { path = "../local" }
""".strip(),
        encoding="utf-8",
    )
    result = parse_pyproject(path)
    assert result.info.dependencies == ("flask^3", "httpx>=0.27", "local")


def test_parse_missing_requirements_reports_warning(tmp_path: Path) -> None:
    result = parse_requirements(tmp_path / "requirements.txt")
    assert result.info.warning is not None


def test_parse_invalid_setup_py_reports_warning(tmp_path: Path) -> None:
    path = tmp_path / "setup.py"
    path.write_text("setup(\n", encoding="utf-8")
    result = parse_setup_py(path)
    assert result.info.warning is not None
