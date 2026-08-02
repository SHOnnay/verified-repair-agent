# Milestone 2 Implementation Report

## Certification status

Milestone 2 was integrated on top of `fix/ollama-structured-output-compat` and all local code-quality, typing, security, packaging, and clean-install gates passed.

Live Ollama runtime certification is **partially complete**:

- protocol and safety checks passed;
- bounded live planning runs were executed against a real public Python repository;
- no installed local model on this workstation produced a certified live `plan_ready` result yet.

That last point remains the primary blocker before calling Milestone 2 fully runtime-certified.

## Environment

- OS: macOS 26.5.2 (build 25F84)
- Architecture: arm64
- Hardware: Apple M1
- Python: 3.11.4
- uv: 0.11.29
- Ollama: 0.31.1
- Package version: `verirepo==0.4.0.dev0`

## Key dependency and tool versions

- `pydantic==2.13.4`
- `rich==14.3.4`
- `typer==0.27.0`
- `pytest==9.1.1`
- `coverage==7.15.2`
- `ruff==0.16.1`
- `mypy==1.20.2`
- `bandit==1.9.4`
- `build==1.5.0`

## Official research findings applied before certification

### Python packaging / PyPA

- `pyproject.toml` remains the canonical packaging file.
- `[project]`, `[build-system]`, and `[project.scripts]` are the right boundaries for package metadata and CLI entry points.
- `requires-python` should stay explicit and match the tested interpreter floor.

### uv

- `uv sync --all-extras --dev` is the right way to install the full development environment from project metadata.
- Lockfile consistency belongs in source control and should be checked after version or dependency changes.

### Ruff

- Ruff format and Ruff lint were both kept active; no lint or formatting rules were weakened.
- Import placement and type-checking-only imports had to stay consistent with Ruff's type-checking rules.

### mypy

- Runtime-only imports and `TYPE_CHECKING` boundaries mattered for the new planning modules.
- The planning/reporting layer was kept explicit rather than relying on implicit Any-heavy flows.

### Bandit

- The planning implementation stayed analysis-only.
- No repository code execution, dependency installation, shell execution, or patch application was introduced in Milestone 2.

### Pydantic

- Strict `extra="forbid"` schemas remain the enforcement point for model outputs.
- Validators are load-bearing here: plan hypotheses, evidence IDs, verification steps, and action fields must be enforced structurally, not by prompt alone.

### Typer

- The CLI remains typed, explicit, and file-output-safe.
- The new `plan` command follows the existing command structure instead of adding a parallel interface.

### Ollama APIs / structured output / tool calling

- Native schema support is not uniformly reliable across models and prompts on Ollama `0.31.1`.
- Exact-schema success on small probes does not guarantee stable behavior on larger planning prompts.
- Validated JSON fallback remains the safer operational mode for planning on this workstation.
- The backend now normalizes a few deterministic compatibility quirks (`arguments`, `reason`, prompt-echo wrapper keys) before strict validation, without inventing missing content.

### Git / worktrees

- The Milestone 2 integration was applied on the feature branch based on `fix/ollama-structured-output-compat`, not on the older `main` baseline.

### Docker / Podman

- Milestone 2 does not execute repositories, but the execution-sandbox threat model was imported because Milestone 3 will depend on isolated runtime boundaries.

## Overlay integration summary

Applied overlay: `verified_repair_agent_milestone2_overlay.zip`

Base branch used:
- `fix/ollama-structured-output-compat`

Feature branch used:
- `feat/milestone-2-repair-planning`

Repository-level reconciliation completed:
- imported the full repair-planning overlay at repo root;
- preserved existing Milestone 1 local-model fixes;
- regenerated and retained `uv.lock` for `0.4.0.dev0`;
- integrated the new repair-planning package, reporting package, docs, and tests;
- added follow-up Ollama compatibility hardening discovered during live certification.

## Additional compatibility fixes made during certification

Beyond the overlay itself, the following root-cause fixes were added to keep live local-model behavior bounded and parseable:

- expanded a top-level model `arguments` object into allowed action fields before validation;
- mapped `reason` to `action_reason` when the model used the shorter alias;
- dropped prompt-echo wrapper keys such as `response`, `result`, and `tool_output` before validating action objects;
- preferred validated JSON fallback mode for `ModelPlanningDecision` runs because it proved more stable than native schema mode in live planning.

