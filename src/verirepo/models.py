"""Frozen public data contracts for VeriRepo v0.1."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

ParseStatus = Literal["parsed", "failed", "skipped", "not_applicable"]
SymbolKind = Literal["function", "class", "method"]
MatchReason = Literal["filename_match", "symbol_match", "term_match", "structural"]
AgentActionName = Literal[
    "inspect_structure",
    "search_code",
    "find_symbol",
    "read_file",
    "finish",
]


@dataclass(frozen=True, slots=True)
class FileRecord:
    """A deterministic inventory record for one scanned repository file."""

    path: str
    language: str | None
    size_bytes: int
    is_entry_point: bool
    entry_point_reason: str | None
    parse_status: ParseStatus = "not_applicable"
    warning: str | None = None


@dataclass(frozen=True, slots=True)
class SymbolRecord:
    """A statically extracted Python symbol and its source range."""

    file_path: str
    name: str
    kind: SymbolKind
    line_start: int
    line_end: int


@dataclass(frozen=True, slots=True)
class ManifestInfo:
    """Dependencies statically extracted from a supported Python manifest."""

    manifest_type: str
    dependencies: tuple[str, ...]
    warning: str | None = None


@dataclass(frozen=True, slots=True)
class RepoScan:
    """Complete deterministic repository scan output."""

    repo_url: str
    commit_sha: str
    files: tuple[FileRecord, ...]
    symbols: tuple[SymbolRecord, ...]
    manifests: tuple[ManifestInfo, ...]
    frameworks: dict[str, str]
    warnings: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class EvidenceChunk:
    """An exact source window selected as evidence for a query."""

    file_path: str
    line_start: int
    line_end: int
    content: str
    match_reason: MatchReason
    score: float


@dataclass(frozen=True, slots=True)
class GroundedAnswer:
    """A model answer whose citations have passed deterministic validation."""

    answer_text: str
    citations: tuple[EvidenceChunk, ...]
    grounded: bool
    refusal_reason: str | None = None


@dataclass(frozen=True, slots=True)
class AgentTraceStep:
    """One externally observable agent action and its bounded result summary."""

    step_number: int
    action: AgentActionName
    action_reason: str
    arguments: tuple[tuple[str, str], ...]
    result_summary: str


@dataclass(frozen=True, slots=True)
class AgentRunResult:
    """Final answer plus an auditable trace of tool choices, not hidden reasoning."""

    answer: GroundedAnswer
    trace: tuple[AgentTraceStep, ...]
    completed: bool
    stop_reason: str


def repo_scan_to_dict(scan: RepoScan) -> dict[str, Any]:
    """Serialize a scan into deterministic, JSON-compatible built-ins."""

    value = asdict(scan)
    value["frameworks"] = dict(sorted(scan.frameworks.items()))
    return value
