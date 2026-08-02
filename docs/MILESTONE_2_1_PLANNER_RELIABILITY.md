# Milestone 2.1 — Planner Reliability

## Decision

Keep Milestone 2 analysis-only, but replace the single large model-authored `RepairPlan` response with an incremental planning ledger.

## Problem found during live certification

The existing protocol was safe but required a local model to generate, in one response:

- one to three root-cause hypotheses;
- supporting and contradicting evidence citations;
- one to five planned changes;
- verification steps;
- risks, assumptions, and open questions;
- a preferred hypothesis and terminal action.

The tested local models stayed bounded but did not reliably produce a valid `plan_ready` result. The failure was a model-interface problem, not a reason to weaken local validation.

## New workflow

```text
Issue and repository evidence
        ↓
Model chooses bounded read/search tools
        ↓
record_hypothesis
        ↓
Trusted code validates and stores it
        ↓
record_planned_change
        ↓
Trusted code validates and stores it
        ↓
record_verification_step
        ↓
Trusted code validates and stores it
        ↓
finish_plan
        ↓
Trusted code assembles the final RepairPlan
```

## Security properties retained

- repository content remains untrusted data;
- no repository code execution;
- no target file modification;
- no model-generated shell commands;
- every evidence identifier is resolved locally;
- every evidence excerpt is SHA-256 hashed;
- planned paths must exist, except explicitly new test files under `tests/`;
- duplicate hypothesis and verification IDs are rejected;
- record ordering is enforced;
- invalid records never enter the ledger;
- a ready plan requires a required reproduction or regression-test step;
- the agent stops after bounded validation failures or action-budget exhaustion.

## Reliability improvements

1. Each model response is smaller.
2. The prompt exposes only actions whose prerequisites are currently satisfied.
3. The model does not repeat the full plan at completion.
4. Trusted code chooses the highest-confidence hypothesis when no preference is supplied.
5. If the action budget ends with a complete ledger, trusted code may finalize it and records that fact in the risk section.
6. Partial validated findings are retained in honest non-ready outcomes.

## Acceptance target

Milestone 2.1 is certified only after:

- the full engineering suite passes;
- `verirepo doctor` is green with a free local model;
- one controlled known issue produces `plan_ready`;
- the resulting file, hypothesis, and verification plan match known ground truth;
- at least one ordinary public repository run either produces a grounded plan or an honest bounded refusal;
- no repository file is changed.

## Controlled benchmark issue

The existing repository contains a small fixture under:

```text
tests/fixtures/tiny_fastapi_repo/
```

Use this controlled issue for the first live quality gate:

> In `tests/fixtures/tiny_fastapi_repo/app/services.py`, `Greeter.greet("")` currently returns `"Hello, !"`. The expected behavior is to reject an empty name with `ValueError`, while the standalone `greet()` function must remain unchanged. Produce the smallest analysis-only repair plan and a regression-test strategy.

Expected localization:

- implementation: `tests/fixtures/tiny_fastapi_repo/app/services.py`;
- symbol: `Greeter.greet`;
- regression target: `tests/fixtures/tiny_fastapi_repo/tests/test_services.py` or a new focused test in that fixture;
- no production patch is applied during this milestone.