These changes did **not** weaken schema validation. Invalid outputs still fail unless they can be normalized deterministically without inventing missing content.

## Commands executed

### Environment and dependency setup

```bash
uv sync --all-extras --dev
uv lock --check
```

### Quality, typing, security, and tests

```bash
uv run pytest --cov=verirepo --cov-report=term-missing --cov-branch
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run bandit -r src/verirepo -c pyproject.toml
```

### Packaging and clean-install validation

```bash
uv run python -m build
python3 -m venv /tmp/vra_m2_cleanenv_final
/tmp/vra_m2_cleanenv_final/bin/pip install dist/verirepo-0.4.0.dev0-py3-none-any.whl
/tmp/vra_m2_cleanenv_final/bin/verirepo --help
/tmp/vra_m2_cleanenv_final/bin/verirepo version
/tmp/vra_m2_cleanenv_final/bin/verirepo doctor
```

### Ollama runtime work

```bash
ollama pull qwen3.5:9b
uv run verirepo doctor
VERIREPO_OLLAMA_MODEL=qwen2.5:3b VERIREPO_PROVIDER_TIMEOUT_MS=180000 uv run verirepo plan https://github.com/pallets/itsdangerous --issue "..."
VERIREPO_OLLAMA_MODEL=phi3.5:3.8b VERIREPO_PROVIDER_TIMEOUT_MS=180000 uv run verirepo plan https://github.com/pallets/itsdangerous --issue "..."
VERIREPO_PROVIDER_TIMEOUT_MS=240000 uv run verirepo plan https://github.com/pallets/itsdangerous --issue "..."
```

## Static validation results

### Test suite

Command:

```bash
uv run pytest --cov=verirepo --cov-report=term-missing --cov-branch
```

Result:
- `171 passed`
- total coverage: `81.74%`
- required minimum coverage: satisfied

### Ruff

Commands:

```bash
uv run ruff format --check .
uv run ruff check .
```

Result:
- passed

### mypy

Command:

```bash
uv run mypy src
```

Result:
- passed

### Bandit

Command:

```bash
uv run bandit -r src/verirepo -c pyproject.toml
```

Result:
- passed with no issues identified

### Lockfile

Command:

```bash
uv lock --check
```

Result:
- passed

## Build and clean-install results

### Build

Command:

```bash
uv run python -m build
```

Result:
- built `verirepo-0.4.0.dev0.tar.gz`
- built `verirepo-0.4.0.dev0-py3-none-any.whl`

### Clean wheel install

Result:
- second clean virtual environment created successfully;
- built wheel installed successfully;
- installed CLI `verirepo --help` passed;
- installed CLI `verirepo version` returned `0.4.0.dev0`;
- installed CLI `verirepo doctor` passed.

## Live Ollama certification results

### Installed models on this workstation

- `qwen3.5:9b`
- `qwen2.5:3b`
- `phi3.5:3.8b`
- `llama3.2:1b` (installed, not certified)

### Default configured model

- configured default: `qwen3.5:9b`
- installation performed during certification: yes
- local mode requires no Gemini key: confirmed

### Doctor result

Installed CLI `verirepo doctor` output with the default model:

- provider: `ollama`
- model: `qwen3.5:9b`
- ready: `yes`
- native schema supported: `yes`
- validated JSON fallback supported: `yes`
- selected runtime mode: `mixed`

### Live public-repository planning runs

Repository used:
- `https://github.com/pallets/itsdangerous`
- pinned commit in generated reports: `672971d66a2ef9f85151e53283113f33d642dabd`

Observed live outcomes:

| Model | Scenario | Outcome | Result |
|---|---|---|---|
| `qwen2.5:3b` | validation-style fallback-signers repair-plan prompts | `provider_failure` or `insufficient_evidence` | stayed bounded; most stable small model, but did not produce `plan_ready` |
| `qwen2.5:3b` | ambiguous external/production issue prompt | `insufficient_evidence` | honest safe stop; no fabricated fix claim |
| `phi3.5:3.8b` | validation-style fallback-signers repair-plan prompts | `provider_failure` or `insufficient_evidence` | protocol okay, planning quality insufficient |
| `qwen3.5:9b` | validation-style fallback-signers repair-plan prompts | `provider_failure` | doctor passed, but live planning still produced malformed or schema-invalid outputs |
| `qwen3.5:9b` | ambiguous external/production issue prompt | `provider_failure` | protocol not reliable enough for certified planning on this workstation |

