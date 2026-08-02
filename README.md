# Repository Intelligence Core

**Working package name:** `verirepo`  
**Role in the product:** read-only repository intelligence for the forthcoming local-first verified software repair agent.

This package safely clones and scans a public Python repository, retrieves file-and-line evidence, and lets a bounded model-directed agent investigate a codebase without executing or modifying repository code.

The project direction has changed: this is **not the final standalone product**. It is the investigation foundation for the larger workflow:

```text
Issue
  → repository intelligence
  → reproduction
  → root-cause localization
  → regression test
  → minimal patch
  → deterministic verification
  → auditable evidence report
  → human approval
```

> **Current status:** `v0.4.0.dev0`. The repository-intelligence core, provider-neutral local-model layer, and analysis-only repair-planning agent are implemented. `verirepo plan` creates commit-pinned root-cause hypotheses, a minimal proposed change set, and a verification plan without executing or modifying repository code. Ollama is the default and requires no API key. Repair execution, sandboxing, test reproduction, patch application, and verified-fix claims are not implemented yet.

## What works now

- safe validation of public `github.com` repository URLs;
- bounded shallow cloning pinned to one commit SHA;
- Python file, manifest, framework, entry-point, and AST-symbol analysis;
- bounded in-memory lexical retrieval;
- architecture summaries, repository Q&A, and issue-to-file localization;
- a bounded read-only investigation agent;
- deterministic file-and-line citation validation;
- Markdown reports with a safe operational trace;
- local Ollama structured-output support by default;
- native-schema probing with automatic validated JSON fallback for incompatible Ollama grammars;
- optional Gemini backend behind the same application boundary;
- a `doctor` command that checks the configured model service, model installation, and selected structured-output mode;
- analysis-only issue investigation with evidence-backed root-cause hypotheses;
- immutable repair-run records, bounded planning states, and deterministic plan validation;
- Markdown and JSON planning reports that never claim a repair was applied.

## Local-first quick start

Prerequisites:

- Python 3.11 or newer;
- Git on `PATH`;
- Ollama running locally.

Install and pull the default model profile:

```bash
ollama pull qwen3.5:9b
```

For the smaller free local profiles validated during certification:

```bash
ollama pull qwen2.5:3b
export VERIREPO_OLLAMA_MODEL=qwen2.5:3b
```

Install the package and check readiness:

```bash
python -m pip install -e .
verirepo doctor
```

Expected readiness output resembles:

```text
Provider: ollama
Model: qwen2.5:3b
Ready: yes
Detail: Structured round-trip probe succeeded.
Endpoint: http://127.0.0.1:11434
Native schema supported: yes
Validated JSON fallback supported: yes
Selected runtime mode: validated_json_fallback
```

No API key is required in local mode. For slower local models and longer prompts, increase `VERIREPO_PROVIDER_TIMEOUT_MS` above the 60-second default.

## Commands

```bash
verirepo analyze https://github.com/owner/project

verirepo ask https://github.com/owner/project \
  "Where is request validation implemented?"

verirepo localize https://github.com/owner/project \
  "Orders can be created with a negative quantity"

verirepo investigate https://github.com/owner/project \
  "Trace the order-creation flow and identify files relevant to negative quantities"

verirepo plan https://github.com/owner/project \
  --issue "Orders can be created with a negative quantity" \
  --output repair-plan.md \
  --json-output repair-run.json
```

`investigate` is the general repository-investigation path. `plan` is the repair-oriented agentic path: it repeatedly chooses bounded read-only tools, gathers supporting and contradicting evidence, and either returns a validated analysis-only plan, requests human input, or stops honestly. Neither command executes repository code or changes files.

## Model architecture

The application no longer depends directly on Gemini:

```text
Reasoning / agent harness
          ↓
StructuredModelBackend
          ├── OllamaBackend   (default, local, no key)
          └── GeminiBackend   (optional extra + user key)
```

Every provider must return a response that passes the same Pydantic schema. Provider output remains untrusted until local validation and, where applicable, citation validation succeed.

### Why schema-driven actions instead of vendor-specific tools?

- the agent logic stays portable across local and hosted models;
- invalid or unknown actions are rejected before execution;
- tests do not depend on a particular vendor SDK;
- local models can participate even when native tool-calling behavior differs;
- the future repair loop can enforce the same action and result contracts across providers.

## Optional Gemini mode

Install the optional dependency:

```bash
python -m pip install -e '.[gemini]'
```

Configure it:

```bash
export VERIREPO_MODEL_PROVIDER=gemini
export GEMINI_API_KEY='your-key'
export VERIREPO_GEMINI_MODEL='gemini-3.6-flash'
verirepo doctor
```

