from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from verirepo.models import FileRecord, RepoScan, repo_scan_to_dict
from verirepo.repository.source import SourceReadError, read_source_text

if TYPE_CHECKING:
    from pathlib import Path


def test_read_python_source_honors_encoding_cookie(tmp_path: Path) -> None:
    path = tmp_path / "latin.py"
    path.write_bytes(b"# coding: latin-1\nname = 'caf\xe9'\n")
    assert "café" in read_source_text(path, language="python")


def test_read_text_rejects_invalid_utf8(tmp_path: Path) -> None:
    path = tmp_path / "data.txt"
    path.write_bytes(b"\xff")
    with pytest.raises(SourceReadError):
        read_source_text(path, language=None)


def test_repo_scan_serialization_sorts_frameworks() -> None:
    scan = RepoScan(
        repo_url="https://github.com/example/project",
        commit_sha="a" * 40,
        files=(
            FileRecord(
                path="a.py",
                language="python",
                size_bytes=1,
                is_entry_point=False,
                entry_point_reason=None,
            ),
        ),
        symbols=(),
        manifests=(),
        frameworks={"Z": "z", "A": "a"},
    )
    value = repo_scan_to_dict(scan)
    assert list(value["frameworks"]) == ["A", "Z"]


def test_source_decode_error_does_not_leak_absolute_path(tmp_path: Path) -> None:
    path = tmp_path / "private" / "data.txt"
    path.parent.mkdir()
    path.write_bytes(b"\xff")
    with pytest.raises(SourceReadError) as exc_info:
        read_source_text(path, language=None)
    assert str(tmp_path) not in str(exc_info.value)
    assert "UnicodeDecodeError" in str(exc_info.value)
