"""Deterministic validation and assembly for incremental repair plans."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from verirepo.errors import CitationValidationError, InputValidationError
from verirepo.repair.contracts import (
    EvidenceRef,
    IssueInput,
    PlannedChange,
    PlanningDraft,
    PlanningOutcome,
    RepairPlan,
    RootCauseHypothesis,
    VerificationStep,
)

if TYPE_CHECKING:
    from verirepo.models import EvidenceChunk, RepoScan
    from verirepo.repair.schemas import (
        ModelHypothesisRecord,
        ModelPlannedChangeRecord,
        ModelVerificationStepRecord,
    )

_MAX_HYPOTHESES = 3
_MAX_PLANNED_CHANGES = 5
_MAX_VERIFICATION_STEPS = 12


def _evidence_map(evidence: tuple[EvidenceChunk, ...]) -> dict[str, EvidenceChunk]:
    return {f"E{index}": chunk for index, chunk in enumerate(evidence, start=1)}


def _resolve_evidence_ids(
    identifiers: list[str],
    *,
    reason: str,
    available: dict[str, EvidenceChunk],
    scan: RepoScan,
) -> tuple[EvidenceRef, ...]:
    resolved: list[EvidenceRef] = []
    known_files = {
        item.path for item in scan.files if item.warning is None and item.parse_status != "skipped"
    }
    for identifier in identifiers:
        chunk = available.get(identifier)
        if chunk is None:
            msg = f"Unknown evidence identifier: {identifier}"
            raise CitationValidationError(msg)
        if chunk.file_path not in known_files:
            msg = f"Evidence points outside the current scan: {chunk.file_path}"
            raise CitationValidationError(msg)
        if chunk.line_start < 1 or chunk.line_end < chunk.line_start:
            msg = f"Evidence has an invalid line range: {identifier}"
            raise CitationValidationError(msg)
        digest = hashlib.sha256(chunk.content.encode("utf-8")).hexdigest()
        symbol = next(
            (
                item.name
                for item in scan.symbols
                if item.file_path == chunk.file_path
                and item.line_start <= chunk.line_start
                and item.line_end >= chunk.line_end
            ),
            None,
        )
        resolved.append(
            EvidenceRef(
                file_path=chunk.file_path,
                line_start=chunk.line_start,
                line_end=chunk.line_end,
                symbol=symbol,
                excerpt_hash=digest,
                reason=reason,
            )
        )
    return tuple(resolved)


def record_hypothesis(
    *,
    draft: PlanningDraft,
    record: ModelHypothesisRecord,
    scan: RepoScan,
    evidence: tuple[EvidenceChunk, ...],
) -> PlanningDraft:
    """Validate and append one hypothesis to the immutable planning ledger."""

    if len(draft.hypotheses) >= _MAX_HYPOTHESES:
        msg = f"At most {_MAX_HYPOTHESES} hypotheses may be recorded."
        raise InputValidationError(msg)
    if any(item.hypothesis_id == record.hypothesis_id for item in draft.hypotheses):
        msg = f"Duplicate hypothesis identifier: {record.hypothesis_id}"
        raise InputValidationError(msg)
    available = _evidence_map(evidence)
    supporting = _resolve_evidence_ids(
        record.supporting_evidence_ids,
        reason=f"Supports hypothesis {record.hypothesis_id}: {record.summary}",
        available=available,
        scan=scan,
    )
    contradicting = _resolve_evidence_ids(
        record.contradicting_evidence_ids,
        reason=f"Potentially contradicts hypothesis {record.hypothesis_id}",
        available=available,
        scan=scan,
    )
    hypothesis = RootCauseHypothesis(
        hypothesis_id=record.hypothesis_id,
        summary=record.summary,
        mechanism=record.mechanism,
        confidence=record.confidence,
        supporting_evidence=supporting,
        contradicting_evidence=contradicting,
        unknowns=tuple(record.unknowns),
    )
    return replace(draft, hypotheses=(*draft.hypotheses, hypothesis))


def record_planned_change(
    *,
    draft: PlanningDraft,
    record: ModelPlannedChangeRecord,
    scan: RepoScan,
    evidence: tuple[EvidenceChunk, ...],
) -> PlanningDraft:
    """Validate and append one minimal change intent."""

    if not draft.hypotheses:
        msg = "Record at least one grounded hypothesis before a planned change."
        raise InputValidationError(msg)
    if len(draft.planned_changes) >= _MAX_PLANNED_CHANGES:
        msg = f"At most {_MAX_PLANNED_CHANGES} planned changes may be recorded."
        raise InputValidationError(msg)
    duplicate_key = (record.file_path, record.symbol, record.change_type)
    if any(
        (item.file_path, item.symbol, item.change_type) == duplicate_key
        for item in draft.planned_changes
    ):
        msg = "An equivalent planned change is already recorded."
        raise InputValidationError(msg)
    path = PurePosixPath(record.file_path)
    known_paths = {item.path for item in scan.files}
    is_new_test = record.change_type == "add_test" and path.parts and path.parts[0] == "tests"
    if record.file_path not in known_paths and not is_new_test:
        msg = f"Planned file is absent from the scan and is not a new test: {record.file_path}"
        raise InputValidationError(msg)
    available = _evidence_map(evidence)
    supporting = _resolve_evidence_ids(
        record.supporting_evidence_ids,
        reason=f"Supports planned change in {record.file_path}: {record.intent}",
        available=available,
        scan=scan,
    )
    planned_change = PlannedChange(
        file_path=record.file_path,
        symbol=record.symbol,
        change_type=record.change_type,
        intent=record.intent,
        rationale=record.rationale,
        supporting_evidence=supporting,
        estimated_scope=record.estimated_scope,
    )
    return replace(draft, planned_changes=(*draft.planned_changes, planned_change))


def record_verification_step(
    *,
    draft: PlanningDraft,
    record: ModelVerificationStepRecord,
) -> PlanningDraft:
    """Validate and append one future deterministic verification requirement."""

    if not draft.planned_changes:
        msg = "Record at least one planned change before verification steps."
        raise InputValidationError(msg)
    if len(draft.verification_steps) >= _MAX_VERIFICATION_STEPS:
        msg = f"At most {_MAX_VERIFICATION_STEPS} verification steps may be recorded."
        raise InputValidationError(msg)
    if any(item.step_id == record.step_id for item in draft.verification_steps):
        msg = f"Duplicate verification step identifier: {record.step_id}"
        raise InputValidationError(msg)
    step = VerificationStep(
        step_id=record.step_id,
        kind=record.kind,
        description=record.description,
        target=record.target,
        required=record.required,
        expected_signal=record.expected_signal,
    )
    return replace(draft, verification_steps=(*draft.verification_steps, step))


def draft_is_ready(draft: PlanningDraft) -> bool:
    """Return whether the ledger contains the minimum accepted plan components."""

    return bool(
        draft.hypotheses
        and draft.planned_changes
        and any(item.required for item in draft.verification_steps)
        and any(
            item.required and item.kind in {"reproduce", "regression_test"}
            for item in draft.verification_steps
        )
    )


def finalize_draft(
    *,
    draft: PlanningDraft,
    run_id: str,
    issue: IssueInput,
    scan: RepoScan,
    preferred_hypothesis_id: str | None,
    risks: tuple[str, ...],
    assumptions: tuple[str, ...],
    open_questions: tuple[str, ...],
) -> RepairPlan:
    """Assemble the final plan locally after validating all ledger invariants."""

    if not draft.hypotheses:
        msg = "A ready plan requires at least one grounded hypothesis."
        raise InputValidationError(msg)
    if not draft.planned_changes:
        msg = "A ready plan requires at least one planned change."
        raise InputValidationError(msg)
    if not draft.verification_steps:
        msg = "A ready plan requires at least one verification step."
        raise InputValidationError(msg)
    if not any(item.required for item in draft.verification_steps):
        msg = "A ready plan must contain at least one required verification step."
        raise InputValidationError(msg)
    if not any(
        item.required and item.kind in {"reproduce", "regression_test"}
        for item in draft.verification_steps
    ):
        msg = (
            "A ready plan must require reproduction or a regression test before "
            "claiming future verification."
        )
        raise InputValidationError(msg)
    known_ids = {item.hypothesis_id for item in draft.hypotheses}
    selected = preferred_hypothesis_id
    if selected is None:
        selected = max(
            draft.hypotheses,
            key=lambda item: (item.confidence, int(item.hypothesis_id[1:])),
        ).hypothesis_id
    if selected not in known_ids:
        msg = "preferred_hypothesis_id must identify a recorded hypothesis."
        raise InputValidationError(msg)
    return RepairPlan(
        run_id=run_id,
        repo_url=scan.repo_url,
        commit_sha=scan.commit_sha,
        issue=issue,
        hypotheses=draft.hypotheses,
        preferred_hypothesis_id=selected,
        planned_changes=draft.planned_changes,
        verification_steps=draft.verification_steps,
        risks=risks,
        assumptions=assumptions,
        open_questions=open_questions,
        outcome=PlanningOutcome.PLAN_READY,
    )
