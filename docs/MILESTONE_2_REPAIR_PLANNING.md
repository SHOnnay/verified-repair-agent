# Milestone 2 — Evidence-Backed Repair Planning

## Status

Implementation overlay complete; repository integration and live-model certification are pending.

## Capability

`verirepo plan` accepts a public Python repository plus issue text and produces an
analysis-only, commit-pinned repair plan. It does not execute cloned code, install
repository dependencies, modify files, create patches, or claim that an issue is fixed.

```bash
verirepo plan https://github.com/owner/project \
  --issue "Orders accept a negative quantity" \
  --output repair-plan.md \
  --json-output repair-run.json
```

The bounded model-directed loop can inspect structure, search source and tests, find
symbols, read exact file ranges, finish with a plan, request human input, or stop for
insufficient evidence.

## Accepted plan invariants

A `plan_ready` result requires:

- at least one root-cause hypothesis;
- a preferred hypothesis that exists in the supplied set;
- unique hypothesis and verification identifiers;
- evidence IDs resolved only from excerpts visible to the model;
- file and line references tied to the pinned repository scan;
- SHA-256 hashes for exact excerpts;
- proposed existing files that are present in the scan, except a clearly identified new
  test under `tests/`;
- at least one required verification step;
- a required reproduction or regression-test step;
- explicit risks, assumptions, and open questions, even when empty.

## Terminal outcomes

- `plan_ready`
- `needs_human_input`
- `insufficient_evidence`
- `unsupported_repository`
- `provider_failure`
- `internal_failure`

The CLI returns a nonzero status for every outcome except `plan_ready`, while still writing
requested reports.

## Security boundaries

- repository and issue text are untrusted data;
- the model can choose only registered read-only actions;
- all action fields are schema-validated and argument-checked;
- identical successful tool calls are blocked;
- step, evidence, read, context, issue, response, and provider budgets are bounded;
- native schema mode is used only after an exact-schema probe;
- validated JSON fallback parses exactly one JSON object and retains local Pydantic validation;
- reports sanitize control and bidirectional characters and safely delimit inline code;
- issue files must be regular, non-symlink UTF-8 files within configured size limits.

## Local verification completed in the build environment

- 22 new Milestone 2 tests passed in an isolated partial-package harness;
- all overlay Python files compile;
- line-length and artifact scans are included in the packaging step.

These checks do not replace whole-repository Ruff, mypy, Bandit, coverage, build,
clean-install, or live Ollama certification. Gajae must perform those on the actual branch.

## Deferred

- command discovery and execution;
- isolated worktrees and containers;
- failure reproduction;
- regression-test generation;
- patch application and rollback;
- deterministic repair verification;
- Git branch, push, or pull-request publication.
