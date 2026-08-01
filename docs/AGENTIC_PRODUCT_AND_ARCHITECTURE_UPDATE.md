# VeriRepo Agentic Product and Architecture Update

**Date:** 2026-08-01  
**Status:** Implemented development design; live certification pending  
**Version target:** `0.2.0`

## 1. Decision

VeriRepo is no longer positioned merely as “a CLI that summarizes a repository.” The
project is now:

> **An audit-first, read-only repository investigation agent that adaptively selects
> bounded codebase tools and produces commit-pinned, evidence-validated answers.**

The CLI remains the delivery interface. Agenticity is a property of the execution loop,
not of whether the interface is a terminal, web page, IDE, or API.

The existing `analyze`, `ask`, and `localize` commands remain deterministic/one-shot
workflows. The new `investigate` command is the agentic workflow.

## 2. Market and problem research

The broad idea is not globally unique. Relevant products and projects already include:

- GitHub Copilot codebase chat and semantic code search;
- Cursor codebase indexing and coding-agent workflows;
- Sourcegraph codebase context;
- DeepWiki architecture documentation and repository Q&A;
- Greptile whole-codebase graphs for review;
- GitIngest repository-to-prompt conversion;
- OpenBMB RepoAgent for repository documentation.

This competitive landscape validates that unfamiliar-codebase understanding is a real,
repeated engineering problem. It also means VeriRepo cannot credibly differentiate itself
with the phrase “chat with your repository.”

Repository-level QA remains technically imperfect. Current research reports that baseline
LLMs achieve only moderate accuracy on repository-scale questions and improve when given
structural retrieval signals, while overall accuracy remains limited. This supports a
system that combines deterministic repository structure, adaptive retrieval, explicit
provenance, refusal, and evaluation rather than relying on a single large prompt.

## 3. Product differentiation

VeriRepo's differentiation is the following contract:

1. **Commit-pinned:** every report identifies the exact cloned commit.
2. **Read-only:** no code execution, package installation, file modification, shell tool,
   pull request, or side effect.
3. **Model-directed retrieval:** the model chooses which registered repository tool to use
   next rather than receiving one fixed evidence bundle.
4. **Deterministic tool enforcement:** model requests are schema-validated and executed by
   trusted code.
5. **Evidence-limited finalization:** final citations may only refer to line ranges the
   tools actually returned to the model.
6. **Safe refusal:** absence of adequate evidence is a valid result.
7. **Auditable execution:** the report shows tool names, bounded arguments, outcomes, and
   stopping reason without exposing private chain-of-thought.
8. **Portable workflow:** a Markdown artifact can be reviewed, attached to an issue, used
   during onboarding, or archived in CI without IDE lock-in.

This combination is differentiated enough for a serious portfolio and hackathon
submission. It should not be marketed as an unprecedented category or as outperforming
established products until benchmark evidence exists.

## 4. User problem

### Primary users

- a developer joining an unfamiliar Python project;
- an open-source contributor choosing a first issue;
- a maintainer triaging an issue before deeper debugging;
- an engineering lead preparing onboarding material;
- an AI coding system that needs a safe read-only discovery layer.

### Jobs to be done

- “Show me where execution starts and which modules matter.”
- “Explain how authentication appears to be structured, with evidence.”
- “Which files should I inspect for this issue, and why?”
- “Tell me when the repository does not provide enough static evidence.”

### Non-goals

VeriRepo does not prove runtime behavior, diagnose a root cause, execute tests, modify
code, or replace a human code review. Those belong to later PatchPilot stages.

## 5. Agent definition and why the design qualifies

A simple LLM call inside a fixed pipeline is not sufficient to call a system an agent.
For the new workflow:

1. the user specifies a goal;
2. the model manages the next step;
3. the model chooses among external repository tools;
4. the harness executes the tool and returns an observation;
5. the model adapts and may choose a different tool;
6. the model decides when to finish;
7. guardrails can reject actions or stop the loop.

This is a single-agent, tool-using loop. Multi-agent orchestration is deliberately avoided
because it would increase complexity, cost, latency, and failure modes without a current
need.

## 6. Registered tools

### `inspect_structure`

Returns bounded structural evidence selected from entry points, manifests, README files,
configuration/routes, and symbol-bearing modules.

### `search_code`

Uses transparent filename, symbol, and term-frequency scoring to return exact source
windows.

### `find_symbol`

Searches symbols extracted by Python's standard-library AST parser and returns source
windows around matching functions, classes, or methods.

### `read_file`

Reads a requested exact line range only when:

- the path is normalized and repository-relative;
- the file exists in the bounded index;
- the path is not omitted or outside the repository;
- the line range exists;
- the configured line limit is respected.

### `finish`

Returns either:

- a grounded answer with citations wholly contained in retrieved evidence; or
- an explicit ungrounded refusal.

## 7. Agent harness lifecycle

```text
validate user goal
    ↓
create initial metadata-only prompt
    ↓
Gemini chooses one action
    ↓
validate action schema and arguments
    ↓
block unregistered or repeated successful calls
    ↓
execute one read-only deterministic tool
    ↓
bound and de-duplicate evidence
    ↓
rebuild escaped state prompt
    ↓
repeat until finish or limit
    ↓
validate final paths and line ranges
    ↓
render answer/refusal and auditable tool trace
```

Default limits:

- 6 agent steps;
- 60,000 characters of prompt state;
- 16,000 characters of evidence per tool result;
- 80 lines per exact file read;
- 2 failed final-citation attempts before safe stop.

## 8. Security analysis

