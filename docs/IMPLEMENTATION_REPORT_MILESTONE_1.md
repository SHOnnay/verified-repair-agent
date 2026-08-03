# Implementation Report — Milestone 1 Live Runtime Fix

## Scope

This report covers:

- ZIP import and baseline certification already completed on `main` and `certify/milestone-1-local-model`;
- the live Ollama runtime compatibility fix implemented on `fix/ollama-structured-output-compat`;
- current branch validation, packaging, security checks, clean-install checks, and live local-model runs.

## Repository state

- Repository: `https://github.com/SHOnnay/verified-repair-agent`
- Baseline commit on `main`: `cafe402acc64cc0d518576eafb4f696aacfe3d2c`
- Certification base commit: `a7d7a9ad8bd627b6eaeecd13da467d597281c9f7`
- Fix branch: `fix/ollama-structured-output-compat`

## Workstation and runtime

- macOS: `26.5.2` (`25F84`)
- Architecture: `arm64`
- Hardware: Apple M1
- RAM: `17179869184` bytes (`16 GiB`)
- Free disk on `/`: `255 GiB`
- Supported Python from project config: `>=3.11`
- Python used for validation: `3.11.4`
- uv: `0.11.29`
- Ollama: `0.31.1`
- Default configured provider: `ollama`
- Default configured model: `qwen3.5:9b`
- Default configured endpoint: `http://127.0.0.1:11434`

## Research findings recorded before modification

### Python packaging

Official PyPA guidance confirms the current `pyproject.toml` approach is correct:

- `[build-system]` is required;
- `[project]` is the preferred metadata surface;
- `[project.scripts]` is the correct CLI entrypoint surface;
- `requires-python` should declare the supported floor.

Source: <https://packaging.python.org/en/latest/guides/writing-pyproject-toml/>

### uv

Official uv documentation confirms:

- `uv.lock` belongs beside `pyproject.toml`;
- `uv.lock` should be committed;
- `uv sync --locked` is the correct reproducible install path once a lock exists;
- `.venv` is uv-managed project state and should not be committed.

Sources:

- <https://docs.astral.sh/uv/>
- <https://docs.astral.sh/uv/concepts/projects/layout/>

### Ruff

Official Ruff documentation confirms formatter and linter configuration belongs in project config and can be enforced directly in CI.

Source: <https://docs.astral.sh/ruff/>

### mypy

Official mypy documentation confirms:

- `pyproject.toml` configuration is supported;
- `strict = true` is a supported aggregate mode;
- configuration precedence is explicit and non-merging.

Sources:

- <https://mypy.readthedocs.io/en/stable/>
- <https://mypy.readthedocs.io/en/stable/config_file.html>

### Bandit

Official Bandit documentation confirms:

- `pyproject.toml` configuration is supported;
- TOML config must be passed explicitly with `-c pyproject.toml`;
- `bandit[toml]` is the correct install mode for TOML-backed config.

Sources:

- <https://bandit.readthedocs.io/en/latest/config.html>
- <https://bandit.readthedocs.io/en/latest/start.html>

### Ollama API, structured output, and tool calling

Official Ollama documentation confirms:

- `/api/chat` is the structured generation endpoint used here;
- `format: "json"` requests JSON mode;
- passing a JSON schema in `format` is the supported structured-output path;
- Ollama recommends also repeating the schema in the prompt for better adherence;
- tool calling is a separate capability and produces vendor-style `tool_calls` structures.

Sources:

- <https://docs.ollama.com/api>
- <https://docs.ollama.com/capabilities/structured-outputs>
- <https://docs.ollama.com/capabilities/tool-calling>

### Configured default local model

Official Ollama library metadata for `qwen3.5:9b` indicates:

- download size is about `6.6 GB`;
- advertised context window is `256K`;
- model metadata context length is `262144` tokens;
- practical usable context still depends on local memory/VRAM.

### GitHub Actions

Official GitHub Actions documentation confirms:

- workflow files belong under `.github/workflows`;
- workflow syntax is YAML-based and stable;
- filters, permissions, and concurrency should be defined explicitly.

Sources:

- <https://docs.github.com/en/actions>
- <https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax>

## Root cause of the live runtime failure

Ollama `0.31.1` accepted small native schemas but rejected VeriRepo's exact native action and grounded-response schemas when the generated grammar contained large repetition counts.

Direct reproducer work confirmed:

- a trivial flat schema succeeded;
- the current `ModelAgentDecision` schema failed;
- the current `ModelGroundedResponse` schema failed;
- the failure threshold tracks large `maxLength` values such as `2000+`.

The decisive server-log evidence was:

```text
parse: error parsing grammar: number of repetitions exceeds sane defaults, please reduce the number of repetitions
answer-text ::= "\"" char{1,16000} "\""
failed to parse grammar
srv    send_error: task id = 13, error: Failed to initialize samplers: failed to parse grammar
```

