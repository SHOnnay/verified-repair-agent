"""Bounded model-directed tool loop for read-only repository investigation."""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING, Protocol

from verirepo.agent.prompts import build_agent_prompt
from verirepo.errors import CitationValidationError, InputValidationError
from verirepo.models import (
    AgentRunResult,
    AgentTraceStep,
    EvidenceChunk,
    GroundedAnswer,
    RepoScan,
)
from verirepo.reasoning.citations import validate_grounded_response

if TYPE_CHECKING:
    from collections.abc import Iterable

    from verirepo.agent.schemas import ModelAgentDecision
    from verirepo.config import Settings
    from verirepo.index import RepositoryIndex
    from verirepo.reasoning.schemas import ModelGroundedResponse
_MAX_GOAL_CHARS = 4_000
_MAX_CITATION_FAILURES = 2


def _require_final_response(decision: ModelAgentDecision) -> ModelGroundedResponse:
    final = decision.final
    if final is None:
        msg = "finish decision is missing final response data"
        raise InputValidationError(msg)
    return final


class AgentDecisionDriver(Protocol):
    """Minimal decision boundary used by the harness and deterministic tests."""

    def decide(self, prompt: str) -> ModelAgentDecision:
        """Choose one registered action from the current state."""


class RepositoryInvestigationAgent:
    """Let a model choose read-only tools while deterministic code enforces safety."""

    def __init__(
        self,
        *,
        driver: AgentDecisionDriver,
        settings: Settings,
    ) -> None:
        self._driver = driver
        self._settings = settings

    def run(
        self,
        *,
        goal: str,
        scan: RepoScan,
        index: RepositoryIndex,
    ) -> AgentRunResult:
        """Investigate one repository goal within strict step and context budgets."""

        normalized_goal = goal.strip()
        if not normalized_goal:
            msg = "Investigation goal must not be empty."
            raise InputValidationError(msg)
        if len(normalized_goal) > _MAX_GOAL_CHARS:
            msg = "Investigation goal exceeds 4,000 characters."
            raise InputValidationError(msg)

        evidence: tuple[EvidenceChunk, ...] = ()
        trace: tuple[AgentTraceStep, ...] = ()
        successful_calls: Counter[str] = Counter()
        validation_feedback: str | None = None
        citation_failures = 0

        for step_number in range(1, self._settings.agent_max_steps + 1):
            evidence, prompt = self._fit_prompt(
                goal=normalized_goal,
                scan=scan,
                evidence=evidence,
                trace=trace,
                validation_feedback=validation_feedback,
            )
            decision = self._driver.decide(prompt)
            arguments = _decision_arguments(decision)

            if decision.action == "finish":
                final_response = _require_final_response(decision)
                try:
                    answer = validate_grounded_response(
                        response=final_response,
                        evidence=evidence,
                        scan=scan,
                    )
                except CitationValidationError as exc:
                    citation_failures += 1
                    validation_feedback = (
                        f"Final answer failed deterministic citation validation: {str(exc)[:800]}"
                    )
                    trace = (
                        *trace,
                        _trace_step(
                            step_number=step_number,
                            decision=decision,
                            arguments=arguments,
                            result_summary=validation_feedback,
                        ),
                    )
                    if citation_failures >= _MAX_CITATION_FAILURES:
                        return _safe_stop(
                            trace=trace,
                            reason="citation_validation_failed_twice",
                            message=(
                                "The agent could not produce a final answer whose citations "
                                "passed deterministic validation."
                            ),
                        )
                    continue

                trace = (
                    *trace,
                    _trace_step(
                        step_number=step_number,
                        decision=decision,
                        arguments=arguments,
                        result_summary=(
                            f"Finished with grounded={answer.grounded} and "
                            f"{len(answer.citations)} validated citation(s)."
                        ),
                    ),
                )
                return AgentRunResult(
                    answer=answer,
                    trace=trace,
                    completed=True,
                    stop_reason="finished",
                )

            fingerprint = _tool_fingerprint(decision)
            if successful_calls[fingerprint] > 0:
                result_summary = "Blocked an identical successful tool call to prevent loops."
                validation_feedback = result_summary
                trace = (
                    *trace,
                    _trace_step(
                        step_number=step_number,
                        decision=decision,
                        arguments=arguments,
                        result_summary=result_summary,
                    ),
                )
                continue

            try:
                chunks = self._execute_tool(decision=decision, index=index)
                bounded = _bound_chunks(
                    chunks,
                    max_chars=self._settings.agent_max_tool_result_chars,
                )
                evidence = _merge_evidence(evidence, bounded)
                successful_calls[fingerprint] += 1
                validation_feedback = None
                result_summary = _tool_result_summary(bounded)
            except InputValidationError as exc:
                result_summary = f"Tool input rejected: {str(exc)[:800]}"
                validation_feedback = result_summary

            trace = (
                *trace,
                _trace_step(
                    step_number=step_number,
                    decision=decision,
                    arguments=arguments,
                    result_summary=result_summary,
                ),
            )

        return _safe_stop(
            trace=trace,
            reason="step_budget_exhausted",
            message=(
                "The investigation reached its bounded tool-call limit before producing "
                "a validated answer."
            ),
        )

    def _execute_tool(
        self,
        *,
        decision: ModelAgentDecision,
        index: RepositoryIndex,
    ) -> tuple[EvidenceChunk, ...]:
        limit = decision.limit or 5
        if decision.action == "inspect_structure":
            return index.architecture_evidence(limit=min(limit, 10))
        if decision.action == "search_code":
            query = _require_query(decision)
            return index.rank(query, limit=min(limit, 10))
        if decision.action == "find_symbol":
            query = _require_query(decision)
            return index.find_symbol(query, limit=min(limit, 10))
        if decision.action == "read_file":
            file_path, line_start, line_end = _require_read_file_arguments(decision)
            chunk = index.read_file(
                file_path,
                line_start=line_start,
                line_end=line_end,
                max_lines=self._settings.agent_max_read_lines,
            )
            return (chunk,)
        msg = f"Unregistered agent action: {decision.action}"
        raise InputValidationError(msg)

    def _fit_prompt(
        self,
        *,
        goal: str,
        scan: RepoScan,
        evidence: tuple[EvidenceChunk, ...],
        trace: tuple[AgentTraceStep, ...],
        validation_feedback: str | None,
    ) -> tuple[tuple[EvidenceChunk, ...], str]:
        visible = evidence
        prompt = build_agent_prompt(
            goal=goal,
            scan=scan,
            evidence=visible,
            trace=trace,
            validation_feedback=validation_feedback,
        )
        while visible and len(prompt) > self._settings.agent_max_context_chars:
            visible = visible[1:]
            prompt = build_agent_prompt(
                goal=goal,
                scan=scan,
                evidence=visible,
                trace=trace,
                validation_feedback=validation_feedback,
            )
        if len(prompt) > self._settings.agent_max_context_chars:
            msg = (
                "Agent state exceeds the configured context budget before repository "
                "evidence can be included."
            )
            raise InputValidationError(msg)
        return visible, prompt


