# Implementation Report — Milestone 1 Certification

## Scope

Milestone 1 was imported from the supplied ZIP, baselined on `main`, and certified on `certify/milestone-1-local-model` with environment-bound validation on macOS.

## Workstation and runtime

- macOS: 26.5.2 (build 25F84)
- Architecture: arm64
- Hardware: Apple M1
- Supported Python from project config: 3.11 (`.python-version`, `requires-python >=3.11`)
- Python used for certification: 3.11.4
- uv: 0.11.29
- Ollama client/server: 0.31.1
- Default configured provider: `ollama`
- Default configured model: `qwen3.5:9b`
- Default configured Ollama endpoint: `http://127.0.0.1:11434`

## Research findings recorded before modification

### Python packaging

Official PyPA guidance confirms the current `pyproject.toml` layout is correct for modern packaging:
- `[build-system]` is required;
- `[project]` is the preferred metadata surface;
- `[project.scripts]` is the right place for the CLI entrypoint;
- `requires-python` should declare the supported floor.

Source: <https://packaging.python.org/en/latest/guides/writing-pyproject-toml/>

### uv

Official uv documentation confirms:
- `uv.lock` is the uv lockfile and should be committed;
- `uv sync --locked` is the correct CI install mode once the lock exists;
- uv manages the project virtual environment directly.

Sources:
- <https://docs.astral.sh/uv/>
- <https://docs.astral.sh/uv/concepts/projects/layout/#the-lockfile>

### Ruff

Official Ruff documentation confirms pyproject-based formatter and linter configuration is expected, and that formatter/linter workflows can be enforced from CI.

Source: <https://docs.astral.sh/ruff/>

### mypy

Official mypy documentation confirms:
- pyproject configuration is supported;
- `strict = true` is a supported consolidated mode;
- config precedence is explicit and non-merging.

Sources:
- <https://mypy.readthedocs.io/en/stable/>
- <https://mypy.readthedocs.io/en/stable/config_file.html>

### Bandit

Official Bandit documentation confirms:
- `[tool.bandit]` in `pyproject.toml` is supported;
- TOML config must be passed explicitly with `-c pyproject.toml`;
- `bandit[toml]` is the right install mode for TOML-backed configs.

Sources:
- <https://bandit.readthedocs.io/en/latest/config.html>
- <https://bandit.readthedocs.io/en/latest/start.html>

### Ollama API, structured output, and tool calling

Official Ollama documentation confirms:
- the local API lives at `http://localhost:11434/api` by default;
- structured outputs use a JSON-schema `format` contract;
- local validation against a schema is recommended;
- tool calling is exposed through chat-style APIs;
- the API is backward-compatible but not rigidly versioned.

Sources:
- <https://docs.ollama.com/api>
- <https://docs.ollama.com/capabilities/structured-outputs>
- <https://docs.ollama.com/capabilities/tool-calling>
- <https://github.com/ollama/ollama-python>

### Configured default local model

Official Ollama library metadata for `qwen3.5:9b` indicates:
- download size: about 6.6 GB;
- advertised context window: 256K;
- model metadata context length: 262,144 tokens;
- quantization: `Q4_K_M`.

Official Ollama docs also note that practical default context depends on available memory/VRAM, so full 256K should not be assumed on lower-memory machines.

Source: official Ollama library and capabilities docs reviewed during certification.

### GitHub Actions

Official GitHub Actions documentation confirms:
- workflow files belong under `.github/workflows`;
- `permissions` should be minimized explicitly;
- `concurrency` is valid at workflow level;
- reusable workflow syntax and token-permission behavior are documented and stable.

Sources:
- <https://docs.github.com/en/actions>
- <https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax>

## Import, baseline, and branch workflow completed

- ZIP structure inspected before extraction;
- archive root verified to contain project files directly, with no extra nested folder;
- contents extracted into repository root;
- credentials/caches/generated artifacts scan performed before baseline commit;
- baseline commit created on `main` and pushed;
- certification branch created: `certify/milestone-1-local-model`.

## Dependency versions used during certification

- `verirepo==0.3.0.dev0`
- `pydantic==2.13.4`
- `rich==14.3.4`
- `typer==0.27.0`
- `pytest==9.1.1`
- `pytest-cov==7.1.0`
- `ruff==0.16.1`
- `mypy==1.20.2`
- `bandit==1.9.4`
- `build==1.5.0`

## Implementation and certification fixes applied

### Packaging and CI