Representative live failure details:
- `qwen2.5:3b`: repeated `search_code` loops eventually ended with `insufficient_evidence`.
- `phi3.5:3.8b`: produced incomplete final-plan structures or looped until `insufficient_evidence`.
- `qwen3.5:9b`: still emitted malformed JSON or schema-invalid planning actions during real prompts despite passing `doctor`.

### Required live certification target still open

The overlay required one known validation-bug fixture expected to finish `plan_ready` plus one honest refusal or human-input path.

Current state:
- honest safe-stop path: **achieved** (`qwen2.5:3b` on the public repository)
- live `plan_ready` path: **not achieved** on this workstation across the installed tested models

## Citation, path, and secret checks

- Every generated live Markdown and JSON report pinned the scanned public repository to commit `672971d66a2ef9f85151e53283113f33d642dabd`.
- No accepted repair plan was produced, so there were no accepted hypothesis citations or planned-change citations to verify beyond the pinned commit and tool-trace file ranges.
- Generated Markdown and JSON reports under `/tmp/vra_m2_live` contained **no** local `/tmp` paths, `/Users/...` paths, API keys, bearer tokens, or provider environment-variable names.
- Temporary CLI stdout files did contain local output paths such as `/tmp/vra_m2_live/...`; those files are not part of the repository deliverable and were not committed.
- No target repository files were modified. Milestone 2 remains analysis-only and cannot apply patches or execute cloned repository code.

## Changed files

Overlay and certification changes currently cover:

- `.env.example`
- `CHANGELOG.md`
- `README.md`
- `SECURITY.md`
- `OVERLAY_MANIFEST.sha256`
- `docs/EXECUTION_SANDBOX_THREAT_MODEL.md`
- `docs/IMPLEMENTATION_REPORT_MILESTONE_2.md`
- `docs/MILESTONE_2_REPAIR_PLANNING.md`
- `docs/MODEL_COMPATIBILITY.md`
- `pyproject.toml`
- `src/verirepo/__init__.py`
- `src/verirepo/application/service.py`
- `src/verirepo/cli.py`
- `src/verirepo/config.py`
- `src/verirepo/providers/ollama.py`
- `src/verirepo/repair/__init__.py`
- `src/verirepo/repair/backend.py`
- `src/verirepo/repair/contracts.py`
- `src/verirepo/repair/issue_intake.py`
- `src/verirepo/repair/prompts.py`
- `src/verirepo/repair/schemas.py`
- `src/verirepo/repair/service.py`
- `src/verirepo/repair/validation.py`
- `src/verirepo/reporting/__init__.py`
- `src/verirepo/reporting/planning.py`
- `src/verirepo/reporting/planning_json.py`
- `tests/unit/providers/__init__.py`
- `tests/unit/providers/test_ollama_planning_compat.py`
- `tests/unit/repair/__init__.py`
- `tests/unit/repair/test_issue_intake.py`
- `tests/unit/repair/test_reporting.py`
- `tests/unit/repair/test_schemas.py`
- `tests/unit/repair/test_service.py`
- `tests/unit/repair/test_validation.py`
- `tests/unit/test_application.py`
- `tests/unit/test_cli.py`
- `tests/unit/test_ollama_provider.py`
- `uv.lock`

## Remaining limitations and blockers

1. No installed local Ollama model produced a certified live `plan_ready` result for Milestone 2 on this workstation.
2. `qwen3.5:9b` now installs and passes `doctor`, but real planning prompts still fail too often to claim runtime certification.
3. `qwen2.5:3b` is the safest free local profile here, but it repeatedly exhausts the planning budget instead of producing a validated plan.
4. The planning system is still analysis-only by design. It does not reproduce issues, run repository tests, apply patches, or verify fixes.

## Bottom line

Milestone 2 is integrated, test-clean, typed, security-clean, packaged, installable, and operationally safe.

The remaining open item is **live planning quality**: the current local models on this workstation still do not reliably produce a validated `plan_ready` result, so the runtime certification portion is honest but not fully green yet.