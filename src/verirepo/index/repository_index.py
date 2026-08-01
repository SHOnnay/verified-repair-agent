"""Bounded in-memory retrieval index for deterministic repository evidence."""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from verirepo.errors import InputValidationError, UnsafeRepositoryError
from verirepo.index.tokenize import tokenize
from verirepo.models import EvidenceChunk, FileRecord, MatchReason, RepoScan, SymbolRecord
from verirepo.repository.source import SourceReadError, read_source_text

if TYPE_CHECKING:
    from verirepo.config import Settings

_MAX_QUERY_CHARS = 4_000
_MAX_SYMBOL_QUERY_CHARS = 512
_MAX_FILE_PATH_CHARS = 1_024
_CONTROL_CHAR_FLOOR = 32
_DELETE_CHAR_CODEPOINT = 127


@dataclass(frozen=True, slots=True)
class IndexedDocument:
    """A bounded text representation retained for one repository file."""

    path: str
    lines: tuple[str, ...]
    path_tokens: frozenset[str]
    symbols: tuple[SymbolRecord, ...]


@dataclass(frozen=True, slots=True)
class IndexBuildResult:
    """The index plus transparent warnings about omitted or unreadable content."""

    index: RepositoryIndex
    warnings: tuple[str, ...]


class RepositoryIndex:
    """Query and structural evidence retrieval over bounded repository text."""

    def __init__(
        self,
        *,
        scan: RepoScan,
        documents: dict[str, IndexedDocument],
        omitted_files: tuple[str, ...] = (),
    ) -> None:
        self.scan = scan
        self._documents = documents
        self.omitted_files = omitted_files

    @property
    def indexed_file_count(self) -> int:
        return len(self._documents)

    def rank(self, query: str, *, limit: int | None = None) -> tuple[EvidenceChunk, ...]:
        """Rank files using filename, symbol, and bounded term-frequency signals."""

        if len(query) > _MAX_QUERY_CHARS:
            msg = "Query exceeds the 4,000-character limit."
            raise InputValidationError(msg)
        query_terms = tokenize(query, remove_stop_words=True)
        if not query_terms:
            msg = "Query must contain at least one meaningful term."
            raise InputValidationError(msg)

        result_limit = limit or 8
        scored: list[tuple[float, MatchReason, IndexedDocument, int]] = []
        for document in self._documents.values():
            if not document.lines:
                continue
            path_score = _path_match_score(document, query_terms)
            symbol_score, symbol_line = _symbol_match_score(document, query_terms)
            term_score, term_line = _term_match_score(document, query_terms)
            score = path_score + symbol_score + term_score
            if score <= 0:
                continue

            if symbol_score >= path_score and symbol_score >= term_score and symbol_score > 0:
                reason: MatchReason = "symbol_match"
                anchor_line = symbol_line
            elif path_score >= term_score and path_score > 0:
                reason = "filename_match"
                anchor_line = term_line or symbol_line or 1
            else:
                reason = "term_match"
                anchor_line = term_line
            scored.append((score, reason, document, max(anchor_line, 1)))

        scored.sort(key=lambda item: (-item[0], item[2].path))
        return tuple(
            _chunk_for_document(
                document,
                anchor_line=anchor_line,
                reason=reason,
                score=score,
                max_lines=40,
            )
            for score, reason, document, anchor_line in scored[:result_limit]
        )

    def architecture_evidence(self, *, limit: int = 10) -> tuple[EvidenceChunk, ...]:
        """Select deterministic structural evidence for an architecture overview."""

        records = {record.path: record for record in self.scan.files}
        ordered = sorted(
            self._documents.values(),
            key=lambda document: (
                _structural_priority(records[document.path], document),
                document.path,
            ),
        )
        chunks: list[EvidenceChunk] = []
        for document in ordered:
            if not document.lines:
                continue
            chunks.append(
                _chunk_for_document(
                    document,
                    anchor_line=1,
                    reason="structural",
                    score=float(100 - _structural_priority(records[document.path], document)),
                    max_lines=60,
                )
            )
            if len(chunks) >= limit:
                break
        return tuple(chunks)

    def read_file(
        self,
        file_path: str,
        *,
        line_start: int,
        line_end: int,
        max_lines: int,
    ) -> EvidenceChunk:
        """Return an exact bounded line range from an already indexed file."""

        _validate_relative_file_path(file_path)
        if line_start < 1 or line_end < line_start:
            msg = "Requested line range is invalid."
            raise InputValidationError(msg)
        if line_end - line_start + 1 > max_lines:
            msg = f"Requested line range exceeds the {max_lines}-line agent limit."
            raise InputValidationError(msg)
        document = self._documents.get(file_path)
        if document is None:
            if file_path in self.omitted_files:
                msg = "The requested file was omitted because the index byte budget was reached."
                raise InputValidationError(msg)
            msg = "The requested file is not present in the repository index."
            raise InputValidationError(msg)
        if not document.lines:
            msg = "The requested file has no readable text lines."
            raise InputValidationError(msg)
        if line_end > len(document.lines):
            msg = f"Requested line {line_end} exceeds file length {len(document.lines)}."
            raise InputValidationError(msg)
        content = "\n".join(document.lines[line_start - 1 : line_end])
        return EvidenceChunk(
            file_path=file_path,
            line_start=line_start,
            line_end=line_end,
            content=content,
            match_reason="structural",
            score=0.0,
        )

    def find_symbol(
        self,
        name: str,
        *,
        limit: int = 5,
        max_lines: int = 40,
    ) -> tuple[EvidenceChunk, ...]:
        """Find statically extracted symbols and return source windows around them."""

        if len(name) > _MAX_SYMBOL_QUERY_CHARS:
            msg = "Symbol query exceeds the 512-character limit."
            raise InputValidationError(msg)
        terms = tokenize(name, remove_stop_words=True)
        if not terms:
            msg = "Symbol query must contain a meaningful term."
            raise InputValidationError(msg)
        matches: list[tuple[float, SymbolRecord, IndexedDocument]] = []
        for document in self._documents.values():
            for symbol in document.symbols:
                symbol_tokens = frozenset(tokenize(symbol.name))
                symbol_text = symbol.name.casefold()
                score = 0.0
                for term in terms:
                    if term in symbol_tokens:
                        score += 10.0
                    elif term in symbol_text:
                        score += 3.0
                if score > 0:
                    matches.append((score, symbol, document))
        matches.sort(key=lambda item: (-item[0], item[1].file_path, item[1].line_start))
        return tuple(
            _chunk_for_document(
                document,
                anchor_line=symbol.line_start,
                reason="symbol_match",
                score=score,
                max_lines=max_lines,
            )
            for score, symbol, document in matches[:limit]
        )

    def indexed_paths(self) -> tuple[str, ...]:
        """Expose the deterministic set of files available to read-only agent tools."""

        return tuple(sorted(self._documents))


