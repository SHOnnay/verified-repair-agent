from __future__ import annotations

import os
from pathlib import Path

import pytest

from verirepo.config import Settings
from verirepo.errors import CloneError, RepositoryLimitError
from verirepo.repository import clone as clone_module
from verirepo.repository.clone import ProcessResult, calculate_directory_size, clone_repository
from verirepo.repository.url import validate_repository_url


def test_calculate_directory_size_and_cap(tmp_path: Path) -> None:
    (tmp_path / "a").write_bytes(b"123")
    child = tmp_path / "child"
    child.mkdir()
    (child / "b").write_bytes(b"4567")
    assert calculate_directory_size(tmp_path, max_bytes=10) == 7
    with pytest.raises(RepositoryLimitError):
        calculate_directory_size(tmp_path, max_bytes=6)


def test_sanitized_git_environment_removes_override_variables(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setenv("GIT_DIR", (tmp_path / "evil").as_posix())
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "url.file.insteadOf")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "https://github.com")
    monkeypatch.setenv("GIT_SSL_NO_VERIFY", "1")
    env = clone_module._sanitized_git_environment()
    assert "GIT_DIR" not in env
    assert "GIT_CONFIG_COUNT" not in env
    assert "GIT_CONFIG_KEY_0" not in env
    assert "GIT_SSL_NO_VERIFY" not in env
    assert env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert env["GIT_TERMINAL_PROMPT"] == "0"


def test_clone_repository_success_and_cleanup(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    seen_destination: Path | None = None

    def fake_run(args: list[str], **_: object) -> ProcessResult:
        nonlocal seen_destination
        if "clone" in args:
            seen_destination = Path(args[-1])
            seen_destination.mkdir(parents=True)
            (seen_destination / "main.py").write_text("x = 1\n", encoding="utf-8")
            return ProcessResult(0, "", "", 10)
        return ProcessResult(0, "c" * 40 + "\n", "", 1)

    monkeypatch.setattr(clone_module, "run_bounded_process", fake_run)
    repository = validate_repository_url("https://github.com/example/project")
    with clone_repository(repository, Settings(temporary_parent=tmp_path)) as cloned:
        assert cloned.root.exists()
        assert cloned.commit_sha == "c" * 40
        assert cloned.repository_size_bytes > 0
    assert seen_destination is not None
    assert not seen_destination.exists()


def test_clone_repository_reports_git_failure(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def fake_run(args: list[str], **_: object) -> ProcessResult:
        assert "clone" in args
        return ProcessResult(128, "", "fatal: unavailable", 3)

    monkeypatch.setattr(clone_module, "run_bounded_process", fake_run)
    repository = validate_repository_url("https://github.com/example/project")
    with (
        pytest.raises(CloneError, match="fatal: unavailable"),
        clone_repository(repository, Settings(temporary_parent=tmp_path)),
    ):
        pytest.fail("clone context should not yield")


def test_clone_repository_rejects_invalid_commit_sha(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    def fake_run(args: list[str], **_: object) -> ProcessResult:
        if "clone" in args:
            destination = Path(args[-1])
            destination.mkdir(parents=True)
            return ProcessResult(0, "", "", 3)
        return ProcessResult(0, "z" * 40 + "\n", "", 1)

    monkeypatch.setattr(clone_module, "run_bounded_process", fake_run)
    repository = validate_repository_url("https://github.com/example/project")
    with (
        pytest.raises(CloneError, match="commit SHA"),
        clone_repository(repository, Settings(temporary_parent=tmp_path)),
    ):
        pytest.fail("clone context should not yield")


def test_directory_size_counts_symlink_without_following(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.write_bytes(b"12345")
    link = tmp_path / "link"
    try:
        link.symlink_to(target.name)
    except OSError:
        pytest.skip("Symlinks unavailable")
    expected = target.stat().st_size + os.lstat(link).st_size
    assert calculate_directory_size(tmp_path, max_bytes=1000) == expected


def test_clone_failure_redacts_temporary_workspace(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    workspace_path: Path | None = None

    def fake_run(args: list[str], **_: object) -> ProcessResult:
        nonlocal workspace_path
        destination = Path(args[-1])
        workspace_path = destination.parent
        return ProcessResult(128, "", f"fatal: cannot write {destination}", 3)

    monkeypatch.setattr(clone_module, "run_bounded_process", fake_run)
    repository = validate_repository_url("https://github.com/example/project")
    with (
        pytest.raises(CloneError) as exc_info,
        clone_repository(repository, Settings(temporary_parent=tmp_path)),
    ):
        pytest.fail("clone context should not yield")

    assert workspace_path is not None
    assert str(workspace_path) not in str(exc_info.value)
    assert "<temporary-workspace>" in str(exc_info.value)
