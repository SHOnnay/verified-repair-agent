from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from typer.testing import CliRunner

from verirepo import cli as cli_module
from verirepo.cli import _write_report, app
from verirepo.errors import InputValidationError

if TYPE_CHECKING:
    from pathlib import Path

runner = CliRunner()


class FakeApplication:
    def __init__(self, _settings: object) -> None:
        pass

    def analyze(self, _url: str) -> str:
        return "# analysis\n"

    def ask(self, _url: str, question: str) -> str:
        return f"# question\n{question}\n"

    def localize(self, _url: str, issue: str) -> str:
        return f"# localization\n{issue}\n"


def test_write_report_refuses_overwrite_and_supports_force(tmp_path: Path) -> None:
    output = tmp_path / "report.md"
    _write_report("first", output, force=False)
    assert output.stat().st_mode & 0o777 == 0o600
    with pytest.raises(InputValidationError, match="already exists"):
        _write_report("second", output, force=False)
    _write_report("second", output, force=True)
    assert output.read_text(encoding="utf-8") == "second"


def test_write_report_rejects_directory_and_symlink(tmp_path: Path) -> None:
    directory = tmp_path / "directory"
    directory.mkdir()
    with pytest.raises(InputValidationError, match="not a regular"):
        _write_report("x", directory, force=True)

    target = tmp_path / "target.md"
    target.write_text("x", encoding="utf-8")
    link = tmp_path / "link.md"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("Symlinks unavailable")
    with pytest.raises(InputValidationError, match="symbolic link"):
        _write_report("x", link, force=True)


def test_public_cli_commands_write_stdout_and_files(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(cli_module, "VeriRepoApplication", FakeApplication)
    url = "https://github.com/example/project"

    analyze_result = runner.invoke(app, ["analyze", url])
    assert analyze_result.exit_code == 0
    assert "# analysis" in analyze_result.stdout

    ask_result = runner.invoke(app, ["ask", url, "Where is auth?"])
    assert ask_result.exit_code == 0
    assert "Where is auth?" in ask_result.stdout

    output = tmp_path / "localize.md"
    localize_result = runner.invoke(
        app,
        ["localize", url, "Auth fails", "--output", str(output)],
    )
    assert localize_result.exit_code == 0
    assert "Report written" in localize_result.stdout
    assert "Auth fails" in output.read_text(encoding="utf-8")
