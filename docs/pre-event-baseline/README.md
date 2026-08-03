# Pre-event baseline — MLH Global Hack Week: Agents 2026

This directory records the exact pre-event baseline of **Verified Repair Agent**,
frozen before Global Hack Week (event dates: August 7–13, 2026).

## Tagged baseline

- Tag name: `ghw-agents-2026-pre-event`
- Tag object SHA: `508fc4b07fdb53c541995635b98eed052c68098a` (annotated tag)
- Full commit hash: `20b3dfe39a50e529a4320767455babc31b16c81c`
- Tagged at: 2026-08-03 19:37 +06 (Bangladesh Time, UTC+6) — 2026-08-03 13:37 UTC
- Repository: https://github.com/SHOnnay/verified-repair-agent
- Tag URL: https://github.com/SHOnnay/verified-repair-agent/releases/tag/ghw-agents-2026-pre-event

## Features completed before August 7

- local-first Ollama provider (no paid API key required);
- bounded repository-investigation agent with hard budgets;
- evidence-backed repair planning with incremental hypothesis, change, and verification records;
- commit-pinned file and line citations, validated deterministically;
- validated JSON fallback for planning (native schema + local validation);
- honest `insufficient_evidence` behavior — the agent refuses rather than fabricates a plan;
- certified `qwen3.5:9b` local planning workflow (`plan_ready` on a controlled fixture issue; honest `insufficient_evidence` on the public demo repository).

## Model status

- Certified planning model: **`qwen3.5:9b`** (Ollama 0.31.1, runtime mode `mixed`; planning uses `validated_json_fallback`).
- Experimental model: **`qwen2.5:3b`** — **experimental and unsupported** for repair planning (every controlled run ended in `provider_failure`).

## Engineering certification at the tagged commit

- 182 tests passed;
- 81.97% branch coverage (fail_under 80 reached);
- Ruff formatting and linting: clean;
- mypy (strict): clean, 52 source files;
- Bandit: no issues (6724 lines scanned);
- wheel and source distribution: build successfully (`verirepo-0.4.0.dev0`);
- clean wheel installation in a fresh virtual environment: works; installed CLI starts (`verirepo --help`, `verirepo version`);
- `verirepo doctor` with `qwen3.5:9b`: Ready: yes;
- GitHub Actions (CI): **green** on the tagged commit.

## Demo repository (pre-event)

- https://github.com/SHOnnay/orderflow-repair-demo @ `4a5ea133722687bf9e62a9dcba5a343d88153b24` (GitHub Actions passing);
- Issue: https://github.com/SHOnnay/orderflow-repair-demo/issues/1;
- Sanitized artifacts: `examples/orderflow-certified-plan.md`, `examples/orderflow-certified-run.json`.

## Known limitations

- Python repositories only;
- public `github.com` repositories only;
- analysis-only: no code execution, patching, or pull-request publication;
- the certified local model (`qwen3.5:9b`) needs more memory than very small 1B–3B profiles;
- `qwen2.5:3b` is experimental and unsupported for repair planning;
- confidence is advisory and does not replace engineering review;
- static evidence may be insufficient for runtime-only failures;
- on the small demo repository, the certified model exhausted its action budget repeating an identical read instead of recording a hypothesis (outcome: honest `insufficient_evidence`).

## Explicit pre-event scope statement

**Repository code execution, sandboxing, automatic patch generation, regression-test execution, automatic commits or pull requests, and verified repair claims were NOT completed before the event.** The pre-event release is analysis-only repair planning. Sandboxed reproduction, patch generation, and deterministic verification are the next product milestone.

Event-week sessions, MLH challenges, Discord participation, video publication, and submission remain **not completed** and are tracked in `docs/hackathon/GHW_WORK_LOG.md`.
