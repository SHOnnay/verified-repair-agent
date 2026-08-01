from __future__ import annotations

import os
from typing import TYPE_CHECKING

import pytest

from verirepo.config import Settings
from verirepo.errors import RepositoryLimitError, UnsafeRepositoryError
from verirepo.repository.walker import walk_repository

if TYPE_CHECKING:
    from pathlib import Path


def test_walker_is_deterministic_and_skips_ignored_content(tmp_path: Path) -> None:
    (tmp_path / "z.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "a.py").write_text("x = 2\n", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("secret", encoding="utf-8")
    (tmp_path / "blob.bin").write_bytes(b"\x00\x01")

    result = walk_repository(tmp_path, Settings())

    assert [item.relative_path for item in result.files] == ["a.py", "z.py"]
    assert any("binary" in warning.lower() for warning in result.warnings)


def test_walker_enforces_file_size_cap(tmp_path: Path) -> None:
    (tmp_path / "large.py").write_text("x" * 20, encoding="utf-8")
    result = walk_repository(tmp_path, Settings(max_file_bytes=10))
    assert result.files == ()
    assert "oversized" in result.warnings[0]


def test_walker_enforces_file_count_cap(tmp_path: Path) -> None:
    for index in range(3):
        (tmp_path / f"{index}.py").write_text("x = 1", encoding="utf-8")
    with pytest.raises(RepositoryLimitError):
        walk_repository(tmp_path, Settings(max_file_count=2))


def test_walker_skips_internal_symlink(tmp_path: Path) -> None:
    target = tmp_path / "target.py"
    target.write_text("x = 1", encoding="utf-8")
    link = tmp_path / "link.py"
    try:
        link.symlink_to(target.name)
    except OSError:
        pytest.skip("Symlinks are unavailable in this environment")

    result = walk_repository(tmp_path, Settings())
    assert [item.relative_path for item in result.files] == ["target.py"]
    assert any("internal symlink" in warning for warning in result.warnings)


def test_walker_rejects_escaping_symlink(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside.py"
    outside.write_text("x = 1", encoding="utf-8")
    link = tmp_path / "escape.py"
    try:
        link.symlink_to(os.path.relpath(outside, tmp_path))
    except OSError:
        pytest.skip("Symlinks are unavailable in this environment")

    with pytest.raises(UnsafeRepositoryError):
        walk_repository(tmp_path, Settings())


def test_walker_counts_control_character_files_toward_cap(tmp_path: Path) -> None:
    unsafe = tmp_path / "bad\nname.py"
    unsafe.write_text("x = 1", encoding="utf-8")
    (tmp_path / "good.py").write_text("x = 2", encoding="utf-8")

    with pytest.raises(RepositoryLimitError):
        walk_repository(tmp_path, Settings(max_file_count=1))


def test_walker_checks_escaping_symlink_before_unsafe_name_skip(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside-control.py"
    outside.write_text("x = 1", encoding="utf-8")
    link = tmp_path / "escape\n.py"
    try:
        link.symlink_to(os.path.relpath(outside, tmp_path))
    except OSError:
        pytest.skip("Symlinks are unavailable in this environment")

    with pytest.raises(UnsafeRepositoryError):
        walk_repository(tmp_path, Settings())