This explains why small native probes worked while the real exact schemas failed.

## Compatibility strategy implemented

The Ollama backend now uses two safe structured-response modes:

1. **Native schema mode**
   - run a small native-schema probe;
   - run the exact-schema probe for the requested response model;
   - use native schema mode only if the exact probe succeeds.

2. **Validated JSON fallback mode**
   - request `format: "json"`;
   - repeat the response contract in the prompt;
   - parse exactly one JSON object;
   - reject trailing non-JSON content;
   - validate locally with the existing Pydantic model;
   - allow at most one repair attempt;
   - never execute an invalid action.

`verirepo doctor` now reports:

- native schema supported or rejected;
- validated JSON fallback supported or rejected;
- selected runtime mode;
- probe details for both paths.

## Implementation changes

### Runtime behavior

- added runtime-mode negotiation to the Ollama backend;
- added exact native-schema probes for action and grounded-response contracts;
- added validated JSON fallback generation with exact-one-object parsing;
- added one bounded repair attempt for malformed or schema-invalid fallback output;
- strengthened prompt guards against `tool_calls`, wrapper objects, and prompt-state echoing;
- improved error flattening for nested Ollama error payloads;
- stopped gating actual fallback generation on a synthetic fallback probe inside normal request flow.

### Diagnostics

- extended `ProviderHealth` to expose native/fallback support and selected runtime mode;
- updated `verirepo doctor` to print those fields;
- made readiness mean a real structured-output round trip, not only reachability.

### Tests

Added or updated regression coverage for:

- native schema success;
- native grammar failure followed by safe fallback;
- malformed JSON rejection;
- schema-invalid action rejection;
- trailing-content rejection;
- oversized response rejection;
- doctor reporting selected runtime mode.

## Dependency versions used for current validation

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

## Validation commands performed

```text
sw_vers
sysctl -n hw.memsize
df -h /
python3 --version
uv --version
ollama --version
ollama list
uv run pytest --cov=verirepo --cov-report=term-missing --cov-branch
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run bandit -r src/verirepo -c pyproject.toml
uv run python -m build
python3 -m venv <temp>/verified-repair-agent-fix-wheel-venv
<temp>/verified-repair-agent-fix-wheel-venv/bin/pip install --upgrade pip
<temp>/verified-repair-agent-fix-wheel-venv/bin/pip install dist/verirepo-0.3.0.dev0-py3-none-any.whl
<temp>/verified-repair-agent-fix-wheel-venv/bin/verirepo --help
<temp>/verified-repair-agent-fix-wheel-venv/bin/verirepo doctor
VERIREPO_PROVIDER_TIMEOUT_MS=180000 VERIREPO_OLLAMA_MODEL=qwen2.5:3b <temp>/verified-repair-agent-fix-wheel-venv/bin/verirepo doctor
VERIREPO_PROVIDER_TIMEOUT_MS=180000 VERIREPO_OLLAMA_MODEL=qwen2.5:3b <temp>/verified-repair-agent-fix-wheel-venv/bin/verirepo analyze https://github.com/pallets/itsdangerous
VERIREPO_PROVIDER_TIMEOUT_MS=180000 VERIREPO_OLLAMA_MODEL=qwen2.5:3b <temp>/verified-repair-agent-fix-wheel-venv/bin/verirepo investigate https://github.com/pallets/itsdangerous "Where is the signer implementation and what file should a maintainer read first?"
VERIREPO_PROVIDER_TIMEOUT_MS=180000 VERIREPO_OLLAMA_MODEL=phi3.5:3.8b uv run verirepo doctor
VERIREPO_PROVIDER_TIMEOUT_MS=180000 VERIREPO_OLLAMA_MODEL=phi3.5:3.8b uv run verirepo analyze https://github.com/pallets/itsdangerous
<temp>/verified-repair-agent-fix-wheel-venv/bin/python - <<PY
from verirepo.providers.ollama import validate_ollama_base_url
...
PY
```

## Validation results

### Tests and coverage

- `uv run pytest --cov=verirepo --cov-report=term-missing --cov-branch`: passed
- total tests: `139 passed`
- combined line/branch coverage: `81.83%`
- configured coverage floor (`80%`) passed

### Ruff

- `uv run ruff format --check .`: passed
- `uv run ruff check .`: passed

### mypy

- `uv run mypy src`: passed with no issues in 42 source files

### Bandit

- `uv run bandit -r src/verirepo -c pyproject.toml`: passed with no issues identified

### Build

- source distribution build: passed
- wheel build: passed

### Clean wheel install

- second clean virtual environment created successfully
- built wheel installed successfully
- installed CLI started successfully via `verirepo --help`

## Live provider diagnostics

### Default configured model

Default local mode still requires no hosted key. The installed CLI failed only because the default local model is absent:

```text
Error: Ollama request failed: model 'qwen3.5:9b' not found
```

