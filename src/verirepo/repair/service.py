"""Bounded read-only agent loop for evidence-backed repair planning."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Protocol
from uuid import uuid4

from verirepo.errors import CitationValidationError, InputValidationError, ProviderError
from verirepo.repair.contracts import (
    IssueInput,
    PlanningOutcome,
    PlanningTraceStep,
    RepairPlan,
    RepairPlanningResult,
    RepairRunRecord,
)
from verirepo.repair.prompts import build_planning_prompt
from verirepo.repair.validation import validate_model_plan

if TYPE_CHECKING:
    from collections.abc import Iterable

    from verirepo.config import Settings
    from verirepo.index import RepositoryIndex
    from verirepo.models import EvidenceChunk, RepoScan
    from verirepo.repair.schemas import ModelPlanningDecision

_MAX_PLAN_VALIDATION_FAILURES = 2


class PlanningDecisionDriver(Protocol):
    """Minimal provider boundary used by the planning harness."""

    @property
    def provider_name(self) -> str: ...

    @property
    def model_name(self) -> str: ...

    @property
    def runtime_mode(self) -> str: ...

    def decide(self, prompt: str) -> ModelPlanningDecision: ...


class RepairPlanningAgent:
    """Gather repository evidence and produce an analysis-only repair plan."""

    def __init__(self, *, driver: PlanningDecisionDriver, settings: Settings) -> None:
        self._driver = driver
        self._settings = settings

    def run(
        self,
        *,
        issue: IssueInput,
        scan: RepoScan,
        index: RepositoryIndex,
        warnings: tuple[str, ...] = (),
    ) -> RepairPlanningResult:
        created = datetime.now(UTC)
        run_id = f"vrp_{uuid4().hex}"
        evidence: tuple[EvidenceChunk, ...] = ()
        trace: tuple[PlanningTraceStep, ...] = ()
        successful_calls: Counter[str] = Counter()
        validation_feedback: str | None = None
        validation_failures = 0

        for step_number in range(1, self._settings.planning_max_steps + 1):
            visible, prompt = self._fit_prompt(
                issue=issue,
                scan=scan,
                evidence=evidence,
                trace=trace,
                validation_feedback=validation_feedback,
            )
            try:
                decision = self._driver.decide(prompt)
            except ProviderError as exc:
                return self._terminal_result(
                    run_id=run_id,
                    created=created,
                    scan=scan,
                    issue=issue,
                    trace=trace,
                    evidence=evidence,
                    outcome=PlanningOutcome.PROVIDER_FAILURE,
                    message=f"The configured model provider failed: {str(exc)[:800]}",
                    warnings=warnings,
                )
            arguments = _decision_arguments(decision)
            if decision.action == "finish_plan":
                if decision.plan is None:
                    msg = "finish_plan decision is missing plan data"
                    raise InputValidationError(msg)
                try:
                    plan = validate_model_plan(
                        model_plan=decision.plan,
                        run_id=run_id,
                        issue=issue,
                        scan=scan,
                        evidence=visible,
                    )
                except (CitationValidationError, InputValidationError) as exc:
                    validation_failures += 1
                    validation_feedback = f"Plan validation failed: {str(exc)[:1_000]}"
                    trace = (
                        *trace,
                        _trace_step(step_number, decision, arguments, validation_feedback),
                    )
                    if validation_failures >= _MAX_PLAN_VALIDATION_FAILURES:
                        return self._terminal_result(
                            run_id=run_id,
                            created=created,
                            scan=scan,
                            issue=issue,
                            trace=trace,
                            evidence=visible,
                            outcome=PlanningOutcome.INSUFFICIENT_EVIDENCE,
                            message=(
                                "The agent could not produce a repair plan that passed "
                                "deterministic evidence and invariant validation."
                            ),
                            warnings=warnings,
                        )
                    continue
                trace = (
                    *trace,
                    _trace_step(
                        step_number,
                        decision,
                        arguments,
                        f"Accepted plan with {len(plan.hypotheses)} hypothesis/hypotheses, "
                        f"{len(plan.planned_changes)} planned change(s), and "
                        f"{len(plan.verification_steps)} verification step(s).",
                    ),
                )
                return self._result(
                    plan=plan,
                    created=created,
                    trace=trace,
                    evidence=visible,
                    warnings=warnings,
                )
            if decision.action == "request_human_input":
                message = decision.message or "Additional issue details are required."
                questions = tuple(decision.questions)
                if questions:
                    message = message + " Questions: " + " | ".join(questions)
                return self._terminal_result(
                    run_id=run_id,
                    created=created,
                    scan=scan,
                    issue=issue,
                    trace=(*trace, _trace_step(step_number, decision, arguments, message)),
                    evidence=visible,
                    outcome=PlanningOutcome.NEEDS_HUMAN_INPUT,
                    message=message,
                    warnings=warnings,
                )
            if decision.action == "stop_insufficient_evidence":
                message = decision.message or "Static repository evidence is insufficient."
                return self._terminal_result(
                    run_id=run_id,
                    created=created,
                    scan=scan,
                    issue=issue,
                    trace=(*trace, _trace_step(step_number, decision, arguments, message)),
                    evidence=visible,
                    outcome=PlanningOutcome.INSUFFICIENT_EVIDENCE,
                    message=message,
                    warnings=warnings,
                )

            fingerprint = _fingerprint(decision)
            if successful_calls[fingerprint] > 0:
                summary = "Blocked an identical successful tool call to prevent loops."
                validation_feedback = summary
                trace = (*trace, _trace_step(step_number, decision, arguments, summary))
                continue
            try:
                chunks = self._execute_tool(decision=decision, index=index)
                bounded = _bound_chunks(
                    chunks,
                    max_chars=self._settings.agent_max_tool_result_chars,
                    max_count=self._settings.planning_max_evidence,
                )
                evidence = _merge_evidence(
                    evidence,
                    bounded,
                    max_count=self._settings.planning_max_evidence,
                )
                successful_calls[fingerprint] += 1
                validation_feedback = None
                summary = _tool_result_summary(bounded)
            except InputValidationError as exc:
                summary = f"Tool input rejected: {str(exc)[:800]}"
                validation_feedback = summary
            trace = (*trace, _trace_step(step_number, decision, arguments, summary))

        return self._terminal_result(
            run_id=run_id,
            created=created,
            scan=scan,
            issue=issue,
            trace=trace,
            evidence=evidence,
            outcome=PlanningOutcome.INSUFFICIENT_EVIDENCE,
            message=(
                "The planning action budget was exhausted before a validated plan was produced."
            ),
            warnings=warnings,
        )

    def _execute_tool(
        self,
        *,
        decision: ModelPlanningDecision,
        index: RepositoryIndex,
    ) -> tuple[EvidenceChunk, ...]:
        limit = min(decision.limit or 5, 10)
        if decision.action == "inspect_structure":
            return index.architecture_evidence(limit=limit)
        if decision.action == "search_code":
            return index.rank(_require_query(decision), limit=limit)
        if decision.action == "find_symbol":
            return index.find_symbol(_require_query(decision), limit=limit)
        if decision.action == "search_tests":
            query = _require_query(decision)
            return index.rank(f"tests test pytest {query}", limit=limit)
        if decision.action == "read_file":
            file_path, line_start, line_end = _require_read_args(decision)
            return (
                index.read_file(
                    file_path,
                    line_start=line_start,
                    line_end=line_end,
                    max_lines=self._settings.agent_max_read_lines,
                ),
            )
        msg = f"Unregistered planning action: {decision.action}"
        raise InputValidationError(msg)

    def _fit_prompt(
        self,
        *,
        issue: IssueInput,
        scan: RepoScan,
        evidence: tuple[EvidenceChunk, ...],
        trace: tuple[PlanningTraceStep, ...],
        validation_feedback: str | None,
    ) -> tuple[tuple[EvidenceChunk, ...], str]:
        visible = evidence
        prompt = build_planning_prompt(
            issue=issue,
            scan=scan,
            evidence=visible,
            trace=trace,
            validation_feedback=validation_feedback,
        )
        while visible and len(prompt) > self._settings.agent_max_context_chars:
            visible = visible[1:]
            prompt = build_planning_prompt(
                issue=issue,
                scan=scan,
                evidence=visible,
                trace=trace,
                validation_feedback=validation_feedback,
            )
        if len(prompt) > self._settings.agent_max_context_chars:
            msg = "Planning state exceeds the configured context budget."
            raise InputValidationError(msg)
        return visible, prompt

    def _result(
        self,
        *,
        plan: RepairPlan,
        created: datetime,
        trace: tuple[PlanningTraceStep, ...],
        evidence: tuple[EvidenceChunk, ...],
        warnings: tuple[str, ...],
    ) -> RepairPlanningResult:
        completed = datetime.now(UTC)
        run = RepairRunRecord(
            run_id=plan.run_id,
            created_at_utc=created.isoformat(),
            completed_at_utc=completed.isoformat(),
            repo_url=plan.repo_url,
            commit_sha=plan.commit_sha,
            model_provider=self._driver.provider_name,
            model_name=self._driver.model_name,
            runtime_mode=getattr(self._driver, "runtime_mode", "structured_backend"),
            planning_outcome=plan.outcome,
            step_count=len(trace),
            evidence_count=len(evidence),
            warnings=warnings,
        )
        return RepairPlanningResult(plan=plan, run=run, trace=trace)

    def _terminal_result(
        self,
        *,
        run_id: str,
        created: datetime,
        scan: RepoScan,
        issue: IssueInput,
        trace: tuple[PlanningTraceStep, ...],
        evidence: tuple[EvidenceChunk, ...],
        outcome: PlanningOutcome,
        message: str,
        warnings: tuple[str, ...],
    ) -> RepairPlanningResult:
        plan = RepairPlan(
            run_id=run_id,
            repo_url=scan.repo_url,
            commit_sha=scan.commit_sha,
            issue=issue,
            hypotheses=(),
            preferred_hypothesis_id=None,
            planned_changes=(),
            verification_steps=(),
            risks=(message,),
            assumptions=(),
            open_questions=(),
            outcome=outcome,
        )
        return self._result(
            plan=plan,
            created=created,
            trace=trace,
            evidence=evidence,
            warnings=warnings,
        )


def _decision_arguments(decision: ModelPlanningDecision) -> tuple[tuple[str, str], ...]:
    values: list[tuple[str, str]] = []
    for name in ("query", "limit", "file_path", "line_start", "line_end"):
        value = getattr(decision, name)
        if value is not None:
            values.append((name, str(value)))
    return tuple(values)


def _trace_step(
    step_number: int,
    decision: ModelPlanningDecision,
    arguments: tuple[tuple[str, str], ...],
    summary: str,
) -> PlanningTraceStep:
    return PlanningTraceStep(
        step_number=step_number,
        action=decision.action,
        action_reason=decision.action_reason,
        arguments=arguments,
        result_summary=summary,
    )


def _fingerprint(decision: ModelPlanningDecision) -> str:
    return "|".join(
        [decision.action, *[f"{name}={value}" for name, value in _decision_arguments(decision)]]
    )


def _require_query(decision: ModelPlanningDecision) -> str:
    if decision.query is None:
        msg = f"{decision.action} requires query"
        raise InputValidationError(msg)
    return decision.query


def _require_read_args(decision: ModelPlanningDecision) -> tuple[str, int, int]:
    if decision.file_path is None or decision.line_start is None or decision.line_end is None:
        msg = "read_file requires file path and line bounds"
        raise InputValidationError(msg)
    return decision.file_path, decision.line_start, decision.line_end


def _merge_evidence(
    existing: tuple[EvidenceChunk, ...],
    additions: Iterable[EvidenceChunk],
    *,
    max_count: int,
) -> tuple[EvidenceChunk, ...]:
    merged = list(existing)
    seen = {(item.file_path, item.line_start, item.line_end) for item in existing}
    for item in additions:
        key = (item.file_path, item.line_start, item.line_end)
        if key not in seen:
            merged.append(item)
            seen.add(key)
        if len(merged) >= max_count:
            break
    return tuple(merged)


def _bound_chunks(
    chunks: tuple[EvidenceChunk, ...],
    *,
    max_chars: int,
    max_count: int,
) -> tuple[EvidenceChunk, ...]:
    kept: list[EvidenceChunk] = []
    used = 0
    for item in chunks:
        if len(kept) >= max_count or used + len(item.content) > max_chars:
            break
        kept.append(item)
        used += len(item.content)
    return tuple(kept)


def _tool_result_summary(chunks: tuple[EvidenceChunk, ...]) -> str:
    if not chunks:
        return "Tool completed but returned no matching evidence."
    locations = ", ".join(
        f"{item.file_path}:{item.line_start}-{item.line_end}" for item in chunks[:8]
    )
    return f"Returned {len(chunks)} evidence chunk(s): {locations}."
