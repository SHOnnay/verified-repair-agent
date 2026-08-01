# Product Direction Decision — Local-First Verified Software Repair Agent

**Date:** 2026-08-01  
**Status:** Architecture decision approved for implementation  
**Working product label:** Verified Repair Agent  
**Brand name:** Pending. Do not publish as “PatchPilot”; that name is already used by an existing software-engineering agent research project and several other products.

---

## 1. Decision

VeriRepo will no longer be treated as the final standalone product.

It becomes the **Repository Intelligence subsystem** inside a larger, useful product:

> Given a repository and a real issue, the agent investigates the codebase, reproduces the problem when possible, creates a minimal patch, verifies it with deterministic checks, refines failed attempts within a bounded loop, and produces a human-reviewable evidence package.

The product is **not** a generic repository chatbot and **not** a claim that every issue can be fixed automatically.

---

## 2. Problem being solved

Maintainers and software teams spend significant time on:

- understanding unfamiliar repositories;
- translating issue descriptions into likely code locations;
- reproducing failures;
- creating regression tests;
- producing minimal fixes;
- rerunning tests and static checks;
- explaining why a patch is safe to merge.

Existing coding agents prove that demand exists, but real-world failures still cluster around failing tests, incomplete fixes, poor validation, and workflow mismatch.

Our product focuses on the part that users can trust:

> **Issue → evidence-backed investigation → tested patch → auditable result**

---

## 3. Product positioning

### Core positioning

**A local-first, model-flexible, evidence-driven software repair agent.**

### Differentiators

1. **Free local mode**
   - Works without a commercial API key.
   - Uses a locally running model through Ollama.
   - No repository content is sent to a cloud provider in local mode.

2. **Bring-your-own-model mode**
   - Users may configure a stronger hosted model with their own API key.
   - The agent workflow remains the same regardless of provider.

3. **Verification before confidence**
   - The agent may propose a patch, but it may not claim success until configured tests and checks pass.
   - A failed or unverified patch is clearly labeled as such.

4. **Auditable workflow**
   - Each tool action, patch attempt, command result, and final diff is recorded.
   - Private chain-of-thought is not exposed or required.

5. **Minimal-change bias**
   - Prefer the smallest patch that addresses the issue.
   - Reject unrelated refactors unless the user explicitly requests them.

6. **Human-controlled publication**
   - No automatic push or pull request by default.
   - The user reviews the diff and evidence before publication.

7. **Repository-wide support through targeted retrieval**
   - The system can investigate a whole project.
   - It does not dump the entire repository into the model context.
   - It repeatedly retrieves only the files, symbols, tests, logs, and diffs needed for the current step.

---

## 4. Free-model strategy

### Default local runtime

**Ollama**

Reasons:

- simple installation on macOS, Linux, and Windows;
- local API;
- tool calling;
- multi-turn agent loops;
- OpenAI-compatible endpoint;
- no local API key requirement.

### Default model profile

**Qwen2.5-Coder 7B Instruct, quantized**

Suggested command:

```bash
ollama pull qwen2.5-coder:7b
```

This is the normal local profile. It is suitable for:

- repository questioning;
- file and symbol selection;
- issue decomposition;
- small and medium patch proposals;
- interpreting test failures;
- deciding the next tool action.

### Lower-resource profile

```bash
ollama pull qwen2.5-coder:3b
```

This profile should be allowed, but with conservative behavior:

- lower maximum task complexity;
- smaller evidence windows;
- fewer patch candidates;
- earlier refusal or escalation.

### Stronger profiles

Users may configure:

- a larger local coding model;
- an OpenAI-compatible hosted endpoint;
- Gemini;
- Anthropic;
- another supported provider.

The application must never require one vendor.

### Important limitation

Repeated looping does not magically turn a weak model into a strong one. The loop improves reliability by:

- narrowing context;
- checking outputs;
- observing real failures;
- generating alternatives;
- stopping unsupported claims.

For complex issues, the agent must be allowed to stop and recommend a stronger model or human review.

---

## 5. Provider architecture

Use a small capability-based interface rather than provider-specific code throughout the application.

```python
class ModelBackend(Protocol):
    def complete(self, request: ModelRequest) -> ModelResponse: ...
    def capabilities(self) -> ModelCapabilities: ...
```

Initial adapters:

1. `OllamaBackend` — required and default.
2. `OpenAICompatibleBackend` — optional, supports configurable base URL, model, and API key.
3. Direct vendor adapters may be added only where compatibility is insufficient.

Startup capability checks:

- structured JSON output;
- tool/action selection;
- context limit;
- maximum output;
- model availability;
- connectivity;
- optional reasoning controls.

The agent should use a schema-driven action format even when native tool calling is available. Invalid actions are rejected and repaired once rather than executed loosely.

---

## 6. Product architecture

```text
Issue / task input
        ↓
Repository acquisition and policy checks
        ↓
Repository Intelligence (VeriRepo subsystem)
        ↓
Environment and test discovery
        ↓
Agent Controller
        ↓
┌──────────────────────────────────────────────┐
│ Inspect → Search → Read → Reproduce → Plan  │
│    → Create regression test → Patch          │
│    → Run checks → Review → Refine or stop    │
└──────────────────────────────────────────────┘
        ↓
Deterministic verification gate
        ↓
Evidence package + exact diff
        ↓
Human approval
        ↓
Optional branch / pull-request preparation
```

---

## 7. VeriRepo’s role