That confirms default local mode does **not** require a Gemini key or any other hosted-provider key.

### `qwen2.5:3b` doctor output

```text
Provider: ollama
Model: qwen2.5:3b
Ready: yes
Detail: Structured round-trip probe succeeded.
Endpoint: http://127.0.0.1:11434
Provider version: 0.31.1
Parameter size: 3.1B
Quantization: Q4_K_M
Model context: 32768
Native schema supported: yes
Validated JSON fallback supported: yes
Selected runtime mode: validated_json_fallback
```

### `phi3.5:3.8b` doctor output

```text
Provider: ollama
Model: phi3.5:3.8b
Ready: yes
Detail: Structured round-trip probe succeeded.
Endpoint: http://127.0.0.1:11434
Provider version: 0.31.1
Parameter size: 3.8B
Quantization: Q4_0
Model context: 131072
Native schema supported: yes
Validated JSON fallback supported: yes
Selected runtime mode: validated_json_fallback
```

## Live local-model results

### Installed local models discovered

- `phi3.5:3.8b` (`2.2 GB`)
- `qwen2.5:3b` (`1.9 GB`)
- `llama3.2:1b` (`1.3 GB`)

### `analyze` live result

Real command:

```text
VERIREPO_PROVIDER_TIMEOUT_MS=180000 VERIREPO_OLLAMA_MODEL=qwen2.5:3b verirepo analyze https://github.com/pallets/itsdangerous
```

Observed outcome:

- clone and scan completed successfully;
- structured generation completed in validated JSON fallback mode;
- final citation passed deterministic validation;
- answer summary: `The signer implementation is in src/itsdangerous/signer.py.`;
- validated evidence window: `src/itsdangerous/signer.py:21-30`.

This proves the live structured protocol now completes on an installed free local model.

### `investigate` live result

Real command:

```text
VERIREPO_PROVIDER_TIMEOUT_MS=180000 VERIREPO_OLLAMA_MODEL=qwen2.5:3b verirepo investigate https://github.com/pallets/itsdangerous "Where is the signer implementation and what file should a maintainer read first?"
```

Observed outcome:

- command completed and returned an auditable tool trace;
- step 1 selected `find_symbol` with `query=Signer`;
- step 1 returned 5 bounded evidence chunks including `src/itsdangerous/signer.py` ranges;
- repeated identical successful calls were blocked deterministically;
- final report stopped safely at `step_budget_exhausted` instead of fabricating an answer.

This satisfies the bounded agent-loop requirement while preserving safety.

### Additional model result

`phi3.5:3.8b` also passed `doctor` in validated JSON fallback mode and completed the live `analyze` command successfully.

## Security and compatibility confirmations

The current branch confirms all of the following:

- malformed or schema-invalid model output is rejected safely;
- invalid model actions do not reach a tool executor;
- trailing non-JSON content is rejected;
- remote Ollama endpoints are rejected unless explicitly enabled;
- default local mode requires no Gemini or hosted-provider key;
- sensitive configuration values remain redacted in provider/logging paths;
- loopback-only Ollama remains the default boundary.

Evidence sources include:

- full passing suite, especially `tests/unit/test_ollama_provider.py`;
- `tests/unit/test_config_and_logging.py`;
- direct wheel-env remote-endpoint rejection check;
- live `doctor`, `analyze`, and `investigate` runs.

## Changed files on this fix branch

- `README.md`
- `SECURITY.md`
- `docs/IMPLEMENTATION_REPORT_MILESTONE_1.md`
- `docs/MILESTONE_1_LOCAL_MODEL_LAYER.md`
- `docs/MODEL_COMPATIBILITY.md`
- `src/verirepo/cli.py`
- `src/verirepo/providers/base.py`
- `src/verirepo/providers/ollama.py`
- `tests/unit/test_cli.py`
- `tests/unit/test_ollama_provider.py`

## Remaining limitations

1. The configured default model `qwen3.5:9b` is still not installed locally.
2. Pulling that model is a large download (about `6.6 GB`) and was not started automatically.
3. Installed smaller free models currently require `validated_json_fallback` rather than exact native-schema mode for VeriRepo's full contracts.
4. Live answer quality is still limited: the successful `analyze` result is narrower than an ideal architecture report.
5. The current `investigate` run remains safe and auditable but does not yet finish with a grounded answer on the demo repository.
6. `llama3.2:1b` remains untested for milestone acceptance.

## Conclusion

The live-runtime blocker was not a generic Ollama outage. It was a reproducible native-schema grammar incompatibility in Ollama `0.31.1` triggered by VeriRepo's large exact schema constraints.

That blocker is now mitigated safely.

Current branch status is:

- full automated certification suite: green;
- build and clean install: green;
- doctor on installed free local models: green;
- live `analyze` on an installed free local model: green;
- live bounded `investigate` loop on an installed free local model: green for safety/trace, still limited in answer quality.
