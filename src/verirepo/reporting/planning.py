"""Markdown rendering for evidence-backed repair planning results."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from verirepo.repair.contracts import (
        EvidenceRef,
        PlannedChange,
        RepairPlan,
        RepairPlanningResult,
        RootCauseHypothesis,
        VerificationStep,
    )

_BIDI_CONTROLS = {
    "\u202a",
    "\u202b",
    "\u202c",
    "\u202d",
    "\u202e",
    "\u2066",
    "\u2067",
    "\u2068",
    "\u2069",
}
_CONTROL_CHAR_FLOOR = 32
_DELETE_CHAR_CODEPOINT = 127


def _safe(value: str) -> str:
    return "".join(
        character
        for character in value
        if character not in _BIDI_CONTROLS
        and (ord(character) >= _CONTROL_CHAR_FLOOR or character in {"\n", "\t"})
        and ord(character) != _DELETE_CHAR_CODEPOINT
    )


def _inline(value: str) -> str:
    return " ".join(_safe(value).split())


def _code(value: str) -> str:
    text = _inline(value)
    longest = max((len(match.group(0)) for match in re.finditer(r"`+", text)), default=0)
    delimiter = "`" * max(1, longest + 1)
    padding = " " if "`" in text or text.startswith(" ") or text.endswith(" ") else ""
    return f"{delimiter}{padding}{text}{padding}{delimiter}"


def _quote_block(value: str) -> list[str]:
    safe = _safe(value)
    return [f"> {line}" if line else ">" for line in safe.splitlines()] or [">"]


def _evidence_line(item: EvidenceRef) -> str:
    symbol = f" ({_code(item.symbol)})" if item.symbol else ""
    location = _code(f"{item.file_path}:{item.line_start}-{item.line_end}")
    return f"- {location}{symbol} — {_inline(item.reason)}; SHA-256 {_code(item.excerpt_hash)}"


def _list_section(title: str, values: tuple[str, ...]) -> list[str]:
    lines = [f"## {title}", ""]
    if values:
        lines.extend(f"- {_inline(value)}" for value in values)
    else:
        lines.append("- None recorded.")
    lines.append("")
    return lines


def _render_hypothesis(item: RootCauseHypothesis, preferred_id: str | None) -> list[str]:
    preferred = " — preferred" if item.hypothesis_id == preferred_id else ""
    lines = [
        f"### {_inline(item.hypothesis_id)}{preferred}: {_inline(item.summary)}",
        "",
        f"- Confidence: {item.confidence:.2f}",
        f"- Mechanism: {_inline(item.mechanism)}",
        "- Supporting evidence:",
    ]
    lines.extend(_evidence_line(evidence) for evidence in item.supporting_evidence)
    lines.append("- Contradicting evidence:")
    if item.contradicting_evidence:
        lines.extend(_evidence_line(evidence) for evidence in item.contradicting_evidence)
    else:
        lines.append("  - None found in the bounded evidence set.")
    lines.append("- Unknowns:")
    if item.unknowns:
        lines.extend(f"  - {_inline(value)}" for value in item.unknowns)
    else:
        lines.append("  - None recorded.")
    lines.append("")
    return lines


def _render_hypotheses(plan: RepairPlan) -> list[str]:
    if not plan.hypotheses:
        return []
    lines = ["## Root-cause hypotheses", ""]
    for hypothesis in plan.hypotheses:
        lines.extend(_render_hypothesis(hypothesis, plan.preferred_hypothesis_id))
    return lines


def _render_change(item: PlannedChange) -> list[str]:
    symbol = f" / {_code(item.symbol)}" if item.symbol else ""
    lines = [
        f"### {_code(item.file_path)}{symbol}",
        "",
        f"- Change type: {_code(item.change_type)}",
        f"- Scope: {_code(item.estimated_scope)}",
        f"- Intent: {_inline(item.intent)}",
        f"- Rationale: {_inline(item.rationale)}",
        "- Evidence:",
    ]
    lines.extend(_evidence_line(evidence) for evidence in item.supporting_evidence)
    lines.append("")
    return lines


def _render_changes(plan: RepairPlan) -> list[str]:
    lines = ["## Minimal repair plan", ""]
    if not plan.planned_changes:
        lines.extend(["No repair change was accepted for this outcome.", ""])
        return lines
    for change in plan.planned_changes:
        lines.extend(_render_change(change))
    return lines


def _render_verification_step(item: VerificationStep) -> str:
    required = "required" if item.required else "optional"
    target = f"; target: {_code(item.target)}" if item.target else ""
    return (
        f"- **{_inline(item.step_id)}** {_code(item.kind)} ({required}{target}): "
        f"{_inline(item.description)} Expected: {_inline(item.expected_signal)}"
    )


def _render_verification(plan: RepairPlan) -> list[str]:
    lines = ["## Verification plan", ""]
    if plan.verification_steps:
        lines.extend(_render_verification_step(step) for step in plan.verification_steps)
    else:
        lines.append("- No verification plan was accepted for this outcome.")
    lines.append("")
    return lines


def _render_trace(result: RepairPlanningResult) -> list[str]:
    lines = ["## Operational trace", ""]
    if not result.trace:
        lines.append("- No model-selected tool action was recorded.")
        lines.append("")
        return lines
    for step in result.trace:
        arguments = (
            ", ".join(f"{_inline(name)}={_code(value)}" for name, value in step.arguments) or "none"
        )
        lines.append(
            f"- Step {step.step_number}: {_code(step.action)}; args: {arguments}; "
            f"result: {_inline(step.result_summary)}"
        )
    lines.append("")
    return lines


def render_repair_plan_report(result: RepairPlanningResult) -> str:
    """Render one commit-pinned planning result without claiming a repair was applied."""

    plan = result.plan
    run = result.run
    lines = [
        "# Repair Planning Report",
        "",
        "> Analysis-only: no repository code was executed or modified.",
        "",
        "## Run identity",
        "",
        f"- Run ID: {_code(run.run_id)}",
        f"- Repository: {_code(run.repo_url)}",
        f"- Commit: {_code(run.commit_sha)}",
        f"- Provider/model: {_code(run.model_provider)} / {_code(run.model_name)}",
        f"- Runtime mode: {_code(run.runtime_mode)}",
        f"- Outcome: **{plan.outcome.value}**",
        f"- Steps/evidence: {run.step_count} / {run.evidence_count}",
        "",
        "## Issue",
        "",
    ]
    lines.extend(_quote_block(plan.issue.body))
    lines.append("")
    lines.extend(_render_hypotheses(plan))
    lines.extend(_render_changes(plan))
    lines.extend(_render_verification(plan))
    lines.extend(_list_section("Risks", plan.risks))
    lines.extend(_list_section("Assumptions", plan.assumptions))
    lines.extend(_list_section("Open questions", plan.open_questions))
    lines.extend(_render_trace(result))
    if run.warnings:
        lines.extend(_list_section("Repository/index warnings", run.warnings))
    return "\n".join(lines).rstrip() + "\n"