- generated and retained `uv.lock`;
- updated CI to use uv `0.11.29`;
- updated CI dependency install step to `uv sync --locked --all-groups`.

### Lint and typing hardening

- excluded intentionally malformed fixture repositories from Ruff formatting/linting;
- added package markers for `tests/`, `tests/unit/`, `tests/integration/`, and `scripts/` to avoid implicit-namespace issues;
- fixed strict typing issues in subprocess handling and Ollama error decoding;
- resolved Ruff violations without weakening source safety rules.

### Runtime and security correctness

- replaced production `assert`-based control flow in agent execution with explicit validation helpers;
- preserved bounded, explicit subprocess execution while satisfying Bandit and mypy;
- kept loopback-only Ollama defaults and explicit remote opt-in;
- preserved structured-output rejection behavior for malformed and schema-invalid model responses.

### Tests and fixtures

- updated tests to use explicit keyword construction where required by lint rules;
- preserved malformed fixture coverage while keeping formatter/linter compatibility.

## Validation commands executed

```text
python3 --version
uv --version
uv lock
uv sync --all-groups
uv run pytest --cov=verirepo --cov-report=term-missing --cov-branch
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run bandit -r src/verirepo -c pyproject.toml
uv run python -m build
python3 -m venv /tmp/verified-repair-agent-wheel-venv
/tmp/verified-repair-agent-wheel-venv/bin/pip install --upgrade pip
/tmp/verified-repair-agent-wheel-venv/bin/pip install dist/verirepo-0.3.0.dev0-py3-none-any.whl
/tmp/verified-repair-agent-wheel-venv/bin/verirepo --help
/tmp/verified-repair-agent-wheel-venv/bin/verirepo doctor
VERIREPO_OLLAMA_MODEL=qwen2.5:3b /tmp/verified-repair-agent-wheel-venv/bin/verirepo doctor
ollama --version
ollama list
ollama show qwen3.5:9b
VERIREPO_OLLAMA_MODEL=qwen2.5:3b /tmp/verified-repair-agent-wheel-venv/bin/verirepo investigate https://github.com/pallets/itsdangerous "Where is the signer implementation and what file should a maintainer read first?"
VERIREPO_OLLAMA_MODEL=phi3.5:3.8b /tmp/verified-repair-agent-wheel-venv/bin/verirepo investigate https://github.com/pallets/itsdangerous "Where is the signer implementation and what file should a maintainer read first?"
VERIREPO_OLLAMA_MODEL=qwen2.5:3b /tmp/verified-repair-agent-wheel-venv/bin/verirepo analyze https://github.com/pallets/itsdangerous
```

## Validation results

### Dependency lockfile

- `uv.lock` generated successfully.

### Tests and coverage

- full automated suite passed: `135 passed`;
- combined coverage: `82.86%`;
- configured coverage floor (`80%`) passed.

### Ruff

- `uv run ruff format --check .`: passed;
- `uv run ruff check .`: passed.

### mypy

- `uv run mypy src`: passed with no issues in 42 source files.

### Bandit

- `uv run bandit -r src/verirepo -c pyproject.toml`: passed with no issues identified.

### Build

- wheel build: passed;
- source distribution build: passed.

### Clean wheel install

- second clean virtual environment created successfully;
- built wheel installed successfully;
- installed CLI started successfully via `verirepo --help`.

### Provider diagnostics

Default doctor result in the clean wheel environment:
- provider selection worked with no Gemini key required;
- failure was due to missing default local model, not hosted-provider credentials;
- result: `Error: Ollama request failed: model 'qwen3.5:9b' not found`.

Override doctor result using an already-installed local model:
- provider: `ollama`
- model: `qwen2.5:3b`
- ready: `yes`
- endpoint: `http://127.0.0.1:11434`
- provider version: `0.31.1`
- parameter size: `3.1B`
- quantization: `Q4_K_M`
- model context: `32768`

## Ollama status and model findings

- Ollama is installed and running locally;
- installed local models discovered during certification:
  - `phi3.5:3.8b`
  - `qwen2.5:3b`
  - `llama3.2:1b`
- configured default model `qwen3.5:9b` is not installed;
- no large model download was started automatically.

## Live local-model results

### Default workflow readiness

The project defaults to local Ollama and does not require a Gemini key when `model_provider=ollama`. This was confirmed by running the installed CLI without a Gemini API key; the diagnostic failed on missing local model availability, not on hosted-provider credentials.

