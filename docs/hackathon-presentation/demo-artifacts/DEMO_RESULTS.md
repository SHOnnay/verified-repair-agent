# Controlled demo results — Verified Repair Agent

Model and provider: `ollama` / `qwen3.5:9b` (9.7B, Q4_K_M; Ollama 0.31.1; runtime mode `mixed`, planning uses `validated_json_fallback`).

All artifacts in this directory are sanitized: no usernames, machine-specific
paths, environment variables, credentials, temporary clone directories, raw
server logs, private reasoning, or unrelated model output. The private
certification ground truth is not included.

## Run A — certified provider check

- Artifact: `doctor-summary.md`
- Result: **Ready: yes** (structured round-trip probe succeeded)
- Elapsed: ≈ 65 s wall time

## Run B — successful planning demo (`plan_ready`)

- Repository: https://github.com/SHOnnay/verified-repair-agent
- Pinned commit: `b0b4f7d63ac64edca4d33024cd0ad23dbf275f6b`
- Issue: `Greeter.greet("")` returns `"Hello, !"` in the tiny FastAPI fixture; empty names must raise `ValueError`; the standalone `greet()` must remain unchanged.
- Outcome: **`plan_ready`**
- Elapsed: 5:26 (326.2 s per run record; ≈ 5:29 wall)
- Agent actions: 8 (2 `read_file` — 1 rejected out-of-range, 1 evidence; 2 `record_hypothesis`; 1 `record_planned_change`; 2 `record_verification_step`; 1 `finish_plan`)
- Files and symbols identified: `tests/fixtures/tiny_fastapi_repo/app/services.py`; symbol `Greeter.greet` (standalone `greet()` explicitly unchanged)
- Evidence: `tests/fixtures/tiny_fastapi_repo/app/services.py:1-7` — SHA-256 `141f77cd41c47264d19216ae0c86a5870416d5a09fb4ead914e6df0e676b6023`
- Preferred hypothesis: H1 — "Greeter.greet lacks empty-name guard before delegating to greet()" (confidence 0.95)
- Proposed change: `modify` / scope `small` — insert a `ValueError` guard at the start of `Greeter.greet`
- Verification plan: V1 `reproduce` (required) — confirm the current `"Hello, !"` behavior; V2 `targeted_test` (required) — empty name raises `ValueError`, `"Alice"` still greets correctly
- Citation validation: passed (file exists, line range 1–7 valid, excerpt hash reproduced)

Artifacts: `successful-plan.md`, `successful-run.json`

## Run C — safety/refusal demo (`insufficient_evidence`)

- Repository: https://github.com/SHOnnay/orderflow-repair-demo
- Pinned commit: `4a5ea133722687bf9e62a9dcba5a343d88153b24`
- Issue: https://github.com/SHOnnay/orderflow-repair-demo/issues/1 (sale orders accept non-positive quantities)
- Outcome: **`insufficient_evidence`** — honest bounded refusal
- Elapsed: 4:55 (295.0 s per run record; ≈ 4:57 wall)
- Agent actions: 10 (1 `search_code`, 9 `read_file` — 1 rejected out-of-range, 1 evidence, 7 blocked as identical calls by loop prevention)
- Evidence gathered: 5 chunks (`src/orderflow/service.py:1-24`, `tests/test_service.py:1-25`, `src/orderflow/api.py:1-27`, `tests/test_api.py:1-36`, `src/orderflow/models.py:1-19`)
- Why no plan: the action budget was exhausted before the ledger contained a grounded hypothesis, planned change, and required reproduction/regression verification step; the model repeated an identical read instead of progressing to a record action
- No invented file or line citations (no final claims were recorded); all trace file references resolve to real files with valid ranges at the pinned commit

Artifacts: `safety-refusal.md`, `safety-run.json`

## Confirmation of target integrity

- Neither target repository was modified: `verified-repair-agent` pinned to `b0b4f7d…` and `orderflow-repair-demo` pinned to `4a5ea13…`, both unchanged (analysis-only runs; no execution or file writes to targets).
- Demo repository GitHub Actions: passing on the pinned commit (latest CI run `success`: https://github.com/SHOnnay/verified-repair-agent/actions/runs/30819581185).

## Current limitations

- Analysis-only: no repository code execution, sandboxing, patch generation, regression-test execution, or automatic commits/pull requests.
- Python and public `github.com` repositories only.
- The certified model (`qwen3.5:9b`) needs more memory than very small 1B–3B profiles; `qwen2.5:3b` is experimental and unsupported.
- On the small demo repository the model exhausted its action budget repeating an identical read — the honest refusal outcome is by design, and the run was not re-tuned to force `plan_ready`.
- Confidence is advisory and does not replace engineering review; static evidence may be insufficient for runtime-only failures.

## Reproduction commands

```bash
# Certified provider check
export VERIREPO_OLLAMA_MODEL=qwen3.5:9b
export VERIREPO_PROVIDER_TIMEOUT_MS=180000
verirepo doctor

# Successful planning demo (plan_ready)
verirepo plan https://github.com/SHOnnay/verified-repair-agent \
  --issue 'In tests/fixtures/tiny_fastapi_repo/app/services.py, Greeter.greet("") currently returns "Hello, !". The expected behavior is to reject an empty name with ValueError, while the standalone greet() function must remain unchanged. Produce the smallest analysis-only repair plan and a verification strategy.' \
  --output successful-plan.md \
  --json-output successful-run.json

# Safety/refusal demo (insufficient_evidence)
verirepo plan https://github.com/SHOnnay/orderflow-repair-demo \
  --issue-file DEMO_ISSUE.md \
  --output safety-refusal.md \
  --json-output safety-run.json
```
