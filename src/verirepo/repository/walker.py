"""Deterministic, non-following filesystem inventory for cloned repositories."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from verirepo.errors import AnalysisError, RepositoryLimitError, UnsafeRepositoryError

if TYPE_CHECKING:
    from verirepo.config import Settings

IGNORED_DIRECTORIES = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".nox",
        ".venv",
        "venv",
        "env",
        "node_modules",
        "build",
        "dist",
        "site-packages",
        "coverage",
        "htmlcov",
    }
)

_GENERATED_SUFFIXES = (
    ".pyc",
    ".pyo",
    ".so",
    ".dll",
    ".dylib",
    ".exe",
    ".class",
    ".jar",
    ".whl",
    ".zip",
    ".tar",
    ".tgz",
    ".gz",
    ".7z",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".mp3",
    ".mp4",
    ".mov",
    ".avi",
    ".woff",
    ".woff2",
    ".ttf",
)
_CONTROL_CHAR_FLOOR = 32
_DELETE_CHAR_CODEPOINT = 127
_HORIZONTAL_TAB_CODEPOINT = 9
_CARRIAGE_RETURN_CODEPOINT = 13
_BINARY_RATIO_THRESHOLD = 0.30


@dataclass(frozen=True, slots=True)
class ScannedPath:
    """An eligible regular file discovered beneath the repository root."""

    absolute_path: Path
    relative_path: str
    language: str | None
    size_bytes: int


@dataclass(frozen=True, slots=True)
class WalkResult:
    """Eligible files plus deterministic warnings about skipped content."""

    files: tuple[ScannedPath, ...]
    warnings: tuple[str, ...]
    encountered_files: int


def _append_warning(warnings: list[str], message: str, *, limit: int) -> None:
    if len(warnings) < limit:
        warnings.append(message)
    elif len(warnings) == limit:
        warnings.append("Additional repository warnings were suppressed.")


def _safe_os_error(exc: OSError) -> str:
    return exc.strerror or type(exc).__name__


def _contains_control_characters(value: str) -> bool:
    return any(
        ord(character) < _CONTROL_CHAR_FLOOR or ord(character) == _DELETE_CHAR_CODEPOINT
        for character in value
    )


def _is_probably_binary(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            sample = handle.read(8192)
    except OSError as exc:
        msg = f"Unable to read file for binary detection: {_safe_os_error(exc)}"
        raise AnalysisError(msg) from exc
    if not sample:
        return False
    if b"\x00" in sample:
        return True
    suspicious = sum(
        byte < _HORIZONTAL_TAB_CODEPOINT
        or (_CARRIAGE_RETURN_CODEPOINT < byte < _CONTROL_CHAR_FLOOR)
        for byte in sample
    )
    return suspicious / len(sample) > _BINARY_RATIO_THRESHOLD


def _classify_language(path: Path) -> str | None:
    return "python" if path.suffix.lower() == ".py" else None


def _symlink_escapes_repository(root: Path, link: Path) -> bool:
    try:
        target = link.readlink()
    except OSError:
        return True
    target_path = Path(target)
    if target_path.is_absolute():
        return True
    resolved = (link.parent / target_path).resolve(strict=False)
    try:
        resolved.relative_to(root)
    except ValueError:
        return True
    return False


def walk_repository(root: Path, settings: Settings) -> WalkResult:  # noqa: PLR0912, PLR0915
    """Walk a repository deterministically without following symbolic links."""

    canonical_root = root.resolve(strict=True)
    files: list[ScannedPath] = []
    warnings: list[str] = []
    encountered_files = 0
    pending = [canonical_root]

    while pending:
        directory = pending.pop()
        try:
            entries = sorted(
                os.scandir(directory),
                key=lambda item: (item.name.casefold(), item.name),
            )
        except OSError as exc:
            relative = directory.relative_to(canonical_root).as_posix() or "."
            _append_warning(
                warnings,
                f"Could not scan directory {relative}: {_safe_os_error(exc)}",
                limit=settings.max_warning_count,
            )
            continue

        child_directories: list[Path] = []
        for entry in entries:
            path = Path(entry.path)
            relative_path = path.relative_to(canonical_root).as_posix()
            has_control_characters = _contains_control_characters(relative_path)
            try:
                # Symlinks are inspected before name-based skipping so an escaping
                # link cannot hide behind an unusual filename.
                if entry.is_symlink():
                    if _symlink_escapes_repository(canonical_root, path):
                        msg = f"Repository contains an escaping symlink: {relative_path!r}"
                        raise UnsafeRepositoryError(msg)
                    _append_warning(
                        warnings,
                        f"Skipped internal symlink: {relative_path!r}",
                        limit=settings.max_warning_count,
                    )
                    continue

                if entry.is_dir(follow_symlinks=False):
                    if has_control_characters:
                        _append_warning(
                            warnings,
                            f"Skipped directory containing control characters: {relative_path!r}",
                            limit=settings.max_warning_count,
                        )
                        continue
                    if entry.name.casefold() in IGNORED_DIRECTORIES:
                        continue
                    child_directories.append(path)
                    continue

                if not entry.is_file(follow_symlinks=False):
                    _append_warning(
                        warnings,
                        f"Skipped non-regular filesystem entry: {relative_path!r}",
                        limit=settings.max_warning_count,
                    )
                    continue

                # Count every regular file, including files later skipped for unsafe
                # names, size, generated content, or binary content. This prevents a
                # repository from bypassing the file-count cap with skipped files.
                encountered_files += 1
                if encountered_files > settings.max_file_count:
                    msg = (
                        "Repository exceeds the configured "
                        f"{settings.max_file_count}-file scan cap."
                    )
                    raise RepositoryLimitError(msg)

                if has_control_characters:
                    _append_warning(
                        warnings,
                        f"Skipped file containing control characters: {relative_path!r}",
                        limit=settings.max_warning_count,
                    )
                    continue

                stat_result = entry.stat(follow_symlinks=False)
                if stat_result.st_size > settings.max_file_bytes:
                    _append_warning(
                        warnings,
                        (f"Skipped oversized file {relative_path} ({stat_result.st_size} bytes)."),
                        limit=settings.max_warning_count,
                    )
                    continue
                lower_name = entry.name.casefold()
                if lower_name.endswith(_GENERATED_SUFFIXES) or lower_name.endswith(".min.js"):
                    _append_warning(
                        warnings,
                        f"Skipped generated or binary artifact: {relative_path}",
                        limit=settings.max_warning_count,
                    )
                    continue
                try:
                    is_binary = _is_probably_binary(path)
                except AnalysisError as exc:
                    _append_warning(
                        warnings,
                        f"Skipped unreadable file {relative_path}: {exc}",
                        limit=settings.max_warning_count,
                    )
                    continue
                if is_binary:
                    _append_warning(
                        warnings,
                        f"Skipped probable binary file: {relative_path}",
                        limit=settings.max_warning_count,
                    )
                    continue

                files.append(
                    ScannedPath(
                        absolute_path=path,
                        relative_path=relative_path,
                        language=_classify_language(path),
                        size_bytes=stat_result.st_size,
                    )
                )
            except OSError as exc:
                _append_warning(
                    warnings,
                    f"Could not inspect {relative_path!r}: {_safe_os_error(exc)}",
                    limit=settings.max_warning_count,
                )
        pending.extend(reversed(child_directories))

    files.sort(key=lambda item: item.relative_path)
    return WalkResult(
        files=tuple(files),
        warnings=tuple(warnings),
        encountered_files=encountered_files,
    )
