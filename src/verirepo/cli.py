"""Command-line interface for VeriRepo."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import typer
from rich.console import Console

from verirepo import __version__
from verirepo.application import VeriRepoApplication
from verirepo.config import Settings
from verirepo.errors import (
    AnalysisError,
    ExitCode,
    InputValidationError,
    ProviderError,
    VeriRepoError,
)
from verirepo.logging_setup import configure_logging
from verirepo.models import repo_scan_to_dict
from verirepo.providers import create_model_backend
from verirepo.reporting import render_repair_plan_json, render_repair_plan_report
from verirepo.repository.clone import clone_repository
from verirepo.repository.scan import scan_cloned_repository
from verirepo.repository.url import validate_repository_url

if TYPE_CHECKING:
    from collections.abc import Callable

app = typer.Typer(
    name="verirepo",
    help="Evidence-grounded repository intelligence for engineers.",
    no_args_is_help=True,
    add_completion=False,
)
_CONSOLE = Console(stderr=True)
_CONTROL_CHAR_FLOOR = 32
_DELETE_CHAR_CODEPOINT = 127


def _write_report(report: str, output: Path | None, *, force: bool) -> None:
    if output is None:
        typer.echo(report, nl=False)
        return

    target = output.expanduser()
    if any(
        ord(character) < _CONTROL_CHAR_FLOOR or ord(character) == _DELETE_CHAR_CODEPOINT
        for character in str(target)
    ):
        msg = "Output path must not contain control characters."
        raise InputValidationError(msg)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and target.is_symlink():
        msg = "Refusing to write through an existing symbolic link."
        raise InputValidationError(msg)
    if target.exists() and not target.is_file():
        msg = "Output path exists and is not a regular file."
        raise InputValidationError(msg)

    if not force:
        try:
            descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(report)
        except FileExistsError as exc:
            msg = f"Output file already exists: {target}. Use --force to replace it."
            raise InputValidationError(msg) from exc
        return

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=target.parent,
        text=True,
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(file_descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(report)
            handle.flush()
            os.fsync(handle.fileno())
        temporary.replace(target)
    finally:
        if temporary.exists():
            temporary.unlink()


def _read_issue_file(path: Path, *, max_chars: int) -> str:
    target = path.expanduser()
    if target.is_symlink():
        msg = "Issue file must not be a symbolic link."
        raise InputValidationError(msg)
    if not target.is_file():
        msg = f"Issue file is not a regular file: {target}"
        raise InputValidationError(msg)
    try:
        size = target.stat().st_size
    except OSError as exc:
        msg = f"Could not inspect issue file: {target}"
        raise InputValidationError(msg) from exc
    if size > max_chars * 4:
        msg = "Issue file exceeds the configured input-size limit."
        raise InputValidationError(msg)
    try:
        content = target.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        msg = "Issue file must be readable UTF-8 text."
        raise InputValidationError(msg) from exc
    if len(content) > max_chars:
        msg = f"Issue file exceeds the configured {max_chars:,}-character limit."
        raise InputValidationError(msg)
    return content


def _execute(command: Callable[[], str], *, verbose: bool) -> None:
    configure_logging(verbose=verbose)
    try:
        report = command()
        typer.echo(report, nl=False)
    except VeriRepoError as exc:
        _CONSOLE.print("Error:", style="bold red", end=" ")
        _CONSOLE.print(str(exc), markup=False)
        raise typer.Exit(code=int(exc.exit_code)) from exc
    except KeyboardInterrupt as exc:
        _CONSOLE.print("[yellow]Cancelled by user.[/yellow]")
        raise typer.Exit(code=130) from exc
    except Exception as exc:  # pragma: no cover - final defensive boundary
        _CONSOLE.print("[bold red]Unexpected internal error.[/bold red]")
        if verbose:
            _CONSOLE.print_exception()
        raise typer.Exit(code=int(ExitCode.INTERNAL)) from exc


def _run_report_command(
    *,
    producer: Callable[[], str],
    output: Path | None,
    force: bool,
) -> str:
    report = producer()
    _write_report(report, output, force=force)
    if output is not None:
        return f"Report written to {output.expanduser()}\n"
    return ""


@app.command()
def version() -> None:
    """Print the installed VeriRepo version."""

    typer.echo(__version__)


@app.command()
def doctor(
    *,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Enable diagnostic logging."),
    ] = False,
) -> None:
    """Check the configured model provider and selected model."""

    def command() -> str:
        settings = Settings.from_env()
        health = create_model_backend(settings).health_check()
        rows = [
            f"Provider: {health.provider}",
            f"Model: {health.model}",
            f"Ready: {'yes' if health.ready else 'no'}",
            f"Detail: {health.detail}",
        ]
        if health.endpoint:
            rows.append(f"Endpoint: {health.endpoint}")
        if health.version:
            rows.append(f"Provider version: {health.version}")
        if health.parameter_size:
            rows.append(f"Parameter size: {health.parameter_size}")
        if health.quantization:
            rows.append(f"Quantization: {health.quantization}")
        if health.context_length is not None:
            rows.append(f"Model context: {health.context_length}")
        if health.native_schema_supported is not None:
            rows.append(
                "Native schema supported: " + ("yes" if health.native_schema_supported else "no")
            )
        if health.fallback_json_supported is not None:
            rows.append(
                "Validated JSON fallback supported: "
                + ("yes" if health.fallback_json_supported else "no")
            )
        if health.runtime_mode:
            rows.append(f"Selected runtime mode: {health.runtime_mode}")
        if health.native_schema_detail:
            rows.append(f"Native schema detail: {health.native_schema_detail}")
        if health.fallback_json_detail:
            rows.append(f"Fallback detail: {health.fallback_json_detail}")
        return "\n".join(rows) + "\n"

    _execute(command, verbose=verbose)


@app.command()
def analyze(
    repository_url: Annotated[str, typer.Argument(help="Public GitHub repository URL")],
    *,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write the Markdown report to this path."),
    ] = None,
    force: Annotated[
        bool,
        typer.Option("--force", help="Replace an existing non-symlink output file."),
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Enable diagnostic logging."),
    ] = False,
) -> None:
    """Generate an evidence-grounded architecture and onboarding report."""

    def command() -> str:
        application = VeriRepoApplication(Settings.from_env())
        return _run_report_command(
            producer=lambda: application.analyze(repository_url),
            output=output,
            force=force,
        )

    _execute(command, verbose=verbose)


@app.command()
def ask(
    repository_url: Annotated[str, typer.Argument(help="Public GitHub repository URL")],
    question: Annotated[str, typer.Argument(help="Question about the repository")],
    *,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write the Markdown report to this path."),
    ] = None,
    force: Annotated[bool, typer.Option("--force")] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v")] = False,
) -> None:
    """Answer a repository question with validated file-and-line citations."""

    def command() -> str:
        application = VeriRepoApplication(Settings.from_env())
        return _run_report_command(
            producer=lambda: application.ask(repository_url, question),
            output=output,
            force=force,
        )

    _execute(command, verbose=verbose)


@app.command()
def localize(
    repository_url: Annotated[str, typer.Argument(help="Public GitHub repository URL")],
    issue: Annotated[str, typer.Argument(help="Bug report or feature request text")],
    *,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write the Markdown report to this path."),
    ] = None,
    force: Annotated[bool, typer.Option("--force")] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v")] = False,
) -> None:
    """Rank files likely related to an issue and explain the evidence."""

    def command() -> str:
        application = VeriRepoApplication(Settings.from_env())
        return _run_report_command(
            producer=lambda: application.localize(repository_url, issue),
            output=output,
            force=force,
        )

    _execute(command, verbose=verbose)


@app.command()
def investigate(
    repository_url: Annotated[str, typer.Argument(help="Public GitHub repository URL")],
    goal: Annotated[
        str,
        typer.Argument(help="Repository question, onboarding goal, or issue to investigate"),
    ],
    *,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write the Markdown report to this path."),
    ] = None,
    force: Annotated[bool, typer.Option("--force")] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v")] = False,
) -> None:
    """Run a bounded read-only agent that chooses repository inspection tools."""

    def command() -> str:
        application = VeriRepoApplication(Settings.from_env())
        return _run_report_command(
            producer=lambda: application.investigate(repository_url, goal),
            output=output,
            force=force,
        )

    _execute(command, verbose=verbose)


@app.command()
def plan(
    repository_url: Annotated[str, typer.Argument(help="Public GitHub repository URL")],
    *,
    issue: Annotated[
        str | None,
        typer.Option("--issue", help="Issue text to investigate and plan."),
    ] = None,
    issue_file: Annotated[
        Path | None,
        typer.Option("--issue-file", help="Read issue text from a UTF-8 regular file."),
    ] = None,
    output: Annotated[
        Path | None,
        typer.Option("--output", "-o", help="Write the Markdown report to this path."),
    ] = None,
    json_output: Annotated[
        Path | None,
        typer.Option("--json-output", help="Write the machine-readable run record here."),
    ] = None,
    force: Annotated[bool, typer.Option("--force")] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v")] = False,
) -> None:
    """Create an evidence-backed repair plan without executing or modifying code."""

    def command() -> str:
        settings = Settings.from_env()
        if (issue is None) == (issue_file is None):
            msg = "Provide exactly one of --issue or --issue-file."
            raise InputValidationError(msg)
        if issue_file is not None:
            issue_text = _read_issue_file(
                issue_file,
                max_chars=settings.planning_max_issue_chars,
            )
            source = "file"
        else:
            issue_text = issue or ""
            source = "cli"
        if (
            output is not None
            and json_output is not None
            and output.expanduser().resolve(strict=False)
            == json_output.expanduser().resolve(strict=False)
        ):
            msg = "--output and --json-output must refer to different paths."
            raise InputValidationError(msg)
        application = VeriRepoApplication(settings)
        result = application.plan_result(repository_url, issue_text, source=source)
        markdown = render_repair_plan_report(result)
        _write_report(markdown, output, force=force)
        if json_output is not None:
            _write_report(render_repair_plan_json(result), json_output, force=force)
        messages: list[str] = []
        if output is not None:
            messages.append(f"Report written to {output.expanduser()}")
        if json_output is not None:
            messages.append(f"Run record written to {json_output.expanduser()}")
        if messages:
            typer.echo("\n".join(messages))
        outcome = result.plan.outcome
        if outcome.value == "provider_failure":
            detail = result.plan.risks[0] if result.plan.risks else "Model provider failed."
            raise ProviderError(detail)
        if outcome.value != "plan_ready":
            detail = result.plan.risks[0] if result.plan.risks else outcome.value
            msg = f"Repair planning ended with {outcome.value}: {detail}"
            raise AnalysisError(msg)
        return ""

    _execute(command, verbose=verbose)


@app.command("dev-scan", hidden=True)
def dev_scan(
    repository_url: Annotated[str, typer.Argument(help="Public GitHub repository URL")],
    *,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-v", help="Enable diagnostic logging."),
    ] = False,
) -> None:
    """Emit the deterministic RepoScan contract as JSON for development."""

    def command() -> str:
        settings = Settings.from_env()
        repository = validate_repository_url(repository_url)
        with clone_repository(repository, settings) as cloned:
            scan = scan_cloned_repository(
                root=cloned.root,
                repository_url=cloned.repository_url,
                commit_sha=cloned.commit_sha,
                settings=settings,
            )
        return json.dumps(repo_scan_to_dict(scan), indent=2, sort_keys=True) + "\n"

    _execute(command, verbose=verbose)


def main() -> int:
    """Invoke the Typer application for console-script compatibility tests."""

    try:
        app(standalone_mode=False)
    except typer.Exit as exc:
        return int(exc.exit_code)
    return int(ExitCode.SUCCESS)


if __name__ == "__main__":
    sys.exit(main())
