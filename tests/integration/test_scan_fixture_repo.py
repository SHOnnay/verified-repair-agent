from __future__ import annotations

from pathlib import Path

from verirepo.config import Settings
from verirepo.repository.scan import scan_cloned_repository

FIXTURES = Path(__file__).parents[1] / "fixtures"


def test_scans_fastapi_fixture_end_to_end() -> None:
    scan = scan_cloned_repository(
        root=FIXTURES / "tiny_fastapi_repo",
        repository_url="https://github.com/example/tiny-fastapi",
        commit_sha="a" * 40,
        settings=Settings(),
    )
    assert scan.commit_sha == "a" * 40
    assert scan.frameworks["FastAPI"] == "dependency: fastapi"
    assert any(item.path == "app/main.py" and item.is_entry_point for item in scan.files)
    assert any(item.name == "Greeter.greet" for item in scan.symbols)
    assert scan.manifests[0].manifest_type == "pyproject.toml"


def test_malformed_python_file_is_isolated() -> None:
    scan = scan_cloned_repository(
        root=FIXTURES / "malformed_python_repo",
        repository_url="https://github.com/example/malformed",
        commit_sha="b" * 40,
        settings=Settings(),
    )
    broken = next(item for item in scan.files if item.path == "broken.py")
    good = next(item for item in scan.files if item.path == "good.py")
    assert broken.parse_status == "failed"
    assert broken.warning is not None
    assert good.parse_status == "parsed"
    assert any(item.name == "good" for item in scan.symbols)


def test_nested_manifest_is_not_merged_into_root_project(tmp_path: Path) -> None:
    (tmp_path / "main.py").write_text("print('ok')\n", encoding="utf-8")
    nested = tmp_path / "vendor"
    nested.mkdir()
    (nested / "requirements.txt").write_text("django\n", encoding="utf-8")

    scan = scan_cloned_repository(
        root=tmp_path,
        repository_url="https://github.com/example/nested",
        commit_sha="c" * 40,
        settings=Settings(),
    )

    assert scan.manifests == ()
    assert "Django" not in scan.frameworks


def test_readme_framework_text_does_not_trigger_source_detection(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text(
        "from fastapi import FastAPI\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("print('ok')\n", encoding="utf-8")

    scan = scan_cloned_repository(
        root=tmp_path,
        repository_url="https://github.com/example/docs-only",
        commit_sha="d" * 40,
        settings=Settings(),
    )

    assert "FastAPI" not in scan.frameworks
