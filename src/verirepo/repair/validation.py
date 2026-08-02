"""Deterministic conversion and validation of model-authored repair plans."""

from __future__ import annotations

import hashlib
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from verirepo.errors import CitationValidationError, InputValidationError
from verirepo.repair.contracts import (
    EvidenceRef,
    IssueInput,
    PlannedChange,
    PlanningOutcome,
    RepairPlan,
    RootCauseHypothesis,
    VerificationStep,
)

if TYPE_CHECKING:
    from verirepo.models import EvidenceChunk, RepoScan
    from verirepo.repair.schemas import ModelEvidenceCitation, ModelRepairPlan


def _evidence_map(evidence: tuple[EvidenceChunk, ...]) -> dict[str, EvidenceChunk]:
    return {f"E{index}": chunk for index, chunk in enumerate(evidence, start=1)}


def _resolve_citation(
    citation: ModelEvidenceCitation,
    *,
    available: dict[str, EvidenceChunk],
    scan: RepoScan,
) -> EvidenceRef:
    chunk = available.get(citation.evidence_id)
    if chunk is None:
        msg = f"Unknown evidence identifier: {citation.evidence_id}"
        raise CitationValidationError(msg)
    file_lines = {
        item.path: item
        for item in scan.files
        if item.warning is None and item.parse_status != "skipped"
    }
    if chunk.file_path not in file_lines:
        msg = f"Evidence points to a file outside the current scan: {chunk.file_path}"
        raise CitationValidationError(msg)
    if chunk.line_start < 1 or chunk.line_end < chunk.line_start:
        msg = f"Evidence has an invalid line range: {citation.evidence_id}"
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
    return EvidenceRef(
        file_path=chunk.file_path,
        line_start=chunk.line_start,
        line_end=chunk.line_end,
        symbol=symbol,
        excerpt_hash=digest,
        reason=citation.reason,
    )


def validate_model_plan(
    *,
    model_plan: ModelRepairPlan,
    run_id: str,
    issue: IssueInput,
    scan: RepoScan,
    evidence: tuple[EvidenceChunk, ...],
) -> RepairPlan:
    """Resolve evidence IDs and enforce plan invariants before accepting a plan."""

    available = _evidence_map(evidence)
    hypothesis_ids = [item.hypothesis_id for item in model_plan.hypotheses]
    if len(hypothesis_ids) != len(set(hypothesis_ids)):
        msg = "Hypothesis identifiers must be unique."
        raise InputValidationError(msg)
    verification_ids = [item.step_id for item in model_plan.verification_steps]
    if len(verification_ids) != len(set(verification_ids)):
        msg = "Verification step identifiers must be unique."
        raise InputValidationError(msg)
    hypotheses = tuple(
        RootCauseHypothesis(
            hypothesis_id=item.hypothesis_id,
            summary=item.summary,
            mechanism=item.mechanism,
            confidence=item.confidence,
            supporting_evidence=tuple(
                _resolve_citation(citation, available=available, scan=scan)
                for citation in item.supporting_evidence
            ),
            contradicting_evidence=tuple(
                _resolve_citation(citation, available=available, scan=scan)
                for citation in item.contradicting_evidence
            ),
            unknowns=tuple(item.unknowns),
        )
        for item in model_plan.hypotheses
    )
    known_paths = {item.path for item in scan.files}
    planned_changes: list[PlannedChange] = []
    for item in model_plan.planned_changes:
        path = PurePosixPath(item.file_path)
        is_new_test = item.change_type == "add_test" and path.parts and path.parts[0] == "tests"
        if item.file_path not in known_paths and not is_new_test:
            msg = f"Planned file is absent from the scan and is not a new test: {item.file_path}"
            raise InputValidationError(msg)
        planned_changes.append(
            PlannedChange(
                file_path=item.file_path,
                symbol=item.symbol,
                change_type=item.change_type,
                intent=item.intent,
                rationale=item.rationale,
                supporting_evidence=tuple(
                    _resolve_citation(citation, available=available, scan=scan)
                    for citation in item.supporting_evidence
                ),
                estimated_scope=item.estimated_scope,
            )
        )
    verification_steps = tuple(
        VerificationStep(
            step_id=item.step_id,
            kind=item.kind,
            description=item.description,
            target=item.target,
            required=item.required,
            expected_signal=item.expected_signal,
        )
        for item in model_plan.verification_steps
    )
    if not any(item.required for item in verification_steps):
        msg = "A ready plan must contain at least one required verification step."
        raise InputValidationError(msg)
    if not any(
        item.required and item.kind in {"reproduce", "regression_test"}
        for item in verification_steps
    ):
        msg = (
            "A ready plan must require reproduction or a regression test before "
            "claiming future verification."
        )
        raise InputValidationError(msg)
    return RepairPlan(
        run_id=run_id,
        repo_url=scan.repo_url,
        commit_sha=scan.commit_sha,
        issue=issue,
        hypotheses=hypotheses,
        preferred_hypothesis_id=model_plan.preferred_hypothesis_id,
        planned_changes=tuple(planned_changes),
        verification_steps=verification_steps,
        risks=tuple(model_plan.risks),
        assumptions=tuple(model_plan.assumptions),
        open_questions=tuple(model_plan.open_questions),
        outcome=PlanningOutcome.PLAN_READY,
    )
