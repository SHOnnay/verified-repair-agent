# Implementation Report — Milestone 1: Local-First Model Layer

## Outcome

The repository-intelligence subsystem no longer requires Gemini. The application now uses a provider-neutral structured model boundary and defaults to a local Ollama model with no API key.

## Delivered

### Provider boundary

- `StructuredModelBackend` protocol;
- generic Pydantic-schema response contract;
- provider metadata and health result model;
- provider factory selected through validated configuration.

### Ollama backend

- direct standard-library HTTP integration;
- `/api/chat` structured output;
- `/api/version` and `/api/show` readiness checks;
- no mandatory Ollama Python client dependency;
- default model `qwen3.5:9b`;
- user-selectable model through environment configuration.

### Optional Gemini backend

- Gemini moved to an optional package extra;
- existing Gemini wrappers preserved for compatibility;
- API key required only when Gemini is selected;
- SDK readiness checked without a generation request.

### CLI and configuration

- local Ollama is the default provider;
- added `verirepo doctor`;
- added model/provider settings and response-body limits;
- updated `.env.example`, README, security policy, changelog, and pivot documentation.

## Security work

- loopback-only Ollama endpoints by default;
- explicit opt-in for remote Ollama;
- credentials, paths, queries, and fragments rejected in provider URLs;
- redirects rejected;
- environment proxy routing disabled for Ollama calls;
- provider responses size-bounded;
- malformed JSON and schema-invalid model output rejected;
- controlled provider exit code retained;
- no repository execution or modification added.

## Corner cases covered

- invalid provider names;
- invalid boolean environment values;
- empty model names;
- malformed ports;
- non-HTTP schemes;
- embedded endpoint credentials;
- path/query/fragment-bearing endpoints;
- remote endpoint without explicit permission;
- missing structured content;
- schema-invalid structured content;
- unavailable local service;
- unavailable or unknown model through `/api/show`;
- optional Gemini dependency and key handling.

## Verification completed

```text
135 tests passed
84.22% combined line/branch coverage
Python source and test compilation passed
No Python source/test line exceeds 100 characters
Default doctor failure path returned provider exit code 7 when Ollama was absent
```

## Verification not completed

The execution environment could not resolve package-registry or GitHub download hosts. Therefore these remain release gates:

- `uv lock`;
- locked dependency installation;
- Ruff formatting and linting;
- strict mypy;
- Bandit;
- wheel/source build;
- clean wheel installation;
- live Ollama generation with `qwen3.5:9b`;
- live real-repository acceptance tests;
- optional live Gemini generation.

## Architectural conclusion

This milestone is complete. The next implementation step should be an analysis-only repair-run domain model with explicit terminal states and immutable evidence records. Test execution and patch application must remain disabled until the sandbox threat model and command policy are approved and implemented.
