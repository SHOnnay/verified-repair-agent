# GHW: Agents Week work log

Event dates: August 7–13, 2026.

This document separates pre-event work from work completed during Global Hack Week. Update it daily and keep commit links.

## Pre-event baseline

Record before the event begins:

- baseline branch and commit SHA: `fix/milestone-2-1-planner-reliability` @ `d05507ea97e7fe4620413b2eddbebdcebcaed904`
- existing commands and features:
  - `verirepo doctor` — checks the configured model provider and selected model;
  - `verirepo plan` — analysis-only, evidence-backed repair planning;
  - `verirepo analyze` — architecture and onboarding report;
  - `verirepo ask` — repository Q&A with validated file-and-line citations;
  - `verirepo localize` — file ranking for an issue;
  - `verirepo investigate` — bounded read-only agent investigation;
  - `verirepo version` — prints the installed version.
- existing test and coverage totals: 182 tests passed, 81.97% combined line/branch coverage
- certified model and machine profile: `qwen3.5:9b` on Apple M1, 16 GB RAM, macOS (Darwin 25.5.0), Ollama 0.31.1, runtime mode `mixed` (planning uses `validated_json_fallback`)
- links to pre-event implementation reports:
  - `docs/IMPLEMENTATION_REPORT_MILESTONE_2_1.md`
  - `docs/MODEL_COMPATIBILITY.md`
  - `docs/MILESTONE_2_1_PLANNER_RELIABILITY.md`
- known limitations:
  - Python repositories only;
  - public `github.com` repositories only;
  - analysis-only: no code execution, patching, or pull-request publication;
  - the certified local model (`qwen3.5:9b`) needs more memory than very small 1B–3B profiles;
  - `qwen2.5:3b` is experimental and unsupported for repair planning;
  - confidence is advisory and does not replace engineering review;
  - static evidence may be insufficient for runtime-only failures.

Completed before the event (all pre-event, documented with commit links):

- Created the public demo repository `SHOnnay/orderflow-repair-demo` (commit `4a5ea133722687bf9e62a9dcba5a343d88153b24`) with the intentional sale-order quantity bug; only `public_repo/` was imported.
- Demo baseline tests: 6 passed, 96% coverage.
- Created GitHub issue https://github.com/SHOnnay/orderflow-repair-demo/issues/1 from `DEMO_ISSUE.md` (exact content).
- Ran the certified planning benchmark with `qwen3.5:9b` against the demo repository: honest `insufficient_evidence` outcome (10 bounded steps, no target file changed).
- Produced sanitized artifacts `examples/orderflow-certified-plan.md` and `examples/orderflow-certified-run.json`.
- Applied the hackathon presentation overlay on branch `fix/hackathon-presentation`: README opening block, `docs/hackathon/` documentation, completed `DEMO_CERTIFICATION.md`, and the pre-event baseline recorded here.
- Ran the full engineering certification suite on the presentation branch (see `docs/hackathon/DEMO_CERTIFICATION.md`).

## Event-week entries

### August 7

- Sessions attended:
- Challenges attempted:
- New work completed:
- Commit/PR links:
- Evidence/screenshots:

### August 8

- Sessions attended:
- Challenges attempted:
- New work completed:
- Commit/PR links:
- Evidence/screenshots:

### August 9

- Sessions attended:
- Challenges attempted:
- New work completed:
- Commit/PR links:
- Evidence/screenshots:

### August 10

- Sessions attended:
- Challenges attempted:
- New work completed:
- Commit/PR links:
- Evidence/screenshots:

### August 11

- Sessions attended:
- Challenges attempted:
- New work completed:
- Commit/PR links:
- Evidence/screenshots:

### August 12

- Sessions attended:
- Challenges attempted:
- New work completed:
- Commit/PR links:
- Evidence/screenshots:

### August 13

- Sessions attended:
- Challenges submitted:
- Demo/video links:
- Final event-week commit:
- Retrospective:
