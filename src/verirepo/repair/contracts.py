"""Frozen contracts for evidence-backed, analysis-only repair planning."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class PlanningOutcome(StrEnum):
    """Terminal states for an analysis-only repair planning run."""

    PLAN_READY = "plan_ready"
    NEEDS_HUMAN_INPUT = "needs_human_input"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    UNSUPPORTED_REPOSITORY = "unsupported_repository"
    PROVIDER_FAILURE = "provider_failure"
    INTERNAL_FAILURE = "internal_failure"


@dataclass(frozen=True, slots=True)
class IssueInput:
    """Normalized issue text supplied by a user or file."""

    body: str
    source: str = "cli"
    title: str | None = None
    expected_behavior: str | None = None
    actual_behavior: str | None = None
    reproduction_steps: tuple[str, ...] = field(default_factory=tuple)
    constraints: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class EvidenceRef:
    """Locally resolved and hashed reference to one exact repository excerpt."""

    file_path: str
    line_start: int
    line_end: int
    symbol: str | None
    excerpt_hash: str
    reason: str


@dataclass(frozen=True, slots=True)
class RootCauseHypothesis:
    """One bounded root-cause hypothesis, including contrary evidence and unknowns."""

    hypothesis_id: str
    summary: str
    mechanism: str
    confidence: float
    supporting_evidence: tuple[EvidenceRef, ...]
    contradicting_evidence: tuple[EvidenceRef, ...] = field(default_factory=tuple)
    unknowns: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class PlannedChange:
    """A proposed change intent, never a source patch."""

    file_path: str
    symbol: str | None
    change_type: str
    intent: str
    rationale: str
    supporting_evidence: tuple[EvidenceRef, ...]
    estimated_scope: str


@dataclass(frozen=True, slots=True)
class VerificationStep:
    """A deterministic check required in the later execution milestone."""

    step_id: str
    kind: str
    description: str
    target: str | None
    required: bool
    expected_signal: str


@dataclass(frozen=True, slots=True)
class PlanningDraft:
    """Incrementally validated plan ledger assembled by trusted application code."""

    hypotheses: tuple[RootCauseHypothesis, ...] = field(default_factory=tuple)
    planned_changes: tuple[PlannedChange, ...] = field(default_factory=tuple)
    verification_steps: tuple[VerificationStep, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class RepairPlan:
    """Validated, commit-pinned repair plan with no executable patch content."""

    run_id: str
    repo_url: str
    commit_sha: str
    issue: IssueInput
    hypotheses: tuple[RootCauseHypothesis, ...]
    preferred_hypothesis_id: str | None
    planned_changes: tuple[PlannedChange, ...]
    verification_steps: tuple[VerificationStep, ...]
    risks: tuple[str, ...]
    assumptions: tuple[str, ...]
    open_questions: tuple[str, ...]
    outcome: PlanningOutcome


@dataclass(frozen=True, slots=True)
class PlanningTraceStep:
    """Auditable operational action without hidden chain-of-thought."""

    step_number: int
    action: str
    action_reason: str
    arguments: tuple[tuple[str, str], ...]
    result_summary: str


@dataclass(frozen=True, slots=True)
class RepairRunRecord:
    """Immutable metadata for one planning run."""

    run_id: str
    created_at_utc: str
    completed_at_utc: str
    repo_url: str
    commit_sha: str
    model_provider: str
    model_name: str
    runtime_mode: str
    planning_outcome: PlanningOutcome
    step_count: int
    evidence_count: int
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RepairPlanningResult:
    """Final plan or honest terminal refusal plus its operational trace."""

    plan: RepairPlan
    run: RepairRunRecord
    trace: tuple[PlanningTraceStep, ...]
