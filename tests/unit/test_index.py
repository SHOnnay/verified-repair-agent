from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from verirepo.config import Settings
from verirepo.errors import InputValidationError, UnsafeRepositoryError
from verirepo.index.repository_index import build_repository_index
from verirepo.models import FileRecord, RepoScan, SymbolRecord

if TYPE_CHECKING:
    from pathlib import Path


def _scan() -> RepoScan:
    return RepoScan(
        repo_url="https://github.com/example/project",
        commit_sha="a" * 40,
        files=(
            FileRecord(
                path="app.py",
                language="python",
                size_bytes=120,
                is_entry_point=True,
                entry_point_reason="main guard",
                parse_status="parsed",
            ),
            FileRecord(
                path="auth/service.py",
                language="python",
                size_bytes=180,
                is_entry_point=False,
                entry_point_reason=None,
                parse_status="parsed",
            ),
            FileRecord(
                path="README.md",
                language=None,
                size_bytes=80,
                is_entry_point=False,
                entry_point_reason=None,
            ),
        ),
        symbols=(
            SymbolRecord("auth/service.py", "AuthService", "class", 1, 5),
            SymbolRecord("auth/service.py", "AuthService.verify_token", "method", 2, 4),
        ),
        manifests=(),
        frameworks={},
    )


def _write_repository(root: Path) -> None:
    (root / "auth").mkdir()
    (root / "app.py").write_text(
        "from auth.service import AuthService\n\nif __name__ == '__main__':\n    print('run')\n",
        encoding="utf-8",
    )
    (root / "auth" / "service.py").write_text(
        "class AuthService:\n"
        "    def verify_token(self, token: str) -> bool:\n"
        "        return token == 'valid'\n",
        encoding="utf-8",
    )
    (root / "README.md").write_text("Authentication demo.\n", encoding="utf-8")


def test_build_and_rank_repository_index(tmp_path: Path) -> None:
    _write_repository(tmp_path)
    result = build_repository_index(root=tmp_path, scan=_scan(), settings=Settings())

    ranked = result.index.rank("Where is token authentication verified?")

    assert result.index.indexed_file_count == 3
    assert ranked[0].file_path == "auth/service.py"
    assert ranked[0].line_start <= 2 <= ranked[0].line_end
    assert "verify_token" in ranked[0].content
    assert ranked[0].match_reason in {"symbol_match", "term_match", "filename_match"}


def test_architecture_evidence_prioritizes_entry_point(tmp_path: Path) -> None:
    _write_repository(tmp_path)
    result = build_repository_index(root=tmp_path, scan=_scan(), settings=Settings())
    evidence = result.index.architecture_evidence(limit=2)
    assert evidence[0].file_path == "app.py"
    assert evidence[0].match_reason == "structural"


def test_index_rejects_empty_and_excessive_queries(tmp_path: Path) -> None:
    _write_repository(tmp_path)
    index = build_repository_index(root=tmp_path, scan=_scan(), settings=Settings()).index
    with pytest.raises(InputValidationError):
        index.rank("the and where")
    with pytest.raises(InputValidationError):
        index.rank("x" * 4_001)


def test_index_reports_files_omitted_by_budget(tmp_path: Path) -> None:
    _write_repository(tmp_path)
    result = build_repository_index(
        root=tmp_path,
        scan=_scan(),
        settings=Settings(max_index_bytes=90),
    )
    assert result.index.omitted_files
    assert any("budget" in warning.lower() for warning in result.warnings)


def test_index_rejects_path_escape(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside-index.py"
    outside.write_text("secret = True\n", encoding="utf-8")
    scan = RepoScan(
        repo_url="https://github.com/example/project",
        commit_sha="a" * 40,
        files=(
            FileRecord(
                path="../outside-index.py",
                language="python",
                size_bytes=14,
                is_entry_point=False,
                entry_point_reason=None,
                parse_status="parsed",
            ),
        ),
        symbols=(),
        manifests=(),
        frameworks={},
    )
    with pytest.raises(UnsafeRepositoryError):
        build_repository_index(root=tmp_path, scan=scan, settings=Settings())


def test_index_rejects_symlink_that_appears_after_scan(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside-index-link.py"
    outside.write_text("secret = True\n", encoding="utf-8")
    link = tmp_path / "app.py"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("Symlinks unavailable")
    scan = RepoScan(
        repo_url="https://github.com/example/project",
        commit_sha="a" * 40,
        files=(
            FileRecord(
                path="app.py",
                language="python",
                size_bytes=14,
                is_entry_point=False,
                entry_point_reason=None,
                parse_status="parsed",
            ),
        ),
        symbols=(),
        manifests=(),
        frameworks={},
    )
    with pytest.raises(UnsafeRepositoryError):
        build_repository_index(root=tmp_path, scan=scan, settings=Settings())


def test_long_single_line_is_bounded_in_evidence(tmp_path: Path) -> None:
    content = "needle " + ("x" * 30_000)
    (tmp_path / "app.py").write_text(content, encoding="utf-8")
    scan = RepoScan(
        repo_url="https://github.com/example/project",
        commit_sha="a" * 40,
        files=(
            FileRecord(
                path="app.py",
                language="python",
                size_bytes=len(content),
                is_entry_point=True,
                entry_point_reason="main",
                parse_status="parsed",
            ),
        ),
        symbols=(),
        manifests=(),
        frameworks={},
    )
    index = build_repository_index(
        root=tmp_path,
        scan=scan,
        settings=Settings(max_file_bytes=40_000),
    ).index
    chunk = index.rank("needle")[0]
    assert len(chunk.content) == 16_000
    assert chunk.line_start == chunk.line_end == 1


def test_agent_read_file_and_find_symbol_are_bounded(tmp_path: Path) -> None:
    _write_repository(tmp_path)
    index = build_repository_index(root=tmp_path, scan=_scan(), settings=Settings()).index

    chunk = index.read_file(
        "auth/service.py",
        line_start=1,
        line_end=3,
        max_lines=10,
    )
    symbols = index.find_symbol("verify_token", limit=2)

    assert chunk.file_path == "auth/service.py"
    assert "verify_token" in chunk.content
    assert symbols[0].file_path == "auth/service.py"
    with pytest.raises(InputValidationError):
        index.read_file("../outside.py", line_start=1, line_end=1, max_lines=10)
    with pytest.raises(InputValidationError):
        index.read_file("auth/service.py", line_start=1, line_end=30, max_lines=10)
