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


def test_search_rejects_unrelated_file_fields() -> None:
    with pytest.raises(ValidationError):
        ModelPlanningDecision(
            action="search_code",
            action_reason="Find code",
            query="orders",
            file_path="app/orders.py",
        )


def test_finish_plan_rejects_questions() -> None:
    valid_plan = {
        "hypotheses": [
            {
                "hypothesis_id": "H1",
                "summary": "Unchecked value",
                "mechanism": "Input reaches calculation",
                "confidence": 0.5,
                "supporting_evidence": [{"evidence_id": "E1", "reason": "match"}],
                "contradicting_evidence": [],
                "unknowns": [],
            }
        ],
        "preferred_hypothesis_id": "H1",
        "planned_changes": [
            {
                "file_path": "app/orders.py",
                "change_type": "modify",
                "intent": "Validate input",
                "rationale": "Evidence supports it",
                "supporting_evidence": [{"evidence_id": "E1", "reason": "match"}],
                "estimated_scope": "small",
            }
        ],
        "verification_steps": [
            {
                "step_id": "V1",
                "kind": "regression_test",
                "description": "Add a test",
                "required": True,
                "expected_signal": "Test passes after repair",
            }
        ],
        "risks": [],
        "assumptions": [],
        "open_questions": [],
    }
    with pytest.raises(ValidationError):
        ModelPlanningDecision.model_validate(
            {
                "action": "finish_plan",
                "action_reason": "Finish",
                "plan": valid_plan,
                "questions": ["Unexpected"],
            }
        )
