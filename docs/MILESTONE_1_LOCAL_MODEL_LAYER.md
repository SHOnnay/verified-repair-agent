# Milestone 1 — Provider-Neutral, Local-First Model Layer

**Status:** implemented and locally unit-tested  
**Version:** `0.3.0.dev0`  
**Purpose:** remove the mandatory Gemini dependency and establish a stable model boundary for the future verified repair agent.

## Decision

Ollama is the default provider. A local model can run the repository-investigation agent without an API key or cloud transmission. Hosted providers remain optional.

The normal initial model profile is `qwen3.5:9b`. The model name is configuration, not architecture: users may select a smaller local model, a larger local model, or an optional hosted model without changing the agent harness.

## Implemented architecture

```text
Application workflows
        ↓
BackendReasoner / BackendAgentDriver
        ↓
StructuredModelBackend protocol
        ├── OllamaBackend
        └── GeminiBackend
```

The shared backend contract receives:

- a system instruction;
- a user/state prompt;
- a Pydantic response type.

It returns a locally validated instance of that exact type or raises a controlled provider error.

## Ollama implementation

The adapter uses the Ollama HTTP API directly through the Python standard library. This avoids adding another mandatory runtime package.

Generation requests use:

- `/api/chat`;
- non-streaming mode for strict structured responses;
- a small native-schema probe before exact-schema use;
- the response model's JSON Schema in `format` only when the exact schema probe succeeds;
- validated JSON fallback mode with `format: "json"` plus local Pydantic validation when Ollama rejects the exact grammar;
- temperature `0`;
- bounded output tokens;
- bounded HTTP response bytes;
- thinking output disabled because hidden reasoning is neither required nor persisted.

`verirepo doctor` uses:

- `GET /api/version`;
- `POST /api/show` with the configured model;
- a small native-schema probe;
- exact-schema probes for the action and grounded-response contracts;
- validated JSON fallback probes for the same contracts.

It reports provider version, model size, quantization, context length, native-schema support, fallback support, and the selected runtime mode when available.

## Security analysis

### Endpoint validation

- only `http` and `https` are accepted;
- credentials in URLs are rejected;
- URL paths, queries, and fragments are rejected;
- loopback is required by default;
- non-loopback endpoints require explicit opt-in;
- redirects are rejected;
- environment proxy variables are bypassed for these requests.

### Response handling

- bodies are read with a hard size cap;
- malformed JSON is rejected;
- non-object responses are rejected;
- trailing non-JSON content is rejected;
- missing model content is rejected;
- content must validate against the requested Pydantic schema;
- fallback mode permits at most one repair attempt;
- invalid model actions never reach the tool executor;
- provider errors are converted to stable user-facing failures.

### Remaining risk

An explicitly enabled remote Ollama endpoint receives repository evidence. The user must treat that endpoint as a cloud provider and trust its operator. The application cannot guarantee how a remote server stores prompts.

## Compatibility

The prior Gemini-specific `GeminiReasoner` and `GeminiAgentDriver` names remain as compatibility wrappers. The application no longer imports or depends on them as its default implementation.

`google-genai` moved from mandatory dependencies to the optional `gemini` extra.

## Test results

- prior test suite preserved;
- Ollama URL security cases added;
- local/remote endpoint policy tested;
- structured request schema tested;
- native-schema success and fallback mode tested;
- malformed JSON, schema-invalid action, and oversized response rejection tested;
- provider health metadata tested;
- default provider and model configuration tested;
- CLI help includes `doctor`;
- total: 139 tests passed;
- combined line/branch coverage: 81.83%.

## Completed checks in this environment

The following release gates were completed successfully:

- `uv lock` and locked sync;
- Ruff format and Ruff lint;
- strict mypy;
- Bandit;
- wheel and source-distribution build;
- clean wheel installation;
- live Ollama `doctor` with validated JSON fallback on installed free local models;
- live `analyze` and bounded `investigate` runs against `https://github.com/pallets/itsdangerous`.

## Next milestone

Do not implement patch execution yet.

The next safe step is an **analysis-only repair run model** with explicit terminal states and a root-cause/repair-plan artifact. Execution must wait until the sandbox threat model and command policy are complete.
