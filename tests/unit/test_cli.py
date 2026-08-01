from __future__ import annotations

from typer.testing import CliRunner

from verirepo import __version__
from verirepo.cli import app
from verirepo.providers.base import ProviderHealth

runner = CliRunner()


def test_version_command() -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.stdout.strip() == __version__


def test_dev_scan_rejects_invalid_url() -> None:
    result = runner.invoke(app, ["dev-scan", "https://evil.example/a/b"])
    assert result.exit_code == 2
    assert "github.com" in result.stderr


def test_help_lists_investigate_command() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "investigate" in result.stdout


def test_help_lists_doctor_command() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "doctor" in result.stdout


def test_doctor_renders_provider_health(monkeypatch) -> None:
    class Backend:
        def health_check(self) -> ProviderHealth:
            return ProviderHealth(
                provider="ollama",
                model="test-model",
                ready=True,
                detail="ready",
                endpoint="http://127.0.0.1:11434",
                version="1.0",
                parameter_size="4B",
                quantization="Q4",
                context_length=8192,
                native_schema_supported=True,
                fallback_json_supported=True,
                runtime_mode="validated_json_fallback",
                native_schema_detail="native ok",
                fallback_json_detail="fallback ok",
            )

    monkeypatch.setattr("verirepo.cli.create_model_backend", lambda _settings: Backend())
    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 0
    assert "Provider: ollama" in result.stdout
    assert "Model: test-model" in result.stdout
    assert "Model context: 8192" in result.stdout
    assert "Selected runtime mode: validated_json_fallback" in result.stdout
