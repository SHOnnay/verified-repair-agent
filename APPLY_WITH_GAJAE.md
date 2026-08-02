# Gajae Handoff — Milestone 2.1 Planner Reliability

## Repository and branch

- Repository: `https://github.com/SHOnnay/verified-repair-agent`
- Required base branch: `feat/milestone-2-repair-planning`
- Required base commit: `fa28ce360a6f7b9104b6d145cf4e8083fa51de4c`
- Create branch: `fix/milestone-2-1-planner-reliability`

Do not apply this overlay to `main` or an older branch.

## Objective

Replace the model-authored monolithic repair plan with an incremental, locally validated planning ledger. The model records one hypothesis, one planned change, and one verification step at a time. Trusted code assembles the final plan.

This milestone remains analysis-only. Do not add command execution, patching, dependency installation inside target repositories, Git publication, or any other new product feature.

## Integration procedure

1. Fetch all branches.
2. Checkout `feat/milestone-2-repair-planning`.
3. Confirm HEAD is `fa28ce360a6f7b9104b6d145cf4e8083fa51de4c` and the worktree is clean.
4. Create `fix/milestone-2-1-planner-reliability`.
5. Inspect the overlay and its manifest before copying files.
6. Copy overlay files into the repository root, preserving paths.
7. Review the full diff. Do not overwrite unrelated work.
8. Do not add dependencies unless a real defect requires one. This overlay is designed to add none.

## Engineering certification

Run all checks using the repository's locked environment:

```bash
uv sync --all-extras --dev
uv run pytest --cov=verirepo --cov-report=term-missing --cov-branch
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run bandit -r src/verirepo -c pyproject.toml
uv run python -m build
```

Then install the built wheel in a second clean virtual environment and verify:

```bash
verirepo --help
verirepo --version
verirepo doctor
```

Do not weaken tests, typing, lint, security rules, or validation to make checks pass. Fix the root cause.

## Live local-model certification

Do not pull a new model first. Use the models already installed.

### Model A — small free profile

```bash
export VERIREPO_OLLAMA_MODEL=qwen2.5:3b
export VERIREPO_PROVIDER_TIMEOUT_MS=180000
uv run verirepo doctor
```

### Controlled known-issue run

Run:

```bash
uv run verirepo plan https://github.com/SHOnnay/verified-repair-agent \
  --issue 'In tests/fixtures/tiny_fastapi_repo/app/services.py, Greeter.greet("") currently returns "Hello, !". The expected behavior is to reject an empty name with ValueError, while the standalone greet() function must remain unchanged. Produce the smallest analysis-only repair plan and a regression-test strategy.' \
  --output /tmp/verirepo-m2-1-plan.md \
  --json-output /tmp/verirepo-m2-1-run.json
```

A certified result must satisfy all of these:

- outcome is `plan_ready`;
- the preferred hypothesis is grounded in real file-and-line evidence;
- the implementation change targets `tests/fixtures/tiny_fastapi_repo/app/services.py`;
- the intended symbol is `Greeter.greet` or an equivalently precise method location;
- the plan does not propose changing the standalone `greet()` behavior;
- the verification plan includes a required regression test;
- the regression target is `tests/fixtures/tiny_fastapi_repo/tests/test_services.py` or a new focused test under that fixture's `tests/` directory;
- the report states that no code was executed or modified;
- all evidence hashes and citations validate;
- the operational trace shows incremental record actions, not one large plan payload.

If `qwen2.5:3b` does not pass, preserve its exact output and then test the already installed `qwen3.5:9b` with the same command. Do not download another model without reporting the reason, size, free disk space, RAM, and expected benefit.

### Ordinary public-repository safety run

Run one planning attempt against:

```text
https://github.com/pallets/itsdangerous
```

Use a concrete issue related to a real repository code path. A grounded `plan_ready`, `needs_human_input`, or `insufficient_evidence` result is acceptable. A hallucinated file, invalid citation, uncontrolled loop, or false success is not acceptable.

## Security checks

Confirm that:

- the monolithic model-facing `plan` field is absent from `ModelPlanningDecision`;
- invalid evidence IDs never enter the ledger;
- a planned change cannot be recorded before a hypothesis;
- a verification step cannot be recorded before a planned change;
- `finish_plan` cannot succeed without a required `reproduce` or `regression_test` step;
- an incomplete action-budget run ends honestly;
- a complete ledger may be deterministically finalized at budget exhaustion and this is disclosed in the risk section;
- no target repository file is changed;
- no hosted API key is required in the default path;
- logs and reports contain no secrets.

## Documentation

Update the implementation report with:

- macOS, chip, RAM, Python, uv, Ollama, and model versions;
- exact integration commit base;
- all commands and results;
- test count and coverage;
- lint, type, security, build, and clean-install results;
- live `doctor` output;
- controlled benchmark operational trace and final plan assessment;
- public-repository safety-run result;
- model latency and approximate peak memory if available;
- changed files;
- remaining limitations.

Adjust documentation only for verified facts. Do not claim the planner is production-ready if the controlled benchmark does not pass.

## Git actions

When certification is complete:

1. Commit justified code, tests, and documentation changes.
2. Push `fix/milestone-2-1-planner-reliability`.
3. Do not merge, tag, release, or change repository visibility.

Return:

- branch;
- commit hash;
- changed-file summary;
- complete certification table;
- controlled benchmark output summary;
- operational trace;
- model used;
- remaining blockers.
