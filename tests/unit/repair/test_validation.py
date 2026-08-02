from __future__ import annotations

import pytest

from verirepo.errors import CitationValidationError, InputValidationError
from verirepo.models import EvidenceChunk, FileRecord, RepoScan, SymbolRecord
from verirepo.repair.contracts import IssueInput, PlanningDraft, PlanningOutcome
from verirepo.repair.schemas import (
    ModelHypothesisRecord,
    ModelPlannedChangeRecord,
    ModelVerificationStepRecord,
)
from verirepo.repair.validation import (
    draft_is_ready,
    finalize_draft,
    record_hypothesis,
    record_planned_change,
    record_verification_step,
)


def _scan() -> RepoScan:
    return RepoScan(
        repo_url="https://github.com/example/demo",
        commit_sha="a" * 40,
        files=(
            FileRecord(
                path="app/orders.py",
                language="python",
                size_bytes=100,
                is_entry_point=False,
                entry_point_reason=None,
                parse_status="parsed",
            ),
        ),
        symbols=(
            SymbolRecord(
                file_path="app/orders.py",
                name="create_order",
                kind="function",
                line_start=1,
                line_end=20,
            ),
        ),
        manifests=(),
        frameworks={},
    )


def _evidence() -> tuple[EvidenceChunk, ...]:
    return (
        EvidenceChunk(
            file_path="app/orders.py",
            line_start=1,
            line_end=3,
            content="def create_order(quantity):\n    return quantity * 10\n",
            match_reason="term_match",
            score=1.0,
        ),
    )


def _hypothesis(evidence_id: str = "E1") -> ModelHypothesisRecord:
    return ModelHypothesisRecord(
        hypothesis_id="H1",
        summary="Quantity is not validated",
        mechanism="Negative values reach total calculation",
        confidence=0.8,
        supporting_evidence_ids=[evidence_id],
        contradicting_evidence_ids=[],
        unknowns=["Runtime request validation is not executed in this milestone"],
    )


def _change(file_path: str = "app/orders.py") -> ModelPlannedChangeRecord:
    return ModelPlannedChangeRecord(
        file_path=file_path,
        symbol="create_order",
        change_type="modify",
        intent="Reject negative quantities before calculation",
        rationale="The cited function accepts the value unchecked",
        supporting_evidence_ids=["E1"],
        estimated_scope="small",
    )


def _verification(kind: str = "regression_test") -> ModelVerificationStepRecord:
    return ModelVerificationStepRecord.model_validate(
        {
            "step_id": "V1",
            "kind": kind,
            "description": "Add a negative-quantity test",
            "target": "tests/test_orders.py",
            "required": True,
            "expected_signal": "Fails before the fix and passes after it",
        }
    )


def _complete_draft() -> PlanningDraft:
    draft = record_hypothesis(
        draft=PlanningDraft(),
        record=_hypothesis(),
        scan=_scan(),
        evidence=_evidence(),
    )
    draft = record_planned_change(
        draft=draft,
        record=_change(),
        scan=_scan(),
        evidence=_evidence(),
    )
    return record_verification_step(draft=draft, record=_verification())


def test_incremental_records_resolve_and_hash_evidence() -> None:
    draft = _complete_draft()
    assert draft_is_ready(draft)
    assert len(draft.hypotheses[0].supporting_evidence[0].excerpt_hash) == 64
    plan = finalize_draft(
        draft=draft,
        run_id="vrp_test",
        issue=IssueInput(body="negative quantity"),
        scan=_scan(),
        preferred_hypothesis_id=None,
        risks=(),
        assumptions=(),
        open_questions=(),
    )
    assert plan.outcome is PlanningOutcome.PLAN_READY
    assert plan.preferred_hypothesis_id == "H1"


def test_record_hypothesis_rejects_unknown_evidence_id() -> None:
    with pytest.raises(CitationValidationError):
        record_hypothesis(
            draft=PlanningDraft(),
            record=_hypothesis(evidence_id="E2"),
            scan=_scan(),
            evidence=_evidence(),
        )


def test_record_change_requires_hypothesis() -> None:
    with pytest.raises(InputValidationError):
        record_planned_change(
            draft=PlanningDraft(),
            record=_change(),
            scan=_scan(),
            evidence=_evidence(),
        )


def test_record_change_rejects_unknown_planned_file() -> None:
    draft = record_hypothesis(
        draft=PlanningDraft(),
        record=_hypothesis(),
        scan=_scan(),
        evidence=_evidence(),
    )
    with pytest.raises(InputValidationError):
        record_planned_change(
            draft=draft,
            record=_change(file_path="app/missing.py"),
            scan=_scan(),
            evidence=_evidence(),
        )


def test_finalize_requires_reproduction_or_regression_test() -> None:
    draft = record_hypothesis(
        draft=PlanningDraft(),
        record=_hypothesis(),
        scan=_scan(),
        evidence=_evidence(),
    )
    draft = record_planned_change(
        draft=draft,
        record=_change(),
        scan=_scan(),
        evidence=_evidence(),
    )
    draft = record_verification_step(draft=draft, record=_verification(kind="lint"))
    assert not draft_is_ready(draft)
    with pytest.raises(InputValidationError):
        finalize_draft(
            draft=draft,
            run_id="vrp_test",
            issue=IssueInput(body="negative quantity"),
            scan=_scan(),
            preferred_hypothesis_id="H1",
            risks=(),
            assumptions=(),
            open_questions=(),
        )


def test_duplicate_hypothesis_and_verification_ids_are_rejected() -> None:
    draft = record_hypothesis(
        draft=PlanningDraft(),
        record=_hypothesis(),
        scan=_scan(),
        evidence=_evidence(),
    )
    with pytest.raises(InputValidationError):
        record_hypothesis(
            draft=draft,
            record=_hypothesis(),
            scan=_scan(),
            evidence=_evidence(),
        )
    draft = record_planned_change(
        draft=draft,
        record=_change(),
        scan=_scan(),
        evidence=_evidence(),
    )
    draft = record_verification_step(draft=draft, record=_verification())
    with pytest.raises(InputValidationError):
        record_verification_step(draft=draft, record=_verification())
