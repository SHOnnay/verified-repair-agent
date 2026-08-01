"""Safe, readable Markdown reports for VeriRepo commands."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from verirepo.models import AgentRunResult, EvidenceChunk, GroundedAnswer, RepoScan

_BIDI_CONTROLS = frozenset(
    chr(codepoint)
    for codepoint in (
        0x061C,
        0x200E,
        0x200F,
        *range(0x202A, 0x202F),
        *range(0x2066, 0x206A),
    )
)
_CONTROL_CHAR_FLOOR = 32
_DELETE_CHAR_CODEPOINT = 127


def _sanitize_controls(value: str, *, preserve_newlines: bool) -> str:
    safe: list[str] = []
    for character in value:
        codepoint = ord(character)
        if character == "\t" or (character == "\n" and preserve_newlines):
            safe.append(character)
        elif (
            codepoint < _CONTROL_CHAR_FLOOR
            or codepoint == _DELETE_CHAR_CODEPOINT
            or character in _BIDI_CONTROLS
        ):
            safe.append(f"\\u{codepoint:04x}")
        else:
            safe.append(character)
    return "".join(safe)


def _inline(value: object) -> str:
    text = _sanitize_controls(str(value), preserve_newlines=False)
    text = html.escape(text, quote=False)
    text = text.replace("\\", "\\\\").replace("`", "\\`")
    return text.replace("|", "\\|").replace("\n", " ")


def _narrative(value: str) -> str:
    text = _sanitize_controls(value, preserve_newlines=True)
    text = html.escape(text, quote=False)
    return text.replace("[", "\\[").replace("]", "\\]")


def _fenced_excerpt(chunk: EvidenceChunk, *, max_chars: int = 8_000) -> str:
    safe_content = _sanitize_controls(chunk.content, preserve_newlines=True)
    numbered = "\n".join(
        f"{number:>6}: {line}"
        for number, line in enumerate(safe_content.splitlines(), chunk.line_start)
    )
    if len(numbered) > max_chars:
        numbered = numbered[:max_chars].rstrip() + "\n… excerpt clipped for report display"
    longest_run = max((len(run) for run in re.findall(r"`+", numbered)), default=0)
    fence = "`" * max(4, longest_run + 1)
    language = "python" if Path(chunk.file_path).suffix.casefold() == ".py" else "text"
    return (
        f"**`{_inline(chunk.file_path)}` lines {chunk.line_start}-{chunk.line_end}**\n\n"
        f"{fence}{language}\n{numbered}\n{fence}"
    )


def _answer_section(answer: GroundedAnswer) -> str:
    status = "Grounded" if answer.grounded else "Not grounded"
    parts = [f"## Answer\n\n**Status:** {status}\n\n{_narrative(answer.answer_text.strip())}"]
    if answer.refusal_reason:
        parts.append(f"**Reason:** {_inline(answer.refusal_reason)}")
    if answer.citations:
        parts.append("## Evidence")
        parts.extend(_fenced_excerpt(chunk) for chunk in answer.citations)
    return "\n\n".join(parts)


def _repository_overview(scan: RepoScan) -> str:
    framework_rows = (
        "\n".join(
            f"| {_inline(name)} | {_inline(signal)} |"
            for name, signal in sorted(scan.frameworks.items())
        )
        or "| None detected | — |"
    )
    all_entry_points = [item for item in scan.files if item.is_entry_point]
    entry_points = all_entry_points[:100]
    entry_lines = (
        "\n".join(
            f"- `{_inline(item.path)}` — {_inline(item.entry_point_reason or 'detected')}"
            for item in entry_points
        )
        or "- None detected"
    )
    if len(all_entry_points) > len(entry_points):
        entry_lines += f"\n- … {len(all_entry_points) - len(entry_points)} more omitted"
    all_dependencies = sorted(
        {dependency for manifest in scan.manifests for dependency in manifest.dependencies},
        key=str.casefold,
    )
    dependencies = all_dependencies[:200]
    dependency_lines = "\n".join(f"- `{_inline(item)}`" for item in dependencies)
    if len(all_dependencies) > len(dependencies):
        dependency_lines += f"\n- … {len(all_dependencies) - len(dependencies)} more omitted"
    if not dependency_lines:
        dependency_lines = "- None statically detected"
    return f"""## Repository identity

- **URL:** `{_inline(scan.repo_url)}`
- **Commit:** `{_inline(scan.commit_sha)}`
- **Files scanned:** {len(scan.files)}
- **Python symbols extracted:** {len(scan.symbols)}

## Detected frameworks and tooling

| Name | Deterministic signal |
|---|---|
{framework_rows}

## Entry points

{entry_lines}

## Dependencies

