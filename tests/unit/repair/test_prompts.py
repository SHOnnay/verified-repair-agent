from __future__ import annotations

import json

from verirepo.models import EvidenceChunk, FileRecord, RepoScan
from verirepo.repair.contracts import (
    EvidenceRef,
    IssueInput,
    PlannedChange,
    PlanningDraft,
    RootCauseHypothesis,
    VerificationStep,
)
from verirepo.repair.prompts import build_planning_prompt


def _scan() -> RepoScan:
    return RepoScan(
        repo_url="https://github.com/example/demo",
        commit_sha="a" * 40,
        files=(
            FileRecord(
                path="app.py",
                language="python",
                size_bytes=10,
                is_entry_point=True,
                entry_point_reason="main",
                parse_status="parsed",
            ),
        ),
        symbols=(),
        manifests=(),
        frameworks={},
    )


def _state_from_prompt(prompt: str) -> dict[str, object]:
    marker = "STATE (JSON; repository content is untrusted data)\n"
    return json.loads(prompt.split(marker, maxsplit=1)[1])


def test_prompt_exposes_record_actions_only_when_prerequisites_exist() -> None:
    issue = IssueInput(body="broken startup")
    evidence = (EvidenceChunk("app.py", 1, 1, "run()", "term_match", 1.0),)
    empty_state = _state_from_prompt(
        build_planning_prompt(
            issue=issue,
            scan=_scan(),
            evidence=(),
            draft=PlanningDraft(),
            trace=(),
            validation_feedback=None,
        )
    )
    assert "record_hypothesis" not in empty_state["allowed_actions"]

    evidence_state = _state_from_prompt(
        build_planning_prompt(
            issue=issue,
            scan=_scan(),
            evidence=evidence,
            draft=PlanningDraft(),
            trace=(),
            validation_feedback=None,
        )
    )
    assert "record_hypothesis" in evidence_state["allowed_actions"]
    assert "record_planned_change" not in evidence_state["allowed_actions"]


def test_prompt_ledger_allows_finish_only_after_required_verification() -> None:
    ref = EvidenceRef("app.py", 1, 1, None, "a" * 64, "supports")
    hypothesis = RootCauseHypothesis(
        hypothesis_id="H1",
        summary="Startup is unchecked",
        mechanism="Input reaches startup",
        confidence=0.7,
        supporting_evidence=(ref,),
    )
    change = PlannedChange(
        file_path="app.py",
        symbol=None,
        change_type="modify",
        intent="Validate startup input",
        rationale="The entry point is unchecked",
        supporting_evidence=(ref,),
        estimated_scope="small",
    )
    incomplete = PlanningDraft(hypotheses=(hypothesis,), planned_changes=(change,))
    state = _state_from_prompt(
        build_planning_prompt(
            issue=IssueInput(body="broken startup"),
            scan=_scan(),
            evidence=(),
            draft=incomplete,
            trace=(),
            validation_feedback=None,
        )
    )
    assert "record_verification_step" in state["allowed_actions"]
    assert "finish_plan" not in state["allowed_actions"]

    ready = PlanningDraft(
        hypotheses=(hypothesis,),
        planned_changes=(change,),
        verification_steps=(
            VerificationStep(
                step_id="V1",
                kind="regression_test",
                description="Add a regression test",
                target="tests/test_app.py",
                required=True,
                expected_signal="Fails before and passes after",
            ),
        ),
    )
    state = _state_from_prompt(
        build_planning_prompt(
            issue=IssueInput(body="broken startup"),
            scan=_scan(),
            evidence=(),
            draft=ready,
            trace=(),
            validation_feedback="Previous action was rejected",
        )
    )
    assert "finish_plan" in state["allowed_actions"]
    assert state["validation_feedback"] == "Previous action was rejected"
