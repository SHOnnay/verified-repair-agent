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

> **Current status:** `v0.3.0.dev0`. The provider-neutral model boundary and local Ollama backend are implemented. Ollama is the default and requires no API key. The backend now negotiates between native-schema mode and a validated JSON fallback mode, and `verirepo doctor` performs a real structured round trip before reporting readiness. Gemini is optional. Repair execution, sandboxing, test reproduction, patching, and verification are not implemented yet.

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
- a `doctor` command that checks the configured model service, model installation, and selected structured-output mode.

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
```

`investigate` is the agentic path. The model selects one action at a time from a restricted read-only tool set, observes the result, and chooses the next action until it finishes or the harness stops it.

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

- `inspect_structure`
- `search_code`
- `find_symbol`
- `read_file`
- `finish`

The current agent cannot run shell commands, install dependencies, execute tests, change files, create commits, or publish pull requests.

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
139 tests passed
81.83% combined line/branch coverage
Ruff format, Ruff lint, mypy, Bandit, build, and clean wheel install passed
Installed CLI local-provider failure path returned the documented provider exit code
Installed CLI local-model doctor passed with qwen2.5:3b in validated_json_fallback mode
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
├── reporting/          # Markdown reports and operational traces
├── cli.py
├── config.py
└── errors.py
```

## Next milestone

The next implementation milestone is **analysis-only repair planning**:

1. move repository intelligence behind the future repair-agent boundary;
2. define repair-run states and immutable run records;
3. add issue intake and model-directed investigation using the local provider;
4. produce a root-cause hypothesis and minimal repair plan without changing files;
5. design and threat-model the isolated execution sandbox;
6. only then add reproduction, test generation, patching, rollback, and verification.

See:

- [`docs/MILESTONE_1_LOCAL_MODEL_LAYER.md`](docs/MILESTONE_1_LOCAL_MODEL_LAYER.md)
- [`docs/PROJECT_PIVOT_LOCAL_FIRST_VERIFIED_REPAIR_AGENT.md`](docs/PROJECT_PIVOT_LOCAL_FIRST_VERIFIED_REPAIR_AGENT.md)
- [`SECURITY.md`](SECURITY.md)
- [`docs/MODEL_COMPATIBILITY.md`](docs/MODEL_COMPATIBILITY.md)