{dependency_lines}"""


def _warnings_section(warnings: tuple[str, ...]) -> str:
    if not warnings:
        return ""
    lines = "\n".join(f"- {_inline(warning)}" for warning in warnings)
    return f"## Warnings and limitations\n\n{lines}"


def render_analysis_report(
    *,
    scan: RepoScan,
    answer: GroundedAnswer,
    index_warnings: tuple[str, ...] = (),
) -> str:
    """Render the architecture/onboarding report."""

    sections = [
        "# VeriRepo Architecture Report",
        _repository_overview(scan),
        _answer_section(answer),
        _warnings_section((*scan.warnings, *index_warnings)),
        (
            "## Analysis boundary\n\n"
            "This report is based on static repository inspection. VeriRepo did not "
            "execute repository code, install dependencies, or infer runtime behavior "
            "without cited evidence."
        ),
    ]
    return "\n\n".join(section for section in sections if section).rstrip() + "\n"


def render_question_report(
    *,
    scan: RepoScan,
    question: str,
    answer: GroundedAnswer,
    index_warnings: tuple[str, ...] = (),
) -> str:
    """Render an evidence-grounded repository Q&A report."""

    sections = [
        "# VeriRepo Repository Q&A",
        f"**Repository:** `{_inline(scan.repo_url)}`  \n**Commit:** `{scan.commit_sha}`",
        f"## Question\n\n{_narrative(question.strip())}",
        _answer_section(answer),
        _warnings_section((*scan.warnings, *index_warnings)),
    ]
    return "\n\n".join(section for section in sections if section).rstrip() + "\n"


def render_localization_report(
    *,
    scan: RepoScan,
    issue: str,
    ranked_evidence: tuple[EvidenceChunk, ...],
    answer: GroundedAnswer,
    index_warnings: tuple[str, ...] = (),
) -> str:
    """Render deterministic file ranking plus grounded issue analysis."""

    rows = "\n".join(
        f"| {position} | `{_inline(chunk.file_path)}` | {chunk.score:.4f} | "
        f"{_inline(chunk.match_reason)} | {chunk.line_start}-{chunk.line_end} |"
        for position, chunk in enumerate(ranked_evidence, start=1)
    )
    if not rows:
        rows = "| — | No matching files | — | — | — |"
    sections = [
        "# VeriRepo Issue Localization Report",
        f"**Repository:** `{_inline(scan.repo_url)}`  \n**Commit:** `{scan.commit_sha}`",
        f"## Issue\n\n{_narrative(issue.strip())}",
        (
            "## Deterministic file ranking\n\n"
            "| Rank | File | Score | Strongest signal | Evidence lines |\n"
            "|---:|---|---:|---|---:|\n"
            f"{rows}"
        ),
        _answer_section(answer),
        _warnings_section((*scan.warnings, *index_warnings)),
    ]
    return "\n\n".join(section for section in sections if section).rstrip() + "\n"


def render_investigation_report(
    *,
    scan: RepoScan,
    goal: str,
    result: AgentRunResult,
    index_warnings: tuple[str, ...] = (),
) -> str:
    """Render an auditable read-only agent investigation report."""

    trace_rows = "\n".join(
        "| "
        + " | ".join(
            (
                str(step.step_number),
                _inline(step.action),
                _inline(step.action_reason),
                _inline(", ".join(f"{name}={value}" for name, value in step.arguments) or "—"),
                _inline(step.result_summary),
            )
        )
        + " |"
        for step in result.trace
    )
    if not trace_rows:
        trace_rows = "| — | No tool action | — | — | — |"
    sections = [
        "# VeriRepo Agent Investigation Report",
        f"**Repository:** `{_inline(scan.repo_url)}`  \n**Commit:** `{_inline(scan.commit_sha)}`",
        f"## Goal\n\n{_narrative(goal.strip())}",
        _answer_section(result.answer),
        (
            "## Auditable tool trace\n\n"
            "This records selected tools and bounded outcomes, not private model reasoning.\n\n"
            "| Step | Action | Operational reason | Arguments | Result |\n"
            "|---:|---|---|---|---|\n"
            f"{trace_rows}"
        ),
        (
            "## Completion state\n\n"
            f"- **Completed:** {_inline(result.completed)}\n"
            f"- **Stop reason:** `{_inline(result.stop_reason)}`"
        ),
        _warnings_section((*scan.warnings, *index_warnings)),
        (
            "## Agent boundary\n\n"
            "The agent selected among registered read-only tools. VeriRepo did not execute "
            "repository code, install dependencies, modify files, follow arbitrary paths, "
            "or accept citations outside evidence returned by those tools."
        ),
    ]
    return "\n\n".join(section for section in sections if section).rstrip() + "\n"
