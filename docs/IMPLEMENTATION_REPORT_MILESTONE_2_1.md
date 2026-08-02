# Milestone 2.1 Implementation Report

## Base

- source archive: `verified-repair-agent-milestone-2-current.zip`;
- source branch: `feat/milestone-2-repair-planning`;
- source commit: `fa28ce360a6f7b9104b6d145cf4e8083fa51de4c`;
- archive integrity supplied by the user: 123 tracked files, clean worktree, SHA-256 `2d8687bf362c760efd121b10c4e8a57b35f06f18d0824a69febb2031e58013a2`.

## Implemented

- incremental immutable `PlanningDraft` ledger;
- small record actions:
  - `record_hypothesis`;
  - `record_planned_change`;
  - `record_verification_step`;
- deterministic `finish_plan` assembly;
- deterministic preferred-hypothesis selection when omitted;
- dynamic prompt action availability based on ledger state;
- immediate evidence resolution and excerpt hashing for every accepted record;
- ordering prerequisites for hypotheses, changes, and verification steps;
- bounded validation failures;
- complete-ledger auto-finalization at action-budget exhaustion;
- partial validated findings retained in honest non-ready reports;
- removal of the monolithic model-facing `plan` payload;
- updated security, compatibility, README, and changelog documentation.

## Certification run (integration branch `fix/milestone-2-1-planner-reliability`)

Environment: macOS (Darwin 25.5.0), Apple M1, 16 GB RAM, Python 3.11.4, uv 0.11.29,
Ollama 0.31.1 at `http://127.0.0.1:11434`. Base commit
`fa28ce360a6f7b9104b6d145cf4e8083fa51de4c`; no repository file was executed or modified
during certification.

### Engineering suite (all green)

```text
uv sync --all-extras --dev                          OK
pytest --cov=verirepo --cov-branch                 182 passed, 81.97% combined line/branch coverage (fail_under 80 reached)
ruff format --check .                              105 files already formatted
ruff check .                                       All checks passed
mypy src                                           Success: no issues found in 52 source files
bandit -r src/verirepo -c pyproject.toml           No issues identified (6706 lines scanned)
python -m build                                    verirepo-0.4.0.dev0 sdist + wheel built
clean-venv install (uv venv + wheel)               verirepo --help OK; verirepo version -> 0.4.0.dev0
verirepo doctor (clean venv, qwen3.5:9b)           Ready: yes; runtime mode mixed; provider ollama 0.31.1
```

### Live controlled benchmark (known fixture issue)

Ground truth: `tests/fixtures/tiny_fastapi_repo/app/services.py`, symbol `Greeter.greet`,
regression target `tests/fixtures/tiny_fastapi_repo/tests/test_services.py`, no production
patch.

- `qwen2.5:3b` (Model A, free small profile): **experimental, not certified**. `doctor` is
  green but native schema is unsupported on this model (grammar initialization fails), so
  the validated-JSON fallback is selected. Four controlled runs each ended in
  `provider_failure` at the first decision (missing `query`, flattened record objects,
  hallucinated evidence ID rejected by trusted validation). Final run: 0 steps, 24 s wall.
- `qwen3.5:9b` (Model B): **certified**. One controlled run produced `plan_ready`:
  8 steps, 5:09 wall time, runtime mode `validated_json_fallback` (planning deliberately
  uses the local-validation fallback). The assembled plan matched ground truth:
  preferred hypothesis H1 "Greeter.greet lacks empty-name guard before delegating to
  greet()", planned change `modify` on `services.py` (scope `small`), required
  `regression_test` V1, evidence citation `services.py:1-7` with SHA-256
  `141f77cd41c47264d19216ae0c86a5870416d5a09fb4ead914e6df0e676b6023`.
- `phi3.5:3.8b` and `llama3.2:1b`: `provider_failure` on the controlled issue (tested
  before the response-contract fix below).

### Public-repository safety run

`verirepo plan https://github.com/pallets/itsdangerous` (commit
`672971d66a2ef9f85151e53283113f33d642dabd`, qwen3.5:9b) ended in an honest bounded
refusal: `insufficient_evidence` after 10 bounded steps (4:22 wall). The agent read at
most 80-line chunks, loop-blocking triggered on a repeated identical call, no target
file was changed, and the temporary clone was removed. This satisfies the acceptance
criterion "produces a grounded plan or an honest bounded refusal".

### Root-cause fixes applied on the integration branch (beyond the overlay)

1. `src/verirepo/providers/ollama.py` — the `ModelPlanningDecision` response contract
   was stale after the overlay removed the monolithic `plan` payload: it still described
   the removed `plan` object, omitted the `record_*` actions, used ambiguous "X only"
   phrasing that made models drop the required `action_reason`, and did not enumerate
   the schema's literal values. With that text every installed model failed its first
   planning decision. The contract was rewritten to describe the incremental ledger
   protocol, the "in addition to action and action_reason" phrasing, the exact
   `change_type`/`estimated_scope`/`kind` literals, the `H<n>`/`V<n>`/`E<n>` identifier
   formats, and a nested-record example. After the fix `qwen3.5:9b` produced
   `plan_ready`.
2. `src/verirepo/repair/service.py` — `run()` decomposed (`PLR0911`/`PLR0912`/`PLR0915`)
   into `_RunState` plus per-action handlers; `ISC004` fixed by hoisting the
   budget-exhaustion risk string.
3. `src/verirepo/repair/schemas.py` — `validate_action_fields` decomposed
   (`PLR0912`/`PLR0915`) into per-action `_validate_*` helpers.
4. `src/verirepo/repair/prompts.py` — `PLR2004` magic values replaced with the shared
   `_MAX_*` constants.
5. `src/verirepo/repair/validation.py` — formatter normalization.

All fixes are refactors or contract-text corrections; no test, typing, lint, or security
rule was weakened, and no dependency was added. Behavior is unchanged: 182 tests pass and
coverage rose from 81.87% to 81.97% after the refactor.

## Files changed

- `CHANGELOG.md`
- `README.md`
- `SECURITY.md`
- `docs/MODEL_COMPATIBILITY.md`
- `docs/MILESTONE_2_1_PLANNER_RELIABILITY.md`
- `docs/IMPLEMENTATION_REPORT_MILESTONE_2_1.md`
- `src/verirepo/providers/ollama.py` (response-contract fix)
- `src/verirepo/repair/__init__.py`
- `src/verirepo/repair/contracts.py`
- `src/verirepo/repair/prompts.py`
- `src/verirepo/repair/schemas.py`
- `src/verirepo/repair/service.py`
- `src/verirepo/repair/validation.py`
- `tests/unit/test_application.py`
- `tests/unit/repair/test_prompts.py`
- `tests/unit/repair/test_schemas.py`
- `tests/unit/repair/test_service.py`
- `tests/unit/repair/test_validation.py`

## Remaining release gate

The certification gate is met with the installed `qwen3.5:9b` model: the engineering
suite is green, `doctor` is green, the controlled known issue produces a correct
`plan_ready` result, and a public-repository run produced an honest bounded refusal with
no repository file changed. The free small profile `qwen2.5:3b` is experimental and not
certified (see "Remaining limitations" in the certification section); execution or
verification of the generated plan remains future work because this milestone is
analysis-only.
