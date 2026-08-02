from __future__ import annotations

import pytest
from pydantic import ValidationError

from verirepo.repair.schemas import ModelPlanningDecision


def test_search_requires_query() -> None:
    with pytest.raises(ValidationError):
        ModelPlanningDecision(action="search_code", action_reason="Find code")


def test_read_rejects_parent_path() -> None:
    with pytest.raises(ValidationError):
        ModelPlanningDecision(
            action="read_file",
            action_reason="Read evidence",
            file_path="../secret",
            line_start=1,
            line_end=2,
        )


def test_human_input_requires_question() -> None:
    with pytest.raises(ValidationError):
        ModelPlanningDecision(
            action="request_human_input",
            action_reason="Need details",
            message="Please clarify",
        )


def test_search_rejects_unrelated_record_fields() -> None:
    with pytest.raises(ValidationError):
        ModelPlanningDecision.model_validate(
            {
                "action": "search_code",
                "action_reason": "Find code",
                "query": "orders",
                "hypothesis": {
                    "hypothesis_id": "H1",
                    "summary": "Bad value",
                    "mechanism": "Bad value reaches calculation",
                    "confidence": 0.5,
                    "supporting_evidence_ids": ["E1"],
                },
            }
        )


def test_record_hypothesis_requires_payload() -> None:
    with pytest.raises(ValidationError):
        ModelPlanningDecision(
            action="record_hypothesis",
            action_reason="Record the likely cause",
        )


def test_hypothesis_rejects_duplicate_or_malformed_evidence_ids() -> None:
    base = {
        "action": "record_hypothesis",
        "action_reason": "Record cause",
        "hypothesis": {
            "hypothesis_id": "H1",
            "summary": "Unchecked value",
            "mechanism": "Value reaches calculation",
            "confidence": 0.5,
            "supporting_evidence_ids": ["E1", "E1"],
        },
    }
    with pytest.raises(ValidationError):
        ModelPlanningDecision.model_validate(base)
    base["hypothesis"]["supporting_evidence_ids"] = ["X1"]
    with pytest.raises(ValidationError):
        ModelPlanningDecision.model_validate(base)


def test_finish_plan_is_small_and_rejects_record_payloads() -> None:
    decision = ModelPlanningDecision(
        action="finish_plan",
        action_reason="Ledger is complete",
        preferred_hypothesis_id="H1",
        risks=["External behavior remains unexecuted"],
    )
    assert decision.preferred_hypothesis_id == "H1"
    with pytest.raises(ValidationError):
        ModelPlanningDecision.model_validate(
            {
                "action": "finish_plan",
                "action_reason": "Ledger is complete",
                "verification_step": {
                    "step_id": "V1",
                    "kind": "regression_test",
                    "description": "Add test",
                    "required": True,
                    "expected_signal": "Test passes",
                },
            }
        )


def test_planned_change_rejects_parent_path() -> None:
    with pytest.raises(ValidationError):
        ModelPlanningDecision.model_validate(
            {
                "action": "record_planned_change",
                "action_reason": "Record change",
                "planned_change": {
                    "file_path": "../app.py",
                    "change_type": "modify",
                    "intent": "Validate input",
                    "rationale": "Evidence supports it",
                    "supporting_evidence_ids": ["E1"],
                    "estimated_scope": "small",
                },
            }
        )


def test_planning_schema_no_longer_contains_monolithic_plan_payload() -> None:
    schema = ModelPlanningDecision.model_json_schema()
    assert "plan" not in schema["properties"]
    assert "ModelRepairPlan" not in schema.get("$defs", {})
    assert {
        "hypothesis",
        "planned_change",
        "verification_step",
    }.issubset(schema["properties"])


def test_evidence_identifier_zero_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ModelPlanningDecision.model_validate(
            {
                "action": "record_hypothesis",
                "action_reason": "Record cause",
                "hypothesis": {
                    "hypothesis_id": "H1",
                    "summary": "Unchecked value",
                    "mechanism": "Value reaches calculation",
                    "confidence": 0.5,
                    "supporting_evidence_ids": ["E0"],
                },
            }
        )