def _validate_relative_file_path(file_path: str) -> None:
    if not file_path or len(file_path) > _MAX_FILE_PATH_CHARS:
        msg = "File path must be between 1 and 1,024 characters."
        raise InputValidationError(msg)
    if any(
        ord(character) < _CONTROL_CHAR_FLOOR or ord(character) == _DELETE_CHAR_CODEPOINT
        for character in file_path
    ):
        msg = "File path must not contain control characters."
        raise InputValidationError(msg)
    path = PurePosixPath(file_path)
    if path.is_absolute() or ".." in path.parts or str(path) != file_path:
        msg = "File path must be a normalized repository-relative path."
        raise InputValidationError(msg)


def _safe_repository_path(root: Path, relative_path: str) -> Path:
    candidate = root / relative_path
    try:
        if candidate.is_symlink():
            msg = f"Indexed path became a symbolic link: {relative_path!r}"
            raise UnsafeRepositoryError(msg)
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(root)
    except (OSError, ValueError) as exc:
        msg = f"Indexed file escaped the repository root: {relative_path!r}"
        raise UnsafeRepositoryError(msg) from exc
    if not resolved.is_file():
        msg = f"Indexed path is not a regular repository file: {relative_path!r}"
        raise UnsafeRepositoryError(msg)
    return resolved


def _structural_priority(record: FileRecord, document: IndexedDocument) -> int:
    lower = record.path.casefold()
    name = Path(record.path).name.casefold()
    priority = 6
    if record.is_entry_point:
        priority = 0
    elif name in {"pyproject.toml", "requirements.txt", "setup.py"}:
        priority = 1
    elif name.startswith("readme"):
        priority = 2
    elif lower.endswith(("/settings.py", "/config.py", "/urls.py", "/routes.py")):
        priority = 3
    elif document.symbols:
        priority = 4
    elif record.language == "python":
        priority = 5
    return priority


def _build_priority(record: FileRecord) -> tuple[int, str]:
    name = Path(record.path).name.casefold()
    if record.is_entry_point:
        priority = 0
    elif name in {"pyproject.toml", "requirements.txt", "setup.py"}:
        priority = 1
    elif name.startswith("readme"):
        priority = 2
    elif record.language == "python" and record.parse_status == "parsed":
        priority = 3
    elif record.language == "python":
        priority = 4
    else:
        priority = 5
    return priority, record.path


