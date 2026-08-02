from __future__ import annotations

from verirepo.repair.contracts import (
    IssueInput,
    PlanningOutcome,
    RepairPlan,
    RepairPlanningResult,
    RepairRunRecord,
)
from verirepo.reporting.planning import render_repair_plan_report
from verirepo.reporting.planning_json import render_repair_plan_json


def _result() -> RepairPlanningResult:
    plan = RepairPlan(
        run_id="vrp_test",
        repo_url="https://github.com/example/demo",
        commit_sha="a" * 40,
        issue=IssueInput(body="# injected heading\nnormal text"),
        hypotheses=(),
        preferred_hypothesis_id=None,
        planned_changes=(),
        verification_steps=(),
        risks=("Untrusted `risk`\n## heading",),
        assumptions=(),
        open_questions=(),
        outcome=PlanningOutcome.INSUFFICIENT_EVIDENCE,
    )
    run = RepairRunRecord(
        run_id="vrp_test",
        created_at_utc="2026-08-01T00:00:00+00:00",
        completed_at_utc="2026-08-01T00:00:01+00:00",
        repo_url=plan.repo_url,
        commit_sha=plan.commit_sha,
        model_provider="fake",
        model_name="model`name",
        runtime_mode="validated_json_fallback",
        planning_outcome=plan.outcome,
        step_count=0,
        evidence_count=0,
        warnings=(),
    )
    return RepairPlanningResult(plan=plan, run=run, trace=())


def test_markdown_quotes_issue_and_flattens_list_values() -> None:
    report = render_repair_plan_report(_result())
    assert "> # injected heading" in report
    assert "- Untrusted `risk` ## heading" in report
    assert "model`name" in report


def test_json_output_is_stable_and_contains_outcome() -> None:
    payload = render_repair_plan_json(_result())
    assert '"planning_outcome": "insufficient_evidence"' in payload
    assert payload.endswith("\n")
