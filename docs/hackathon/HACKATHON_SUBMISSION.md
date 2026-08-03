# GHW: Agents Week submission copy

## Project title

**Verified Repair Agent**

## Tagline

**Local-first repository investigation that turns a software issue into an evidence-backed repair plan.**

## One-sentence description

Verified Repair Agent is a bounded, read-only AI agent that investigates a public Python repository, gathers file-and-line evidence, identifies likely root causes, proposes the smallest responsible change, and creates an auditable verification plan without executing or modifying the target code.

## Problem

Engineers regularly receive bug reports for unfamiliar repositories. Generic chat assistants can produce convincing explanations or patches, but they may retrieve the wrong files, overlook contradicting evidence, or claim success without verification.

## Solution

The agent uses deterministic repository tools for cloning, scanning, symbol discovery, code search, exact reads, test retrieval, and citation validation. A local model chooses which tools to call and what to inspect next. Trusted application code validates every action and assembles the final repair plan only after the agent has recorded grounded evidence, a minimal change intent, and required verification steps.

## Agentic behavior

The project is not merely a CLI wrapper around one prompt. The model repeatedly:

1. observes the current investigation state;
2. chooses one registered read-only tool;
3. receives the validated result;
4. updates its hypothesis;
5. records one small planning component;
6. decides whether to continue, ask for human input, stop, or finish.

Hard budgets prevent infinite loops and repeated actions.

## Local-first model strategy

Ollama is the default provider and requires no API key. `qwen3.5:9b` is the certified local planning profile. Hosted providers remain optional and use the same schema-validated application boundary.

## Trust and security

- public `github.com` repositories only;
- shallow clone pinned to a commit;
- no execution or dependency installation;
- no file modification;
- symlink and path protections;
- bounded repository, file, prompt, response, and step sizes;
- invalid model actions never reach a tool;
- native structured output with validated JSON fallback;
- final file-and-line evidence validated deterministically;
- safe refusal when evidence is insufficient.

## Demo

The controlled `orderflow-repair-demo` repository contains one intentional bug: the sale-order service accepts non-positive quantities even though the domain contract requires a positive quantity. A separate pricing helper intentionally supports signed quantities for credit adjustments, creating a realistic decoy.

The agent should identify the service boundary, preserve the pricing helper, propose zero and negative regression tests, and produce a `plan_ready` report with exact repository citations.

## What was built before Agents Week

Before August 7, 2026, the project already had repository scanning, local model support, bounded read-only investigation, deterministic citation validation, and analysis-only repair planning.

## What will be completed during Agents Week

Record the exact event-week work here before submitting. Examples may include:

- challenge-specific integration introduced during the week;
- improved model/tool behavior based on an MLH workshop;
- an additional certified issue scenario;
- new documentation, demo assets, or contributor onboarding completed during the event;
- a new challenge-aligned feature that is clearly separated in the work log.

Do not claim pre-event work as event-week work.

## Limitations

- Python repositories only;
- public repositories only;
- analysis-only: no code execution, patching, or pull request creation;
- the certified local model needs more memory than very small 1B–3B profiles;
- confidence is advisory and does not replace engineering review;
- static evidence may be insufficient for runtime-only failures.

## Roadmap

1. isolated Git worktree;
2. rootless container sandbox with network disabled by default;
3. controlled reproduction and test discovery;
4. regression-test generation;
5. minimal patch generation and rollback;
6. deterministic verification gate;
7. human-approved branch and pull-request preparation.