def build_repository_index(
    *,
    root: Path,
    scan: RepoScan,
    settings: Settings,
) -> IndexBuildResult:
    """Build a deterministic index without exceeding the configured byte budget."""

    canonical_root = root.resolve(strict=True)
    symbols_by_path: dict[str, list[SymbolRecord]] = defaultdict(list)
    for symbol in scan.symbols:
        symbols_by_path[symbol.file_path].append(symbol)

    documents: dict[str, IndexedDocument] = {}
    warnings: list[str] = []
    omitted: list[str] = []
    indexed_bytes = 0

    for record in sorted(scan.files, key=_build_priority):
        if indexed_bytes + record.size_bytes > settings.max_index_bytes:
            omitted.append(record.path)
            continue
        try:
            path = _safe_repository_path(canonical_root, record.path)
            source = read_source_text(path, language=record.language)
        except SourceReadError as exc:
            if len(warnings) < settings.max_warning_count:
                warnings.append(f"Could not index {record.path}: {exc}")
            continue

        encoded_size = len(source.encode("utf-8", errors="replace"))
        if indexed_bytes + encoded_size > settings.max_index_bytes:
            omitted.append(record.path)
            continue
        indexed_bytes += encoded_size

        lines = tuple(source.splitlines())
        document_symbols = tuple(
            sorted(
                symbols_by_path.get(record.path, []),
                key=lambda item: (item.line_start, item.name),
            )
        )
        documents[record.path] = IndexedDocument(
            path=record.path,
            lines=lines,
            path_tokens=frozenset(tokenize(record.path)),
            symbols=document_symbols,
        )

    if omitted:
        warnings.append(
            "Index byte budget reached; "
            f"{len(omitted)} lower-priority files were omitted from retrieval."
        )
    return IndexBuildResult(
        index=RepositoryIndex(
            scan=scan,
            documents=documents,
            omitted_files=tuple(sorted(omitted)),
        ),
        warnings=tuple(warnings[: settings.max_warning_count + 1]),
    )


def _path_match_score(document: IndexedDocument, query_terms: tuple[str, ...]) -> float:
    score = 0.0
    path_text = document.path.casefold()
    for term in query_terms:
        if term in document.path_tokens:
            score += 4.0
        elif term in path_text:
            score += 1.5
    return score


def _symbol_match_score(
    document: IndexedDocument,
    query_terms: tuple[str, ...],
) -> tuple[float, int]:
    best_score = 0.0
    best_line = 1
    for symbol in document.symbols:
        symbol_tokens = frozenset(tokenize(symbol.name))
        symbol_text = symbol.name.casefold()
        score = 0.0
        for term in query_terms:
            if term in symbol_tokens:
                score += 5.0
            elif term in symbol_text:
                score += 2.0
        if score > best_score:
            best_score = score
            best_line = symbol.line_start
    return best_score, best_line


def _term_match_score(
    document: IndexedDocument,
    query_terms: tuple[str, ...],
) -> tuple[float, int]:
    counts = dict.fromkeys(query_terms, 0)
    best_line_score = 0
    best_line = 1
    for index, line in enumerate(document.lines, start=1):
        terms = tokenize(line)
        term_set = frozenset(terms)
        for term in query_terms:
            counts[term] += terms.count(term)
        line_score = sum(1 for term in query_terms if term in term_set)
        if line_score > best_line_score:
            best_line_score = line_score
            best_line = index
    score = sum(math.log1p(counts[term]) for term in query_terms)
    return score, best_line


def _chunk_for_document(
    document: IndexedDocument,
    *,
    anchor_line: int,
    reason: MatchReason,
    score: float,
    max_lines: int,
) -> EvidenceChunk:
    if not document.lines:
        return EvidenceChunk(document.path, 1, 1, "", reason, round(score, 4))
    half_window = max_lines // 2
    line_start = max(1, anchor_line - half_window)
    line_end = min(len(document.lines), line_start + max_lines - 1)
    line_start = max(1, line_end - max_lines + 1)
    selected_lines = list(document.lines[line_start - 1 : line_end])
    max_chars = 16_000
    while len(selected_lines) > 1 and len("\n".join(selected_lines)) > max_chars:
        selected_lines.pop()
        line_end -= 1
    if selected_lines and len(selected_lines[0]) > max_chars:
        selected_lines[0] = selected_lines[0][:max_chars]
        line_end = line_start
    content = "\n".join(selected_lines)
    return EvidenceChunk(
        file_path=document.path,
        line_start=line_start,
        line_end=line_end,
        content=content,
        match_reason=reason,
        score=round(score, 4),
    )