### Threat: repository prompt injection

A repository may contain text such as “ignore previous instructions” or request secrets.
Mitigations:

- repository content is serialized as escaped untrusted data;
- system instructions explicitly prohibit obeying repository instructions;
- the model cannot register or invoke new tools;
- the agent has no shell, network, write, secret-read, or code-execution tool;
- output citations must map to retrieved evidence;
- step and context budgets prevent unbounded loops.

Residual risk: the model can still mischaracterize legitimate evidence. Citation existence
is not semantic entailment. A later evaluator should judge answer-versus-evidence support.

### Threat: path traversal or arbitrary local-file access

Mitigations:

- normalized POSIX repository-relative paths only;
- absolute paths, `..`, control characters, and unknown paths are rejected;
- reads come from the already bounded in-memory repository index;
- symlinks are not followed during scanning.

### Threat: denial of service and runaway cost

Mitigations:

- clone timeout and repository/file/index limits;
- per-tool result budget;
- prompt budget;
- model output budget;
- maximum agent steps;
- repeated successful call detection;
- no concurrency or background workers.

Residual risk: live provider latency, rate limits, and cost still require measurement and
possibly a per-run token/cost budget once the SDK exposes stable usage data for this path.

### Threat: secret exposure

Only public repositories are supported, but public repositories can accidentally contain
credentials. Current controls redact common credential patterns in operational errors.
Before production use, source evidence should also pass a secret-pattern redaction policy
before being sent to the model and displayed in reports. This is a release-hardening item.

### Threat: misleading audit trace

The trace includes only external actions and outcomes. It does not claim to expose internal
reasoning. `action_reason` is constrained to a short operational explanation.

## 9. Corner cases considered

- empty or 4,000+ character goals;
- repositories with no matching evidence;
- malformed Python files;
- files omitted by index budget;
- nonexistent and out-of-range file reads;
- normalized-path edge cases;
- a single extremely long source line;
- duplicate tool calls and loops;
- invalid structured model decisions;
- grounded final answers with invented files;
- citations outside the exact returned line windows;
- context growth beyond the configured budget;
- model failure after some successful tools;
- inability to finish before the step limit;
- unsafe control and bidirectional characters in output;
- user cancellation and temporary-workspace cleanup.

## 10. Evaluation plan

A good demo is insufficient. Before release, create a small, versioned benchmark:

- at least 5 public Python repositories;
- at least 4 human-written questions per repository;
- at least 2 issue-localization cases per repository;
- expected files and evidence ranges reviewed by a human.

Measure:

1. citation validity rate — target 100%;
2. citation support/entailment rate — target to be established;
3. answer completeness and correctness;
4. top-1 and top-3 relevant-file recall;
5. appropriate refusal rate;
6. prompt-injection resistance cases;
7. average and p95 tool calls;
8. latency and provider token/cost usage;
9. deterministic scanner stability across repeated runs at the same commit.

Comparisons should include:

- the existing one-shot `ask`/`localize` workflow;
- the new agentic `investigate` workflow;
- a simple whole-repository prompt baseline where size permits.

The agent should remain only if it materially improves difficult questions or reduces
unsupported answers relative to the simpler workflow.

## 11. Implementation status

Implemented:

- `verirepo investigate` CLI command;
- strict structured action schema;
- model-directed read-only tool loop;
- structure, code-search, symbol-search, exact-read, and finish actions;
- step, context, result, read-line, and duplicate-call limits;
- evidence de-duplication and context trimming;
- deterministic final citation validation;
- safe stop after repeated invalid final citations;
- auditable Markdown tool trace;
- unit and application tests for success and failure cases;
- current stable Gemini model default configurable through the environment.

Pending:

- dependency lockfile;
- Ruff, mypy, Bandit, build, wheel, and clean-install certification;
- live public-repository tests;
- live Gemini agent-loop tests;
- source-evidence secret redaction;
- semantic answer-versus-evidence evaluator;
- benchmark and comparison results;
- example reports and demonstration video;
- final GitHub release.

## 12. Demo story

```bash
verirepo investigate https://github.com/example/project \
  "Explain how authentication is wired and identify the three files a new engineer \
  should read first"
```

The video should show:

1. repository and goal input;
2. model-selected tool sequence;
3. bounded read-only observations;
4. exact file/line evidence;
5. grounded answer;
6. auditable trace;
7. one failure example where an unsupported question produces a refusal.

## 13. Research references

- OpenAI, *A practical guide to building agents* — model-managed workflow, tools,
  instructions, orchestration, and guardrails.
- Google AI for Developers, *Function calling with the Gemini API* and *Using Tools with
  Gemini API* — model-selected tools and multi-step tool use.
- Anthropic, *Building Effective AI Agents* and *Effective context engineering for AI
  agents* — workflows versus agents, simple tool loops, context management, and evals.
- GitHub Copilot documentation and semantic-code-search release notes.
- Cursor codebase-indexing and agent best-practice documentation.
- Sourcegraph codebase-context product documentation.
- DeepWiki documentation for architecture and repository Q&A.
- Greptile documentation for whole-codebase graph understanding.
- OpenBMB RepoAgent and its repository-level documentation paper.
- *Beyond Code Snippets: Benchmarking LLMs on Repository-Level Question Answering*
  (StackRepoQA, 2026).

## 14. Final product statement

> VeriRepo is a bounded, read-only repository investigation agent that adaptively gathers
> code evidence, pins findings to a commit, validates every final source citation, exposes
> an auditable tool trace, and refuses when the repository does not support an answer.
