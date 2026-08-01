# VeriRepo v0.1 Implementation Report

## Status

The complete frozen v0.1 workflow has been implemented in source code:

```text
validate URL → clone safely → scan statically → index within bounds → retrieve evidence
→ request Gemini structured output → validate citations → render Markdown
```

This report distinguishes implemented and locally verified work from checks blocked by the
execution environment.

## Implemented modules

### Repository boundary

- exact-host GitHub URL parser;
- normalized display and clone URLs;
- bounded subprocess runner with process-group termination;
- sanitized Git environment and disabled interactive/active behaviors;
- shallow single-branch clone with no tags or submodules;
- repository byte cap and immutable commit SHA capture;
- deterministic walker that never follows symlinks;
- regular-file counting that includes later-skipped files;
- control-character path handling;
- generated/binary/oversized/unreadable file isolation.

### Static analysis

- PEP 263-aware Python source loading;
- PEP 621, common Poetry, requirements, and static `setup.py` parsing;
- Python function, class, and method extraction with line ranges;
- entry-point signals from main guards, conventional files, Django, ASGI, and console
  scripts;
- explicit framework/tool signals with no README-based false detection;
- per-file warnings rather than repository-wide aborts for malformed Python.

### Retrieval and reasoning

- bounded in-memory index with deterministic file priority;
- camelCase/snake_case/path tokenization;
- filename, symbol, and term-frequency scoring;
- exact evidence windows and transparent match reasons;
- structural evidence selection for onboarding reports;
- one direct Gemini provider using Pydantic structured output;
- API key requirement, model/timeout/output configuration, client cleanup, and error
  redaction;
- repository content serialized as JSON-labelled untrusted evidence;
- citation validation against both `RepoScan` and evidence actually supplied to Gemini;
- one correction attempt, followed by a safe ungrounded refusal.

### Product surface

- `analyze`, `ask`, `localize`, `version`, and hidden `dev-scan` commands;
- Markdown architecture, Q&A, and localization reports;
- deterministic ranking table and source excerpts;
- no-overwrite default, symlink rejection, and atomic forced output replacement;
- documented stable exit codes.

## Security and corner cases tested

Tests cover malformed URLs, credentials, wrong schemes/hosts, parser edge cases, clone
timeouts, combined output flooding, Git environment injection, temporary-path redaction,
repository/file caps, escaping and internal symlinks, control-character filenames,
binary files, malformed source, encoding cookies, nested manifests, false framework
signals, path traversal, post-scan symlink substitution, index budget exhaustion,
meaningless/oversized queries, huge source lines, invented citations, invalid line ranges,
duplicate citations, two failed repair attempts, provider key redaction, output overwrite,
and output symlinks.

## Verification completed locally

```text
Python compilation: passed for source and test modules
CLI smoke test: passed
Unit/integration tests: 108 passed
Coverage: 87.42% combined line/branch coverage
Manual line-length check: no Python line over 100 characters
```

## Environment-blocked verification

The implementation container had no package-registry or GitHub DNS access and did not
have Ruff, mypy, Bandit, build, or `google-genai` installed. Therefore these steps remain
release blockers rather than being represented as completed:

1. `uv lock` and committed lockfile;
2. Ruff formatting/linting;
3. strict mypy;
4. Bandit;
5. wheel/sdist build and installation smoke test;
6. live clone tests on 2–3 public Python repositories;
7. live Gemini request and model-availability validation.

The project contains configuration and CI commands for all of these. A network-enabled
machine should run the release checklist before any `v0.1.0` tag.

## Research-informed decisions

- Git is invoked through argument arrays, shallow clone options, and disabled submodule/tag
  behavior rather than through shell strings.
- Python uses `ast` only for static syntax inspection and catches syntax, value, recursion,
  encoding, and operating-system failures per file.
- Gemini uses the current Google Gen AI SDK structured-output mechanism with a Pydantic
  schema, a deterministic temperature, and local validation.
- The default model is configurable because model availability and lifecycle can change.
- The repository remains CLI-only and stateless because adding a service would require a
  substantially different authentication, isolation, and abuse-prevention design.

## Next execution milestone

On a network-enabled workstation:

```bash
cd verirepo
uv lock
uv sync --all-groups
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest --cov=verirepo --cov-report=term-missing
uv run bandit -r src/verirepo -c pyproject.toml
uv build
```

Then run `analyze`, `ask`, and `localize` against three deliberately different public
Python repositories and save redacted reports under `examples/` for the demo.

---

# VeriRepo v0.2 Agentic Extension Report

## Scope change

After reviewing the hackathon theme and the difference between an LLM-powered pipeline
and an agent, the project added a bounded single-agent workflow while preserving the
original read-only, Python-only, CLI-first boundaries.

## Implemented agentic workflow

```text
user goal → model chooses registered tool → deterministic tool execution → observation
→ model adapts → validated finish or bounded safe stop
```

The public command is:

```bash
verirepo investigate <github-url> "<goal>"
```

Registered actions:

- `inspect_structure`;
- `search_code`;
- `find_symbol`;
- `read_file`;
- `finish`.

The Gemini model manages workflow progression and decides when more evidence is needed.
Trusted Python code validates and executes every action. The model receives no shell,
network, filesystem-write, code-execution, dependency-installation, or arbitrary-path
tool.

## Added guardrails

- strict Pydantic action schema;
- normalized repository-relative file paths;
- exact line-range validation;
- indexed-file-only reads;
- 80-line default read cap;
- 16,000-character per-tool evidence cap;
- 60,000-character prompt-state cap;
- six-step default action budget;
- repeated successful tool-call blocking;
- two-strike final citation-validation stop;
- evidence de-duplication and bounded context trimming;
- Markdown trace of actions, bounded arguments, outcomes, and stop reason;
- no private chain-of-thought logging.

## Agentic extension verification

```text
Automated tests: 119 passed
Combined line/branch coverage: approximately 85%
Python source lines over 100 characters: 0
```

New tests cover successful model-selected retrieval, invented final citations, repeated
calls, step exhaustion, unsafe paths, invalid action shapes, prompt trust labelling,
exact file reads, symbol lookups, application integration, CLI exposure, and Gemini
adapter parsing/error/key-redaction behavior.

## Current release blockers

The extension has not yet been live-certified. Required next work:

1. install the locked runtime and development dependencies;
2. run Ruff, strict mypy, Bandit, build, and clean wheel installation;
3. test live Gemini decisions with the current configured model;
4. test on real public repositories;
5. add source-evidence secret redaction;
6. create a human-reviewed benchmark and compare agentic versus one-shot behavior;
7. collect latency, tool-call, token, and cost measurements;
8. save redacted reports and record the event demo.

See `AGENTIC_PRODUCT_AND_ARCHITECTURE_UPDATE.md` for product positioning, competitive
research, threat analysis, corner cases, and the evaluation plan.