def _decision_arguments(decision: ModelAgentDecision) -> tuple[tuple[str, str], ...]:
    values: list[tuple[str, str]] = []
    for name in ("query", "limit", "file_path", "line_start", "line_end"):
        value = getattr(decision, name)
        if value is not None:
            values.append((name, str(value)))
    return tuple(values)


def _require_query(decision: ModelAgentDecision) -> str:
    query = decision.query
    if query is None:
        msg = f"{decision.action} decision is missing a query"
        raise InputValidationError(msg)
    return query


def _require_read_file_arguments(decision: ModelAgentDecision) -> tuple[str, int, int]:
    file_path = decision.file_path
    line_start = decision.line_start
    line_end = decision.line_end
    if file_path is None or line_start is None or line_end is None:
        msg = "read_file decision is missing file path or line bounds"
        raise InputValidationError(msg)
    return file_path, line_start, line_end


def _trace_step(
    *,
    step_number: int,
    decision: ModelAgentDecision,
    arguments: tuple[tuple[str, str], ...],
    result_summary: str,
) -> AgentTraceStep:
    return AgentTraceStep(
        step_number=step_number,
        action=decision.action,
        action_reason=decision.action_reason,
        arguments=arguments,
        result_summary=result_summary,
    )


def _tool_fingerprint(decision: ModelAgentDecision) -> str:
    return "|".join(
        [decision.action, *[f"{name}={value}" for name, value in _decision_arguments(decision)]]
    )


def _merge_evidence(
    existing: tuple[EvidenceChunk, ...],
    additions: Iterable[EvidenceChunk],
) -> tuple[EvidenceChunk, ...]:
    merged = list(existing)
    seen = {(chunk.file_path, chunk.line_start, chunk.line_end) for chunk in existing}
    for chunk in additions:
        key = (chunk.file_path, chunk.line_start, chunk.line_end)
        if key not in seen:
            merged.append(chunk)
            seen.add(key)
    return tuple(merged)


def _bound_chunks(
    chunks: tuple[EvidenceChunk, ...],
    *,
    max_chars: int,
) -> tuple[EvidenceChunk, ...]:
    """Keep complete line-addressable chunks within a per-tool output budget."""

    kept: list[EvidenceChunk] = []
    used = 0
    for chunk in chunks:
        size = len(chunk.content)
        if size > max_chars and not kept:
            clipped = _clip_chunk(chunk, max_chars=max_chars)
            if clipped.content:
                kept.append(clipped)
            break
        if used + size > max_chars:
            break
        kept.append(chunk)
        used += size
    return tuple(kept)


def _clip_chunk(chunk: EvidenceChunk, *, max_chars: int) -> EvidenceChunk:
    lines = chunk.content.splitlines()
    selected: list[str] = []
    used = 0
    for line in lines:
        additional = len(line) + (1 if selected else 0)
        if selected and used + additional > max_chars:
            break
        if not selected and len(line) > max_chars:
            selected.append(line[:max_chars])
            used = max_chars
            break
        selected.append(line)
        used += additional
    if not selected:
        return EvidenceChunk(
            file_path=chunk.file_path,
            line_start=chunk.line_start,
            line_end=chunk.line_start,
            content="",
            match_reason=chunk.match_reason,
            score=chunk.score,
        )
    return EvidenceChunk(
        file_path=chunk.file_path,
        line_start=chunk.line_start,
        line_end=chunk.line_start + len(selected) - 1,
        content="\n".join(selected),
        match_reason=chunk.match_reason,
        score=chunk.score,
    )


def _tool_result_summary(chunks: tuple[EvidenceChunk, ...]) -> str:
    if not chunks:
        return "Tool completed but returned no matching evidence."
    locations = ", ".join(
        f"{chunk.file_path}:{chunk.line_start}-{chunk.line_end}" for chunk in chunks[:8]
    )
    omitted = max(0, len(chunks) - 8)
    suffix = f"; {omitted} more omitted from trace" if omitted else ""
    return f"Returned {len(chunks)} evidence chunk(s): {locations}{suffix}."


def _safe_stop(
    *,
    trace: tuple[AgentTraceStep, ...],
    reason: str,
    message: str,
) -> AgentRunResult:
    return AgentRunResult(
        answer=GroundedAnswer(
            answer_text=message,
            citations=(),
            grounded=False,
            refusal_reason=reason,
        ),
        trace=trace,
        completed=False,
        stop_reason=reason,
    )
