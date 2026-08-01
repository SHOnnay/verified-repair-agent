"""Orchestration for deterministic repository scanning."""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING

from verirepo.models import FileRecord, ManifestInfo, RepoScan, SymbolRecord
from verirepo.repository.entrypoints import detect_entry_point
from verirepo.repository.frameworks import detect_frameworks, detect_source_frameworks
from verirepo.repository.manifests import ManifestParseResult, parse_manifest
from verirepo.repository.source import SourceReadError, read_source_text
from verirepo.repository.symbols import parse_python_symbols
from verirepo.repository.walker import ScannedPath, walk_repository

if TYPE_CHECKING:
    from pathlib import Path

    from verirepo.config import Settings

_LOGGER = logging.getLogger(__name__)


def _warning_text(path: str, message: str) -> str:
    return f"{path}: {message}"


def _append_warning(warnings: list[str], message: str, settings: Settings) -> None:
    if len(warnings) < settings.max_warning_count:
        warnings.append(message)
    elif len(warnings) == settings.max_warning_count:
        warnings.append("Additional repository warnings were suppressed.")


def _parse_manifests(
    files: tuple[ScannedPath, ...],
) -> tuple[tuple[ManifestInfo, ...], tuple[str, ...], tuple[str, ...]]:
    manifests: list[ManifestInfo] = []
    console_scripts: list[str] = []
    warnings: list[str] = []
    for item in files:
        # ManifestInfo intentionally has no path field in v0.1, so only root manifests
        # are parsed; nested package manifests would otherwise become ambiguous.
        if "/" in item.relative_path:
            continue
        result: ManifestParseResult | None = parse_manifest(item.absolute_path)
        if result is None:
            continue
        manifests.append(result.info)
        console_scripts.extend(result.console_scripts)
        if result.info.warning is not None:
            warnings.append(_warning_text(item.relative_path, result.info.warning))
    manifests.sort(key=lambda item: item.manifest_type)
    return tuple(manifests), tuple(dict.fromkeys(console_scripts)), tuple(warnings)


def scan_cloned_repository(
    *,
    root: Path,
    repository_url: str,
    commit_sha: str,
    settings: Settings,
) -> RepoScan:
    """Build an immutable RepoScan without importing or executing repository code."""

    started = time.monotonic()
    _LOGGER.info("scan_started repository=%s commit=%s", repository_url, commit_sha)
    walk = walk_repository(root, settings)
    manifests, console_scripts, manifest_warnings = _parse_manifests(walk.files)

    warnings: list[str] = []
    for warning in (*walk.warnings, *manifest_warnings):
        _append_warning(warnings, warning, settings)

    file_records: list[FileRecord] = []
    symbols: list[SymbolRecord] = []
    source_framework_matches: dict[str, str] = {}

    for item in walk.files:
        if item.language != "python":
            is_entry_point, reason = detect_entry_point(
                file_path=item.relative_path,
                tree=None,
                console_scripts=console_scripts,
            )
            file_records.append(
                FileRecord(
                    path=item.relative_path,
                    language=item.language,
                    size_bytes=item.size_bytes,
                    is_entry_point=is_entry_point,
                    entry_point_reason=reason,
                )
            )
            continue

        try:
            source = read_source_text(item.absolute_path, language=item.language)
        except SourceReadError as exc:
            warning = f"Could not decode Python source: {exc}"
            _append_warning(warnings, _warning_text(item.relative_path, warning), settings)
            is_entry_point, reason = detect_entry_point(
                file_path=item.relative_path,
                tree=None,
                console_scripts=console_scripts,
            )
            file_records.append(
                FileRecord(
                    path=item.relative_path,
                    language=item.language,
                    size_bytes=item.size_bytes,
                    is_entry_point=is_entry_point,
                    entry_point_reason=reason,
                    parse_status="failed",
                    warning=warning,
                )
            )
            continue

        source_matches = detect_source_frameworks(
            file_path=item.relative_path,
            source=source,
        )
        for framework, matched_signal in source_matches.items():
            source_framework_matches.setdefault(framework, matched_signal)

        try:
            parsed = parse_python_symbols(source, file_path=item.relative_path)
        except (SyntaxError, ValueError, RecursionError, MemoryError) as exc:
            if isinstance(exc, SyntaxError):
                location = f"line {exc.lineno}" if exc.lineno is not None else "unknown line"
                warning = f"Python syntax error at {location}: {exc.msg}"
            else:
                warning = f"Python AST parsing failed: {exc}"
            _append_warning(warnings, _warning_text(item.relative_path, warning), settings)
            is_entry_point, reason = detect_entry_point(
                file_path=item.relative_path,
                tree=None,
                console_scripts=console_scripts,
            )
            file_records.append(
                FileRecord(
                    path=item.relative_path,
                    language=item.language,
                    size_bytes=item.size_bytes,
                    is_entry_point=is_entry_point,
                    entry_point_reason=reason,
                    parse_status="failed",
                    warning=warning,
                )
            )
            continue

        is_entry_point, reason = detect_entry_point(
            file_path=item.relative_path,
            tree=parsed.tree,
            console_scripts=console_scripts,
        )
        symbols.extend(parsed.symbols)
        file_records.append(
            FileRecord(
                path=item.relative_path,
                language=item.language,
                size_bytes=item.size_bytes,
                is_entry_point=is_entry_point,
                entry_point_reason=reason,
                parse_status="parsed",
            )
        )

    dependencies = [dependency for manifest in manifests for dependency in manifest.dependencies]
    frameworks = detect_frameworks(
        dependencies=dependencies,
        file_paths=(item.relative_path for item in walk.files),
        source_matches=source_framework_matches,
    )

    file_records.sort(key=lambda item: item.path)
    symbols.sort(key=lambda item: (item.file_path, item.line_start, item.name))
    scan = RepoScan(
        repo_url=repository_url,
        commit_sha=commit_sha,
        files=tuple(file_records),
        symbols=tuple(symbols),
        manifests=manifests,
        frameworks=frameworks,
        warnings=tuple(warnings),
    )
    elapsed_ms = int((time.monotonic() - started) * 1000)
    _LOGGER.info(
        "scan_completed repository=%s elapsed_ms=%s files=%s symbols=%s warnings=%s",
        repository_url,
        elapsed_ms,
        len(scan.files),
        len(scan.symbols),
        len(scan.warnings),
    )
    return scan