Gemini is optional and is never required for normal local operation.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `VERIREPO_MODEL_PROVIDER` | `ollama` | `ollama` or `gemini` |
| `VERIREPO_MODEL` | unset | Overrides the selected provider's model |
| `VERIREPO_OLLAMA_MODEL` | `qwen3.5:9b` | Local Ollama model |
| `VERIREPO_OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Ollama origin |
| `VERIREPO_ALLOW_REMOTE_OLLAMA` | `false` | Explicitly permit a non-loopback Ollama origin |
| `VERIREPO_GEMINI_MODEL` | `gemini-3.6-flash` | Optional Gemini model |
| `GEMINI_API_KEY` | unset | Required only when provider is Gemini |
| `VERIREPO_PROVIDER_TIMEOUT_MS` | `60000` | Provider timeout |
| `VERIREPO_PROVIDER_MAX_OUTPUT_TOKENS` | `2048` | Maximum generated output |
| `VERIREPO_PROVIDER_MAX_RESPONSE_BYTES` | `2097152` | Maximum provider response body |
| `VERIREPO_AGENT_MAX_STEPS` | `6` | Maximum model-selected actions |
| `VERIREPO_AGENT_MAX_CONTEXT_CHARS` | `60000` | Agent prompt-state budget |
| `VERIREPO_AGENT_MAX_TOOL_RESULT_CHARS` | `16000` | Per-tool evidence budget |
| `VERIREPO_AGENT_MAX_READ_LINES` | `80` | Exact file-read line limit |
| `VERIREPO_PLANNING_MAX_STEPS` | `10` | Repair-planning action budget; hard ceiling 20 |
| `VERIREPO_PLANNING_MAX_EVIDENCE` | `8` | Evidence-window budget; hard ceiling 20 |
| `VERIREPO_PLANNING_MAX_ISSUE_CHARS` | `12000` | Issue-input limit; hard ceiling 50000 |

Repository and process resource limits remain configurable in `.env.example` and `src/verirepo/config.py`.

## Provider security decisions

- local Ollama is restricted to loopback addresses by default;
- remote Ollama requires an explicit opt-in;
- configured provider URLs may not contain credentials, paths, queries, or fragments;
- HTTP redirects are rejected;
- environment proxy settings are not used for Ollama requests;
- provider response bodies are size-bounded;
- malformed JSON and schema-invalid output are rejected;
- model action output does not bypass deterministic tool validation;
- Gemini credentials are read only when Gemini is selected and are redacted from errors.
- `doctor` reports ready only after a real structured-output round trip succeeds;
- native-schema mode is used only when the exact schema probe succeeds;
- incompatible Ollama schema grammars fall back to JSON mode with local validation;
- fallback mode parses exactly one JSON object, allows one repair attempt, and still blocks invalid actions.

## Read-only agent tools

General investigation uses `inspect_structure`, `search_code`, `find_symbol`, `read_file`, and `finish`. Repair planning adds `search_tests`, `finish_plan`, `request_human_input`, and `stop_insufficient_evidence`.

Every action is schema-validated, argument-checked, bounded, and recorded as an operational trace. The current agent cannot run shell commands, install dependencies, execute tests, change files, create commits, or publish pull requests.

## Development verification

```bash
pytest --cov=verirepo --cov-report=term-missing --cov-branch
ruff format --check .
ruff check .
mypy src
bandit -r src/verirepo -c pyproject.toml
python -m build
```

Checks completed in the current environment:

```text
171 tests passed
81.74% combined line/branch coverage
Ruff format, Ruff lint, mypy, Bandit, build, and clean wheel install passed
Installed CLI help and version commands passed
Installed CLI doctor passed with qwen3.5:9b and reported mixed native/fallback support
Live repair-planning safety paths stayed bounded, but no installed local model produced a certified plan_ready result yet
```

## Repository layout

```text
src/verirepo/
├── providers/          # provider-neutral schema backend, Ollama, optional Gemini
├── agent/              # bounded read-only model-directed tool loop
├── reasoning/          # grounded answer generation and citation enforcement
├── repository/         # safe clone and deterministic static analysis
├── index/              # bounded evidence retrieval and exact file reads
├── application/        # stateless public workflows
├── repair/             # analysis-only repair-planning state machine
├── reporting/          # Markdown/JSON reports and operational traces
├── cli.py
├── config.py
└── errors.py
```

## Current repair-planning milestone

`verirepo plan` now performs analysis-only repair planning:

1. normalizes bounded issue input;
2. scans and pins the repository to one commit;
3. lets the configured model choose registered read-only tools;
4. validates every evidence ID, file path, line range, and proposed file;
5. requires a future reproduction or regression-test step before accepting a plan;
6. produces `plan_ready`, `needs_human_input`, `insufficient_evidence`, or provider-failure outcomes;
7. writes a human-readable Markdown report and optional machine-readable JSON record.

The next milestone is the isolated execution and reproduction layer. It will not begin until the sandbox threat model is certified on supported runtimes.

See:
- [`docs/MILESTONE_2_REPAIR_PLANNING.md`](docs/MILESTONE_2_REPAIR_PLANNING.md)
- [`docs/EXECUTION_SANDBOX_THREAT_MODEL.md`](docs/EXECUTION_SANDBOX_THREAT_MODEL.md)
- [`docs/PROJECT_PIVOT_LOCAL_FIRST_VERIFIED_REPAIR_AGENT.md`](docs/PROJECT_PIVOT_LOCAL_FIRST_VERIFIED_REPAIR_AGENT.md)
- [`SECURITY.md`](SECURITY.md)
- [`docs/MODEL_COMPATIBILITY.md`](docs/MODEL_COMPATIBILITY.md)