VeriRepo is retained as an internal package responsible for:

- safe repository cloning;
- commit identification;
- file walking and exclusions;
- manifest parsing;
- language and framework detection;
- entry-point discovery;
- symbol extraction;
- code search;
- evidence chunks;
- file and line validation;
- issue-to-file localization;
- architecture summaries where useful.

It is the first stage of the repair workflow, not the complete product.

---

## 8. Agent tools

### Read-only tools

- `inspect_repository`
- `list_files`
- `search_code`
- `find_symbol`
- `read_file`
- `read_test`
- `inspect_manifest`
- `inspect_git_history` — deferred unless safely bounded
- `show_current_diff`

### Controlled execution tools

- `discover_test_commands`
- `run_reproduction`
- `run_tests`
- `run_targeted_test`
- `run_linter`
- `run_type_checker`

### Change tools

- `create_regression_test`
- `apply_patch`
- `revert_patch`
- `restore_worktree`

### Completion tools

- `finish_verified`
- `finish_unverified`
- `request_human_input`
- `stop_unsupported`

The model can choose among registered tools, but trusted code validates every argument and enforces policy before execution.

---

## 9. Bounded repair loop

```text
1. Understand the issue
2. Inspect repository evidence
3. Attempt reproduction
4. Localize likely root cause
5. Form a repair plan
6. Generate one minimal candidate patch
7. Apply in an isolated worktree
8. Run targeted and regression checks
9. Review failures and diff
10. Refine, revert, or stop
```

Default budgets:

- maximum investigation steps;
- maximum patch attempts;
- maximum commands;
- maximum elapsed time;
- maximum model tokens;
- maximum changed files;
- maximum diff size.

No infinite loop is allowed.

---

## 10. Verification states

Every run ends in exactly one state:

### `VERIFIED`

- issue reproduced or a valid regression test was created;
- patch applied;
- required tests pass;
- relevant quality checks pass;
- no forbidden scope expansion detected.

### `PARTIALLY_VERIFIED`

- some deterministic checks pass;
- an important check is unavailable or inconclusive;
- limitations are explicitly listed.

### `UNVERIFIED`

- patch exists but verification failed or could not run.

### `NO_PATCH`

- evidence was insufficient;
- task was unsupported;
- model repeatedly failed;
- repository lacked a safe runnable test path.

The tool must never convert `UNVERIFIED` into “fixed.”

---

## 11. Execution security

Running untrusted repository code is the highest-risk part of the system.

Required safeguards before enabling execution:

- isolated Git worktree;
- container or equivalent sandbox;
- network disabled by default;
- CPU, memory, process, disk, and timeout limits;
- no host credentials mounted;
- restricted filesystem;
- controlled environment variables;
- secret scanning and redaction;
- subprocess argument arrays, never shell interpolation;
- explicit command allowlist or user-approved project commands;
- cleanup and rollback after every attempt.

Until the sandbox is implemented and tested, the product may operate in **analysis-only mode** and must not claim full repair capability.

---

## 12. First production-grade release scope

### Supported

- public Python repositories;
- repositories with discoverable tests;
- local paths and public GitHub URLs;
- bug reports and small feature requests;
- pytest;
- selected lint/type commands when configured;
- local Ollama model by default;
- optional external provider;
- CLI interface;
- exact diff and Markdown evidence report;
- human approval before publication.

### Deferred

- every programming language;
- private GitHub authentication;
- autonomous pull-request publication;
- distributed workers;
- web dashboard;
- organization-wide policies;
- untrusted execution without sandboxing;
- guarantees for repositories without tests;
- large architectural rewrites.

---

## 13. Why users would choose it

The product is useful when a developer wants:

- a free local coding agent;
- privacy for repository content;
- issue-to-patch automation without vendor lock-in;
- test evidence instead of a confident explanation;
- a minimal reviewable diff;
- a reproducible report;
- control over when code is pushed;
- the option to use a stronger API model only when necessary.

The system should not compete by claiming to be the smartest coder. It should compete by being:

> **accessible, local-first, bounded, transparent, and verification-driven.**

---

## 14. Naming decision

Do not use **PatchPilot** publicly.

That name is already associated with:

- an existing academic software-engineering agent;
- open-source repositories;
- extensions and commercial products.

A separate naming pass is required before GitHub publication. Until then, use the internal package names:

```text
repair_agent/
repo_intelligence/
execution/
verification/
providers/
reporting/
```

---

## 15. Immediate implementation sequence

1. Freeze this product decision.
2. Refactor Gemini-specific code into a provider boundary.
3. Implement and test `OllamaBackend`.
4. Make local Ollama the default path.
5. Keep Gemini or other APIs optional.
6. Add model capability checks and actionable setup errors.
7. Move VeriRepo under `repo_intelligence/`.
8. Define the repair state machine and result states.
9. Implement analysis-only issue investigation with the local model.
10. Design and threat-model the execution sandbox.
11. Implement isolated reproduction and test execution.
12. Add minimal patch generation and rollback.
13. Add bounded verification/refinement.
14. Benchmark on curated real issues.
15. Publish only after real-repository and live-model validation.

---

## 16. Release claim

The first honest release claim should be:

> A local-first software repair agent for Python repositories that investigates repository-wide issues, proposes minimal patches, validates them through bounded deterministic checks, and produces an auditable evidence report. It can run with a free local model and optionally use a user-supplied hosted model.

It must not claim universal autonomous software engineering.
