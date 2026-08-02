from __future__ import annotations

import pytest

from verirepo.errors import CitationValidationError, InputValidationError
from verirepo.models import EvidenceChunk, FileRecord, RepoScan, SymbolRecord
from verirepo.repair.contracts import IssueInput, PlanningOutcome
from verirepo.repair.schemas import ModelRepairPlan
from verirepo.repair.validation import validate_model_plan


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


def _model_plan(evidence_id: str = "E1", file_path: str = "app/orders.py") -> ModelRepairPlan:
    return ModelRepairPlan.model_validate(
        {
            "hypotheses": [
                {
                    "hypothesis_id": "H1",
                    "summary": "Quantity is not validated",
                    "mechanism": "Negative values reach total calculation",
                    "confidence": 0.8,
                    "supporting_evidence": [
                        {"evidence_id": evidence_id, "reason": "No lower-bound check"}
                    ],
                    "contradicting_evidence": [],
                    "unknowns": ["Runtime request schema is not executed in this milestone"],
                }
            ],
            "preferred_hypothesis_id": "H1",
            "planned_changes": [
                {
                    "file_path": file_path,
                    "symbol": "create_order",
                    "change_type": "modify",
                    "intent": "Reject negative quantities before calculation",
                    "rationale": "The cited function accepts the value unchecked",
                    "supporting_evidence": [
                        {"evidence_id": evidence_id, "reason": "Unchecked input path"}
                    ],
                    "estimated_scope": "small",
                }
            ],
            "verification_steps": [
                {
                    "step_id": "V1",
                    "kind": "regression_test",
                    "description": "Add a negative-quantity test",
                    "target": "tests/test_orders.py",
                    "required": True,
                    "expected_signal": "Fails before the fix and passes after it",
                }
            ],
            "risks": [],
            "assumptions": [],
            "open_questions": [],
        }
    )


def test_validate_model_plan_resolves_and_hashes_evidence() -> None:
    evidence = (
        EvidenceChunk(
            file_path="app/orders.py",
            line_start=1,
            line_end=3,
            content="def create_order(quantity):\n    return quantity * 10\n",
            match_reason="term_match",
            score=1.0,
        ),
    )
    plan = validate_model_plan(
        model_plan=_model_plan(),
        run_id="vrp_test",
        issue=IssueInput(body="negative quantity"),
        scan=_scan(),
        evidence=evidence,
    )
    assert plan.outcome is PlanningOutcome.PLAN_READY
    assert len(plan.hypotheses[0].supporting_evidence[0].excerpt_hash) == 64


def test_validate_model_plan_rejects_unknown_evidence_id() -> None:
    with pytest.raises(CitationValidationError):
        validate_model_plan(
            model_plan=_model_plan(evidence_id="E2"),
            run_id="vrp_test",
            issue=IssueInput(body="negative quantity"),
            scan=_scan(),
            evidence=(),
        )


def test_validate_model_plan_rejects_unknown_planned_file() -> None:
    evidence = (
        EvidenceChunk(
            file_path="app/orders.py",
            line_start=1,
            line_end=2,
            content="def create_order(quantity):\n    return quantity\n",
            match_reason="term_match",
            score=1.0,
        ),
    )
    with pytest.raises(InputValidationError):
        validate_model_plan(
            model_plan=_model_plan(file_path="app/missing.py"),
            run_id="vrp_test",
            issue=IssueInput(body="negative quantity"),
            scan=_scan(),
            evidence=evidence,
        )


def test_validate_model_plan_requires_reproduction_or_regression_test() -> None:
    data = _model_plan().model_dump()
    data["verification_steps"] = [
        {
            "step_id": "V1",
            "kind": "lint",
            "description": "Run lint",
            "required": True,
            "expected_signal": "No lint errors",
        }
    ]
    evidence = (
        EvidenceChunk(
            file_path="app/orders.py",
            line_start=1,
            line_end=2,
            content="def create_order(quantity):\n    return quantity\n",
            match_reason="term_match",
            score=1.0,
        ),
    )
    with pytest.raises(InputValidationError):
        validate_model_plan(
            model_plan=ModelRepairPlan.model_validate(data),
            run_id="vrp_test",
            issue=IssueInput(body="negative quantity"),
            scan=_scan(),
            evidence=evidence,
        )


def test_validate_model_plan_rejects_duplicate_hypothesis_ids() -> None:
    data = _model_plan().model_dump()
    data["hypotheses"].append(dict(data["hypotheses"][0]))
    evidence = (
        EvidenceChunk(
            file_path="app/orders.py",
            line_start=1,
            line_end=2,
            content="def create_order(quantity):\n    return quantity\n",
            match_reason="term_match",
            score=1.0,
        ),
    )
    with pytest.raises(InputValidationError):
        validate_model_plan(
            model_plan=ModelRepairPlan.model_validate(data),
            run_id="vrp_test",
            issue=IssueInput(body="negative quantity"),
            scan=_scan(),
            evidence=evidence,
        )
