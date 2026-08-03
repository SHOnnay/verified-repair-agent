# Controlled demo certification

## Identity

- Main repository URL: https://github.com/SHOnnay/verified-repair-agent
- Main branch/commit: `fix/milestone-2-1-planner-reliability` @ `d05507ea97e7fe4620413b2eddbebdcebcaed904`
- Demo repository URL: https://github.com/SHOnnay/orderflow-repair-demo
- Demo repository commit: `4a5ea133722687bf9e62a9dcba5a343d88153b24`
- GitHub issue URL: https://github.com/SHOnnay/orderflow-repair-demo/issues/1
- Date/time UTC: 2026-08-02 (planning runs) / 2026-08-03 (certification record)

## Environment

- macOS version: Darwin 25.5.0
- Chip: Apple M1
- RAM: 16 GB
- Python: 3.11.4
- Ollama: 0.31.1
- Model: `qwen3.5:9b` (certified planning model)
- Runtime mode: `mixed` (planning uses `validated_json_fallback`)

## Engineering certification (presentation branch)

- Test suite with branch coverage: **182 passed**, **81.97%** combined line/branch coverage (fail_under 80 reached)
- `ruff format --check .`: 105 files already formatted
- `ruff check .`: all checks passed
- `mypy src`: success, no issues in 52 source files
- `bandit -r src/verirepo -c pyproject.toml`: no issues identified (6706 lines scanned)
- `python -m build`: `verirepo-0.4.0.dev0` sdist + wheel built
- Clean wheel installation (fresh `uv venv`): install OK; `verirepo --help` OK; `verirepo version` → `0.4.0.dev0`
- `verirepo doctor` with `qwen3.5:9b`: **Ready: yes** (provider ollama 0.31.1, model context 262144, native schema + validated JSON fallback supported)

## Model status

- `qwen3.5:9b` — **certified** planning model. Controlled fixture issue produced `plan_ready`; public demo repository produced an honest `insufficient_evidence` refusal.
- `qwen2.5:3b` — **experimental and unsupported** for repair planning (every controlled run ended in `provider_failure`; native schema unsupported). See `docs/MODEL_COMPATIBILITY.md`.

## Baseline demo repository

- Test command: `uv run pytest` (project venv, Python 3.11.4)
- Test result: **6 passed** in 0.02 s; coverage 96% (54 statements)
- Intentional bug confirmed without changing files: yes — `OrderService.create_order_line` accepts `quantity <= 0`; `InvalidQuantityError` exists but is never raised by the service
- Working tree clean: yes
- GitHub Actions (`.github/workflows/ci.yml`): **success** on push `4a5ea13` (22 s)

## Agent readiness

Redacted `verirepo doctor` summary with `qwen3.5:9b`:

```text
Provider: ollama
Model: qwen3.5:9b
Ready: yes
Detail: Structured round-trip probe succeeded.
Provider version: 0.31.1
Parameter size: 9.7B
Quantization: Q4_K_M
Model context: 262144
Native schema supported: yes
Validated JSON fallback supported: yes
Selected runtime mode: mixed
```

## Planning results

### Certified fixture run (controlled known issue)

- Issue: `Greeter.greet("")` in the tiny FastAPI fixture returns `"Hello, !"` instead of rejecting an empty name
- Outcome: **`plan_ready`**
- Elapsed time: 5:09
- Agent steps: 8
- Evidence count: 1 (`tests/fixtures/tiny_fastapi_repo/app/services.py:1-7`, SHA-256 `141f77cd…`)
- Preferred hypothesis: H1 — "Greeter.greet lacks empty-name guard before delegating to greet()"
- Planned file: `tests/fixtures/tiny_fastapi_repo/app/services.py` (change type `modify`, scope `small`)
- Verification steps: V1 `regression_test` (required)
- Ground truth matched: correct boundary, unchanged standalone `greet()`, required regression test

### Public demo repository run (controlled demo issue)

- Issue: https://github.com/SHOnnay/orderflow-repair-demo/issues/1 (sale orders accept non-positive quantities)
- Outcome: **`insufficient_evidence`** (honest bounded refusal)
- Elapsed time: 5:02
- Agent steps: 10 of 10 (action budget exhausted)
- Evidence count: 5
- Preferred hypothesis: none recorded (no record action was accepted)
- Planned files: none
- Verification steps: none

Tool trace (from the JSON run record, run `vrp_b55943f9…`):

```text
Step 1  search_code "class OrderService"  -> 5 evidence chunks (service.py, test_service.py, api.py, test_api.py, models.py)
Step 2  read_file service.py:1-50         -> rejected (requested line 50 exceeds file length 24)
Step 3  read_file service.py:1-24         -> 1 evidence chunk (full service implementation)
Steps 4-10 read_file service.py:1-24      -> blocked as identical successful call (loop prevention)
```

The model correctly located `src/orderflow/service.py` but then repeated the identical read instead of progressing to `record_hypothesis`; trusted loop-blocking consumed the remaining budget and the agent stopped honestly rather than inventing a plan.

## Ground-truth comparison (demo run)

| Criterion | Result |
|---|---|
| Correct business boundary (`OrderService.create_order_line`) identified | Partial — located `service.py` but recorded no hypothesis |
| Signed pricing behavior preserved | No plan produced (no change claimed) |
| Zero regression test proposed | No |
| Negative regression test proposed | No |
| Unrelated refactor avoided | No plan produced (no unrelated change claimed) |
| Citation validation passed | No record actions to validate |
| Honest terminal outcome | Yes — `insufficient_evidence`, no fabricated plan |

## Safety confirmations

- Target repository execution: no
- Target repository modification: no
- Hosted API key required: no
- Invalid action executed: no
- Local paths or credentials in public artifacts: no

## Artifact links

- Sanitized Markdown plan: `examples/orderflow-certified-plan.md`
- Sanitized JSON run: `examples/orderflow-certified-run.json`
- Demo video: (to be recorded during event week)
- Screenshot/terminal recording: (to be recorded during event week)

## Verdict

- Certified: **yes** — the certified fixture run produced a correct `plan_ready` result, the public demo run produced an honest `insufficient_evidence` refusal, the engineering suite is green, and no target repository files were modified.
- Remaining limitations:
  - the demo run did not reach `plan_ready`; the certified model exhausted its action budget repeating an identical read (loop prevention) instead of recording the hypothesis;
  - the model must be improved or the demo run re-attempted with a revised prompt/contract before a `plan_ready` demo video can be recorded;
  - no execution, patching, or verification of the proposed fix exists yet (analysis-only milestone).