### Real local-model repository run

A real run was executed against the public Python repository `https://github.com/pallets/itsdangerous`.

Observed behavior with installed fallback local models:
- `qwen2.5:3b`: clone/scan succeeded; model request failed with Ollama `400` grammar initialization error;
- `phi3.5:3.8b`: clone/scan succeeded; model request failed with the same Ollama `400` grammar initialization error;
- `analyze` with `qwen2.5:3b` failed the same way, so the blocker is at the structured-output generation boundary rather than repository cloning or scanning.

Observed error:

```text
Ollama request failed: {"error":{"code":400,"message":"Failed to initialize samplers: failed to parse grammar","type":"invalid_request_error"}}
```

## Security and compatibility confirmations

The following protections were exercised by the passing automated suite during certification:

- malformed or schema-invalid model output is rejected safely;
- remote Ollama endpoints are rejected unless explicitly enabled;
- invalid boolean/provider configuration is rejected;
- API keys and sensitive values are redacted from provider/logging paths;
- temporary workspace paths are redacted from clone failures;
- repository-relative path enforcement and post-scan symlink protections remain intact.

Representative test evidence includes:
- `tests/unit/test_ollama_provider.py`
- `tests/unit/test_config_and_logging.py`
- `tests/unit/test_agent_gemini.py`
- `tests/unit/test_gemini.py`
- `tests/unit/test_clone_helpers.py`

## Changed files

- `.github/workflows/ci.yml`
- `docs/IMPLEMENTATION_REPORT_MILESTONE_1.md`
- `pyproject.toml`
- `scripts/__init__.py`
- `src/verirepo/agent/backend.py`
- `src/verirepo/agent/gemini.py`
- `src/verirepo/agent/prompts.py`
- `src/verirepo/agent/schemas.py`
- `src/verirepo/agent/service.py`
- `src/verirepo/application/service.py`
- `src/verirepo/cli.py`
- `src/verirepo/config.py`
- `src/verirepo/index/repository_index.py`
- `src/verirepo/logging_setup.py`
- `src/verirepo/providers/factory.py`
- `src/verirepo/providers/gemini.py`
- `src/verirepo/providers/ollama.py`
- `src/verirepo/reasoning/backend.py`
- `src/verirepo/reasoning/citations.py`
- `src/verirepo/reasoning/gemini.py`
- `src/verirepo/reasoning/prompts.py`
- `src/verirepo/reasoning/schemas.py`
- `src/verirepo/reasoning/service.py`
- `src/verirepo/reporting/markdown.py`
- `src/verirepo/repository/clone.py`
- `src/verirepo/repository/entrypoints.py`
- `src/verirepo/repository/frameworks.py`
- `src/verirepo/repository/manifests.py`
- `src/verirepo/repository/scan.py`
- `src/verirepo/repository/source.py`
- `src/verirepo/repository/symbols.py`
- `src/verirepo/repository/url.py`
- `src/verirepo/repository/walker.py`
- `tests/__init__.py`
- `tests/integration/__init__.py`
- `tests/unit/__init__.py`
- `tests/unit/test_agent.py`
- `tests/unit/test_application.py`
- `tests/unit/test_citations_and_schemas.py`
- `tests/unit/test_cli_reports.py`
- `tests/unit/test_clone_helpers.py`
- `tests/unit/test_config_and_logging.py`
- `tests/unit/test_frameworks.py`
- `tests/unit/test_index.py`
- `tests/unit/test_manifests.py`
- `tests/unit/test_ollama_provider.py`
- `tests/unit/test_prompts_and_reasoning.py`
- `tests/unit/test_reporting.py`
- `tests/unit/test_source_and_models.py`
- `tests/unit/test_walker.py`
- `uv.lock`

## Remaining limitations and blockers

1. The configured default model `qwen3.5:9b` is missing locally.
2. Pulling that model is a large download (about 6.6 GB) and was not started automatically.
3. The smaller installed fallback models currently available on this machine fail Ollama structured-output grammar initialization for this project’s schema-constrained requests.
4. Because of that model/runtime incompatibility, the milestone is fully code-certified and toolchain-certified, but not yet green for a successful live structured-output generation on the configured default model.

## Certification conclusion

Milestone 1 source import, packaging, CI lockfile adoption, static validation, security scanning, build, clean installation, and local Ollama diagnostics were completed successfully.

The only remaining live-runtime blocker is local model availability/compatibility for successful structured-output generation with the configured default model.
