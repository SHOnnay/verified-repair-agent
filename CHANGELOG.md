# Changelog

All notable changes will be documented here. The project follows Semantic Versioning once
the first public release is tagged.

## [Unreleased]

### Milestone 2.1 planner reliability

- replaced monolithic model-authored repair plans with an incremental validated planning ledger;
- added small actions for recording one hypothesis, one planned change, and one verification step at a time;
- moved final plan assembly and preferred-hypothesis selection into trusted deterministic code;
- added dynamic action guidance so finish is unavailable until the minimum ledger invariants are satisfied;
- preserved evidence hashing, commit pinning, file/path validation, bounded retries, and safe terminal outcomes;
- added bounded deterministic auto-finalization only when the action budget ends with an already complete ledger;
- expanded tests for schema simplification, action prerequisites, invalid record rejection, prompt state, and auto-finalization.

## 0.4.0.dev0
- added `verirepo plan` for analysis-only, evidence-backed repair planning;
- added immutable issue, evidence, hypothesis, planned-change, verification, run, and trace contracts;
- added bounded model-directed planning actions and honest terminal outcomes;
- added deterministic evidence-ID resolution, excerpt hashing, planned-file validation, duplicate-ID checks, and mandatory reproduction/regression-test planning;
- added Markdown and JSON repair-plan reports with commit identity and operational traces;
- added bounded issue-file input, hard planning ceilings, and nonzero CLI exits for non-ready planning outcomes;
- extended Ollama structured-output compatibility probes and fallback contracts to the planning schema;
- documented the future isolated-execution threat model without enabling code execution.

### Added for the `0.2.0` agentic development build

- public `investigate` CLI command;
- bounded single-agent repository investigation loop;
- strict structured model actions: `inspect_structure`, `search_code`, `find_symbol`,
  `read_file`, and `finish`;
- deterministic validation and execution of model-selected read-only tools;
- exact indexed file-range reads and AST symbol lookup tools;
- step, context, per-tool output, exact-read, and duplicate-call limits;
- safe stop after repeated invalid final citations or step-budget exhaustion;
- auditable Markdown tool traces that exclude private chain-of-thought;
- agent-specific security, architecture, limitation, and evaluation documentation;
- current configurable Gemini default updated to `gemini-3.6-flash` after model-lifecycle
  review;
- tests for agent decisions, tool loops, invalid citations, repeated calls, budgets,
  prompts, reports, application integration, CLI exposure, and Gemini adapter behavior.

### Existing `0.1` foundation

- strict public GitHub URL validation;
- hardened, bounded shallow cloning and workspace cleanup;
- deterministic file walking with symlink, binary, size, count, and warning controls;
- static Python manifests, framework signals, entry-point heuristics, and AST symbols;
- frozen scan/evidence/answer contracts;
- bounded lexical repository index and transparent issue-file ranking;
- Gemini structured-output integration with configurable model and timeout;
- JSON-escaped untrusted evidence prompts;
- deterministic citation validation and one repair attempt;
- architecture, Q&A, and issue-localization Markdown reports;
- public `analyze`, `ask`, and `localize` CLI commands;
- safe output overwrite behavior and stable exit codes;
- CI, security, contribution, and implementation documentation.

### Pending before `v0.2.0`

- generate and commit `uv.lock` in a network-enabled environment;
- run Ruff, strict mypy, Bandit, package build, and clean-install certification;
- execute live acceptance tests against at least three public Python repositories;
- execute live Gemini agent tests with a dedicated low-privilege development key;
- add source-evidence secret redaction before provider submission and report display;
- create a versioned repository-Q&A and issue-localization benchmark;
- measure answer support, top-k recall, refusals, tool calls, latency, and token cost;
- record the MLH demo and capture reproducible redacted sample reports.

## 0.3.0.dev0

- made Ollama the default no-key model provider;
- introduced a provider-neutral structured model protocol;
- added a standard-library Ollama HTTP backend with strict JSON Schema output;
- added loopback-only default endpoint policy, redirect rejection, proxy bypass, and response limits;
- moved Gemini support behind an optional package extra;
- added provider/model configuration and the `verirepo doctor` command;
- preserved Gemini compatibility wrappers;
- documented the product pivot from standalone repository Q&A to the repository-intelligence subsystem of a verified repair agent.
