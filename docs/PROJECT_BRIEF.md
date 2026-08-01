# VeriRepo v0.1
> **Scope-change notice (2026-08-01):** This document remains the approved v0.1
> deterministic foundation. The user subsequently approved an agentic extension. The
> authoritative delta is `AGENTIC_PRODUCT_AND_ARCHITECTURE_UPDATE.md`, which adds the
> bounded `investigate` tool loop without reopening the existing read-only, Python-only,
> CLI-first security boundaries.

## Production-Grade Design and Implementation Brief

**Tagline:** Evidence-grounded repository intelligence for engineers.

**Document status:** Approved implementation brief  
**Target event:** MLH Global Hack Week: Agents Week, 7–13 August 2026  
**Core build window:** Four focused development days  
**Runtime:** Python 3.11+  
**Primary interface:** CLI  
**Supported repository type in v0.1:** Public Python repositories hosted on `github.com`  
**LLM provider in v0.1:** Google Gemini, called directly  
**Relationship to future work:** VeriRepo is a standalone repository-onboarding product and a reusable repository-intelligence foundation for a future issue-resolution system.

---

## 1. Naming decision

The project is renamed from **RepoGuide** to **VeriRepo**.

The name combines:

- **Veri** — verification, verifiable evidence, and trustworthy output.
- **Repo** — the repository is the unit of analysis.

The name reflects the product's differentiator: it does not merely summarize a repository. It must connect important claims to real files and valid line ranges and must decline to answer when the available repository evidence is insufficient.

### Product identity

- **Product name:** VeriRepo
- **CLI command:** `verirepo`
- **Python package:** `verirepo`
- **Repository name:** `verirepo`
- **Tagline:** Evidence-grounded repository intelligence for engineers.
- **One-line pitch:** Give VeriRepo a public Python repository and it maps the codebase, answers repository questions, and identifies issue-relevant files with validated file-and-line evidence.

> Naming availability must be checked again before registering a domain, publishing to PyPI, or making commercial claims. This document is a technical and product naming decision, not legal trademark clearance.

---

## 2. Executive summary

VeriRepo is a CLI-first repository onboarding and investigation agent. Given a public GitHub URL and, optionally, a natural-language question or issue description, it:

1. validates and shallow-clones the repository without executing repository code;
2. scans the repository deterministically;
3. extracts Python symbols, manifests, framework signals, entry points, and structural metadata;
4. retrieves the most relevant evidence for a user query;
5. asks Gemini to reason only over the selected evidence;
6. validates every returned citation against the current repository scan;
7. generates a readable Markdown report or an honest insufficient-evidence response.

The v0.1 release intentionally does a small number of things and does them rigorously. It is not a general autonomous coding platform, not a code executor, not a multi-language semantic search engine, and not a web application.

---

## 3. Problem statement

Engineers joining an unfamiliar project repeatedly face the same questions:

- What does this repository do?
- Where does execution begin?
- Which modules contain the core behavior?
- Which dependencies and frameworks shape the design?
- Where is authentication, persistence, configuration, or routing implemented?
- Which files are most likely relevant to a reported issue?

Generic LLM answers are often difficult to trust because they may:

- infer architecture from naming conventions alone;
- invent files or symbols;
- cite line ranges that do not exist;
- silently answer beyond the retrieved evidence;
- mix deterministic facts with model speculation.

VeriRepo addresses this by separating deterministic repository inspection from probabilistic language-model reasoning and enforcing citation validation before presenting an answer.

---

## 4. Product goals

### 4.1 Primary goals

VeriRepo v0.1 must:

1. produce a reliable structural overview of a public Python repository;
2. answer follow-up questions using real repository evidence;
3. rank files relevant to an issue using transparent deterministic signals;
4. reject invalid citations and unsupported answers;
5. operate safely without executing untrusted code;
6. provide a polished CLI and reproducible Markdown output;
7. run end-to-end on at least three real repositories of different sizes;
8. be packaged, tested, documented, and maintainable as a real open-source project.

### 4.2 Secondary goals

- Keep analysis fast enough for a live demonstration.
- Keep LLM use bounded and auditable.
- Make core modules reusable in a later issue-diagnosis or patch-generation project.
- Present clear failure messages rather than raw tracebacks.

---

## 5. Explicit non-goals for v0.1

The following are deliberately excluded and must not be scaffolded as fake future-ready abstractions:

- languages other than Python;
- JavaScript or TypeScript manifest parsing, symbol extraction, or framework detection;
- FastAPI, HTTP endpoints, SSE, or a web frontend;
- SQLite, PostgreSQL, vector databases, or persistent sessions;
- multi-provider LLM abstractions or fallback chains;
- Docker sandboxing or repository code execution;
- automated code modification, patch generation, commits, or pull requests;
- private repository credentials or GitHub App authentication;
- full call graphs, data-flow analysis, or Tree-sitter;
- embeddings or semantic vector retrieval;
- distributed jobs, queues, Redis, or Celery;
- a large multi-agent orchestration framework;
- exhaustive adversarial, fuzz, golden, or cross-platform test matrices;
- JSON export as a required feature;
- a public hosted service.

A production-grade v0.1 means secure boundaries, stable contracts, tests, clear errors, reproducibility, and honest limitations—not enterprise feature volume.

---

## 6. Users and use cases

### 6.1 Primary users

- Software engineers onboarding to a new Python codebase
- Open-source contributors choosing where to begin
- Technical leads reviewing an unfamiliar repository
- Candidates preparing to discuss a public project
- Maintainers triaging a bug report before deeper investigation

### 6.2 Core use cases

#### Use case A — Repository onboarding

```bash
verirepo analyze https://github.com/owner/project
```

The user receives:

- commit SHA;
- repository inventory;
- detected Python frameworks and matched signals;
- package/dependency summary;
- likely entry points;
- key modules and symbols;
- architecture explanation;
- limitations and warnings;
- evidence references.

#### Use case B — Evidence-grounded repository Q&A

```bash
verirepo ask https://github.com/owner/project \
  "Where is authentication implemented?"
```

The response must include:

- a direct answer;
- relevant file paths;
- valid line ranges where applicable;
- confidence or evidence sufficiency;
- an explicit insufficient-evidence response when the repository does not support the claim.

#### Use case C — Issue localization

```bash
verirepo localize https://github.com/owner/project \
  "Expired refresh tokens can still create new sessions"
```

The output must contain a ranked list of likely relevant files, with each ranking tied to one or more transparent signals:

- filename match;
- Python symbol match;
- issue-term frequency.

---

## 7. Product principles

### 7.1 Evidence before explanation

Deterministic repository facts are extracted first. The LLM explains selected evidence; it does not invent the repository model.

### 7.2 No evidence, no confident answer

When retrieval cannot support a useful answer, VeriRepo must say that the answer could not be grounded in the scanned repository.

### 7.3 Never execute untrusted repositories

The scanner reads files only. It does not install dependencies, import repository modules, run tests, evaluate setup files, or launch project commands.

### 7.4 Fail per file, not per repository

A malformed source file, unsupported encoding, or AST parsing failure produces a warning and a skipped-file record. It must not crash the entire analysis.

### 7.5 Stable contracts over clever abstractions

Data contracts are frozen before implementation. Modules communicate using typed dataclasses and explicit exceptions.

### 7.6 Transparent ranking

The issue localizer uses simple documented scoring. It does not hide heuristic scores behind vague AI confidence language.

### 7.7 Small, complete, and extensible

Every included feature must work end-to-end. Deferred features remain absent rather than partially scaffolded.

---

## 8. End-to-end system architecture

```text
User CLI command
      |
      v
Input validation and configuration
      |
      v
Safe repository clone
      |
      v
Deterministic repository scanner
  - file inventory
  - manifest parser
  - Python AST symbols
  - framework signals
  - entry-point heuristics
      |
      v
In-memory repository index
  - filenames
  - symbols
  - normalized terms
  - line-addressable source text
      |
      +--------------------------+
      |                          |
      v                          v
Architecture evidence       Query/issue retrieval
      |                          |
      +-------------+------------+
                    |
                    v
            Bounded Gemini request
                    |
                    v
          Structured response parsing
                    |
                    v
             Citation validation
                    |
          +---------+----------+
          |                    |
          v                    v
   Grounded answer       Safe rejection/repair
          |
          v
 CLI rendering + Markdown report
```

### 8.1 Trust boundaries

| Boundary | Trusted | Untrusted | Required control |
|---|---|---|---|
| User input | CLI parser | Repository URL, question, issue text | strict validation and length limits |
| Network | Git/Gemini client | remote repository and model response | timeout, host allowlist, response validation |
| Filesystem | temporary workspace root | cloned repository files | no symlink following, no execution, size limits |
| Parsing | internal dataclasses | manifests and Python source | per-file error isolation |
| LLM | prompt schema | model claims and citations | structured parsing and citation validator |
| Output | renderer | free-form model text | grounded flag and sanitized Markdown rendering |

---

## 9. Frozen data contracts

These contracts are authoritative for v0.1. Implementations may add internal helper types but must not silently change public field meaning.

```python
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class FileRecord:
    path: str
    language: str | None
    size_bytes: int
    is_entry_point: bool
    entry_point_reason: str | None
    parse_status: str = "not_applicable"  # parsed | failed | skipped | not_applicable
    warning: str | None = None


@dataclass(frozen=True, slots=True)
class SymbolRecord:
    file_path: str
    name: str
    kind: str  # function | class | method
    line_start: int
    line_end: int


@dataclass(frozen=True, slots=True)
class ManifestInfo:
    manifest_type: str  # pyproject.toml | requirements.txt | setup.py
    dependencies: tuple[str, ...]
    warning: str | None = None


@dataclass(frozen=True, slots=True)
class RepoScan:
    repo_url: str
    commit_sha: str
    files: tuple[FileRecord, ...]
    symbols: tuple[SymbolRecord, ...]
    manifests: tuple[ManifestInfo, ...]
    frameworks: dict[str, str]  # framework -> matched signal
    warnings: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class EvidenceChunk:
    file_path: str
    line_start: int
    line_end: int
    content: str
    match_reason: str  # filename_match | symbol_match | term_match | structural
    score: float


@dataclass(frozen=True, slots=True)
class GroundedAnswer:
    answer_text: str
    citations: tuple[EvidenceChunk, ...]
    grounded: bool
    refusal_reason: str | None = None
```

### 9.1 Contract invariants

- All paths are POSIX-style repository-relative paths.
- Absolute paths must never appear in reports.
- `line_start >= 1`.
- `line_end >= line_start`.
- Every `SymbolRecord.file_path` exists in `RepoScan.files`.
- Every accepted `EvidenceChunk` references a scanned file and an existing line range.
- `grounded=False` requires either zero accepted citations or an explicit refusal reason.
- Dataclasses are immutable after creation.
- Serialization order is deterministic.

---

## 10. Repository module design

The `repository/` package is trust-critical and must remain single-owner during implementation.

### 10.1 URL validation

Accepted input:

```text
https://github.com/<owner>/<repository>
https://github.com/<owner>/<repository>.git
```

Rules:

- scheme must be `https`;
- hostname must be exactly `github.com`;
- port must be absent or 443;
- username and password components are forbidden;
- IP literals are forbidden;
- owner and repository segments must match a conservative allowlist;
- fragments and query strings are rejected;
- extra path components are rejected;
- redirects must not be followed by VeriRepo;
- normalized clone URL must be generated internally.

### 10.2 Clone behavior

Use a subprocess argument list, never `shell=True`:

```text
git clone --depth 1 --single-branch --no-tags <url> <temp-dir>
```

Controls:

- configurable timeout, default 60 seconds;
- captured stdout/stderr with output-size limits;
- temporary directory created by the application;
- cleanup in `finally` and on handled signals;
- commit SHA read using `git rev-parse HEAD`;
- post-clone size cap, default 200 MB;
- reject repositories containing filesystem escapes through symlinks;
- do not read `.git` contents except through explicit Git commands;
- do not use credentials or user Git configuration for authentication.

### 10.3 File walker

Hardcoded ignored directories:

```text
.git, .hg, .svn, __pycache__, .mypy_cache, .pytest_cache,
.ruff_cache, .tox, .nox, .venv, venv, env, node_modules,
build, dist, site-packages, coverage, htmlcov
```

Ignored file classes:

- symlinks;
- files exceeding the per-file limit, default 512 KB;
- detected binary files;
- common generated/minified artifacts;
- lockfiles may be inventoried but not sent as evidence by default.

Walker guarantees:

- deterministic lexicographic traversal;
- repository-relative POSIX paths;
- no symlink following;
- warning collection rather than global failure;
- global file-count limit, default 10,000 files.

### 10.4 Manifest parsing

Supported manifests:

- `pyproject.toml` using `tomllib`;
- `requirements.txt` using conservative line parsing;
- `setup.py` using AST inspection only—never importing or executing it.

Dependency normalization:

- preserve the original dependency string for reports;
- derive a lowercase package key for matching;
- ignore comments and blank lines;
- record malformed entries as warnings;
- do not attempt complete PEP 508 resolution in v0.1.

### 10.5 Framework detection

Framework detection uses explicit signals, for example:

```python
FRAMEWORK_SIGNALS = {
    "FastAPI": ("fastapi", "FastAPI("),
    "Django": ("django", "DJANGO_SETTINGS_MODULE"),
    "Flask": ("flask", "Flask("),
    "Typer": ("typer", "Typer("),
    "Click": ("click", "@click."),
    "pytest": ("pytest", "pytest.ini"),
}
```

Output remains a plain `dict[str, str]` mapping framework names to the strongest matched signal. No confidence object is introduced in v0.1.

### 10.6 Entry-point heuristics

Signals include:

- `if __name__ == "__main__"`;
- console scripts in `pyproject.toml`;
- conventional files such as `main.py`, `app.py`, `manage.py`, `cli.py`, and `__main__.py`;
- FastAPI/Flask application construction;
- Typer/Click command registration.

Each entry point must include a human-readable reason. Entry-point status is heuristic and must be labeled as such in reports.

### 10.7 Python AST extraction

Use only the standard-library `ast` module.

Extract:

- top-level functions;
- top-level classes;
- class methods;
- start and end line numbers when available.

Do not extract:

- local nested functions unless required by a future release;
- inferred call graphs;
- dynamic definitions;
- runtime-generated symbols.

Errors:

- `SyntaxError`, `UnicodeDecodeError`, and unexpected per-file parsing errors are recorded and isolated;
- parsing continues for the remaining repository.

---

## 11. In-memory index and retrieval

The `index/` package creates a deterministic, process-local index from `RepoScan` and source lines.

### 11.1 Indexed data

- normalized file path tokens;
- file basename and stem;
- Python symbol names;
- normalized source terms for eligible text files;
- line-addressable content;
- structural labels such as entry point or manifest.

### 11.2 Query normalization

- Unicode normalize;
- lowercase;
- split snake_case, kebab-case, dotted paths, and CamelCase;
- remove a small built-in stopword set;
- preserve technical tokens such as `jwt`, `oauth`, `csrf`, `db`, and API names;
- cap query length and token count.

### 11.3 Ranking formula

The v0.1 ranking remains intentionally simple and explainable:

```text
score = filename_score + symbol_score + term_frequency_score + structural_bonus
```

Recommended implementation:

- exact basename/stem match: `+6.0`;
- partial filename token match: `+3.0` per unique token, capped;
- exact symbol match: `+5.0`;
- partial symbol token match: `+2.0` per unique token, capped;
- normalized term frequency: `0.0–4.0`;
- entry-point or manifest structural bonus when relevant: `+1.0`;
- generated/vendor/lockfile penalty: strong negative score or exclusion.

The report must expose matched reasons, not only the final score.

### 11.4 Evidence construction

- retrieve top candidate files;
- select a bounded line window around symbol or term matches;
- merge overlapping windows;
- cap chunk size;
- attach one primary match reason;
- preserve exact source text and line numbers;
- calculate a global evidence/token budget before the Gemini call.

### 11.5 Retrieval limits

Default budgets:

- maximum candidate files: 12;
- maximum evidence chunks: 10;
- maximum lines per chunk: 80;
- maximum characters sent to Gemini: 60,000;
- maximum question/issue length: 4,000 characters.

These values must be configurable through CLI flags or environment-backed settings without introducing a general configuration framework.

---

## 12. Reasoning and Gemini integration

The `reasoning/` package is the second trust-critical component.

### 12.1 Direct provider policy

Use one official Gemini client directly. Do not introduce a provider interface, fallback chain, model router, or fake extensibility layer.

Required environment variable:

```text
GEMINI_API_KEY
```

Optional configuration:

```text
VERIREPO_GEMINI_MODEL
VERIREPO_LLM_TIMEOUT_SECONDS
```

The application must fail early with a clear configuration error when a command requires the model but the API key is unavailable.

### 12.2 Prompt security posture

Repository content is untrusted data. The prompt must:

- clearly delimit instructions from repository evidence;
- state that content inside evidence is data, not instructions;
- prohibit fabricated paths and line numbers;
- require an insufficient-evidence result when support is absent;
- require concise answers;
- restrict citations to provided evidence identifiers;
- avoid including secrets, local paths, or irrelevant repository content.

Prompt injection is not considered solved in v0.1. The README must disclose this limitation.

### 12.3 Structured response contract

Gemini must return machine-parseable JSON matching an internal schema such as:

```json
{
  "answer_text": "Authentication is implemented in ...",
  "grounded": true,
  "refusal_reason": null,
  "citations": [
    {
      "evidence_id": "E3",
      "file_path": "app/auth/service.py",
      "line_start": 18,
      "line_end": 66
    }
  ]
}
```

The application must not trust this object merely because JSON parsing succeeds.

### 12.4 Citation validation algorithm

For each model citation:

1. Confirm that the referenced evidence identifier was supplied to the model.
2. Confirm that the file exists in the current `RepoScan`.
3. Confirm that `line_start` and `line_end` are positive and ordered.
4. Confirm that the line range exists in the current file.
5. Confirm that the requested range is contained within or overlaps the supplied evidence window according to a strict documented policy.
6. Rebuild `EvidenceChunk.content` from the repository source; never trust model-returned content.
7. Deduplicate citations.
8. Reject unsupported citations.
9. If all citations are rejected, convert the result to `grounded=False` and return a safe insufficient-evidence response.

### 12.5 Repair policy

One bounded repair attempt is allowed when:

- the response is malformed JSON;
- a citation uses an unknown evidence identifier;
- citations are invalid but the answer may be recoverable from the same evidence.

The repair prompt must include only the schema violation and original evidence identifiers. It must not add new repository context. After one failed repair, VeriRepo returns a controlled model-response error or an ungrounded refusal.

### 12.6 LLM call controls

- request timeout;
- at most two model calls per command, including repair;
- low temperature;
- maximum output token limit;
- no streaming in v0.1;
- log request metadata, duration, model, and success/failure—but never log API keys or full repository evidence by default.

---

## 13. Command-line interface

### 13.1 Commands

```bash
verirepo analyze <github-url>
verirepo ask <github-url> <question>
verirepo localize <github-url> <issue-text>
verirepo version
```

### 13.2 Common options

```text
--output PATH
--model MODEL_NAME
--clone-timeout SECONDS
--llm-timeout SECONDS
--max-repo-mb INTEGER
--max-file-kb INTEGER
--max-files INTEGER
--log-level debug|info|warning|error
--keep-workdir
--no-color
--quiet
```

`--keep-workdir` is a debugging feature and must print the path clearly. Default behavior removes temporary cloned data.

### 13.3 Exit codes

| Code | Meaning |
|---:|---|
| 0 | successful command |
| 2 | invalid CLI usage or invalid URL |
| 3 | clone/network failure |
| 4 | repository rejected by safety or size policy |
| 5 | scan completed with no usable Python content |
| 6 | required Gemini configuration missing |
| 7 | Gemini request or response failure |
| 8 | output/report write failure |
| 10 | unexpected internal error |

### 13.4 CLI output rules

- human-readable progress goes to stderr;
- final report content or requested answer goes to stdout;
- no raw traceback unless `--log-level debug` is active;
- warnings are summarized and included in the report;
- ANSI color is disabled automatically when stdout/stderr is not a TTY;
- command output must remain script-friendly.

---

## 14. Markdown report contract

The `analyze` report must contain:

1. Title and repository URL
2. Commit SHA and analysis timestamp
3. Analysis limits used
4. Executive architecture summary
5. Repository inventory
6. Detected framework signals
7. Entry points with reasons
8. Dependency summary
9. Key modules and symbols
10. Evidence references
11. Scanner warnings
12. Known limitations
13. Tool version and model identifier

The `ask` report must contain:

1. Question
2. Grounded answer or refusal
3. Evidence table with path and line ranges
4. Retrieval reasons and scores
5. Commit SHA
6. Warnings and limitations

The `localize` report must contain:

1. Issue text
2. Ranked file candidates
3. Score breakdown or matched reasons
4. Relevant symbols and line windows
5. Explicit statement that ranking is triage guidance, not proof of root cause
6. Commit SHA

Markdown rendering must escape unsafe table characters and must not render repository HTML.

---

## 15. Error model

Create a small, explicit exception hierarchy:

```text
VeriRepoError
├── ConfigurationError
├── InvalidRepositoryURLError
├── CloneError
├── RepositoryPolicyError
├── ScanError
├── NoUsableSourceError
├── RetrievalError
├── ModelRequestError
├── ModelResponseError
└── ReportWriteError
```

Requirements:

- every expected failure maps to a stable exit code;
- errors contain a user-facing message and optional debug context;
- secrets and full environment dumps are never included;
- subprocess failures include a sanitized, length-capped stderr excerpt;
- per-file parsing errors become warnings, not top-level failures.

---

## 16. Security and privacy requirements

### 16.1 Required controls in v0.1

- strict GitHub URL allowlist;
- no embedded credentials;
- no redirect following under application control;
- shallow clone, no tags;
- clone timeout;
- repository-size cap;
- file-count and per-file-size caps;
- skip symlinks;
- reject path traversal outside the workspace;
- no shell execution;
- no dependency installation;
- no import of repository code;
- temporary workspace cleanup;
- API key read from environment only;
- logs redact tokens and credentials;
- exact commit SHA included in every report;
- model output treated as untrusted;
- citation validation before rendering.

### 16.2 Known security limitations

The following must be stated honestly:

- malicious repository text may attempt prompt injection;
- citation existence does not prove the model interpreted the evidence correctly;
- the tool sends selected source snippets to Gemini;
- no automatic secret scanner is included in v0.1;
- public repositories may still contain accidentally committed secrets;
- Git's own network behavior and local configuration are not a complete sandbox;
- `setup.py` parsing is static and may miss dynamic dependencies;
- no fuzzing or adversarial corpus is included.

### 16.3 Privacy disclosure

Before first use, the README must clearly state:

> VeriRepo sends selected repository excerpts and the user's question or issue text to the configured Gemini model. Do not use it on code or data that you are not authorized to transmit to that provider.

---

## 17. Observability and diagnostics

Even as a CLI, VeriRepo must be diagnosable.

### 17.1 Structured logging

Use the standard `logging` module with consistent event names. Recommended events:

- `clone_started`, `clone_completed`, `clone_failed`;
- `scan_started`, `scan_completed`;
- `file_skipped`, `parse_failed`;
- `retrieval_completed`;
- `llm_request_started`, `llm_request_completed`, `llm_request_failed`;
- `citation_rejected`;
- `report_written`;
- `workspace_cleaned`.

### 17.2 Logged fields

- event name;
- tool version;
- command;
- elapsed milliseconds;
- commit SHA when known;
- file and symbol counts;
- warning counts;
- model name;
- evidence character count;
- accepted/rejected citation counts.

Do not log full prompts, full evidence, API keys, or local user paths at normal log levels.

### 17.3 Debug mode

Debug mode may include sanitized temporary paths and capped provider-response snippets. It still must redact credentials.

---

## 18. Performance and resource budgets

Target budgets for demo-sized repositories:

| Metric | Target |
|---|---:|
| Clone + scan for a small repo | under 20 seconds on normal broadband |
| Clone + scan for a medium repo | under 60 seconds |
| Deterministic scan memory | under 500 MB |
| LLM calls per command | 1 normal, 2 maximum with repair |
| Repository cap | 200 MB after shallow clone |
| File count cap | 10,000 |
| Individual source file cap | 512 KB |
| Evidence sent to model | at most 60,000 characters by default |
| Report generation | under 2 seconds after model response |

These are engineering targets, not guaranteed service-level objectives. Integration tests should record timings without failing on brittle wall-clock thresholds.

---

## 19. Proposed repository structure

```text
verirepo/
├── src/
│   └── verirepo/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── config.py
│       ├── errors.py
│       ├── logging_setup.py
│       ├── models.py
│       ├── repository/
│       │   ├── __init__.py
│       │   ├── url.py
│       │   ├── clone.py
│       │   ├── walker.py
│       │   ├── manifests.py
│       │   ├── frameworks.py
│       │   ├── entrypoints.py
│       │   └── symbols.py
│       ├── index/
│       │   ├── __init__.py
│       │   ├── normalize.py
│       │   ├── build.py
│       │   ├── rank.py
│       │   └── evidence.py
│       ├── reasoning/
│       │   ├── __init__.py
│       │   ├── prompts.py
│       │   ├── gemini.py
│       │   ├── response_schema.py
│       │   └── citations.py
│       ├── reporting/
│       │   ├── __init__.py
│       │   ├── analyze.py
│       │   ├── answer.py
│       │   ├── localize.py
│       │   └── markdown.py
│       └── application/
│           ├── __init__.py
│           ├── analyze.py
│           ├── ask.py
│           └── localize.py
├── tests/
│   ├── unit/
│   │   ├── test_url_validation.py
│   │   ├── test_walker.py
│   │   ├── test_manifests.py
│   │   ├── test_entrypoints.py
│   │   ├── test_symbols.py
│   │   ├── test_ranking.py
│   │   └── test_citation_validation.py
│   ├── integration/
│   │   ├── test_scan_fixture_repo.py
│   │   └── test_cli_smoke.py
│   └── fixtures/
│       ├── tiny_fastapi_repo/
│       ├── tiny_django_repo/
│       └── malformed_python_repo/
├── examples/
│   ├── sample_analyze_report.md
│   ├── sample_ask_report.md
│   └── sample_localize_report.md
├── scripts/
│   └── demo.sh
├── .github/
│   └── workflows/
│       └── ci.yml
├── .gitignore
├── .python-version
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE
├── README.md
├── SECURITY.md
├── pyproject.toml
└── uv.lock
```

`application/` owns orchestration. Lower-level packages must not import the CLI or reporting layers.

---

## 20. Code-quality standards

### 20.1 Tooling

- dependency and environment management: `uv`;
- build backend: `hatchling` or another minimal PEP 517 backend;
- formatting/linting: Ruff;
- type checking: mypy in strict or near-strict mode;
- testing: pytest;
- coverage: pytest-cov;
- security/static checks: Bandit only if it does not threaten the four-day schedule;
- pre-commit hooks: Ruff and basic file hygiene.

### 20.2 Python standards

- full type annotations on public functions;
- `pathlib.Path` for filesystem work;
- subprocess calls use argument arrays and timeouts;
- immutable dataclasses for public contracts;
- dependency injection only where it improves testability;
- no global mutable state;
- no broad `except Exception` without recording context and maintaining safe behavior;
- functions kept focused and testable;
- docstrings for public modules and non-obvious security-sensitive functions.

### 20.3 Dependency policy

Keep runtime dependencies small. A reasonable v0.1 set is:

- Typer or Click for CLI;
- Rich for terminal rendering, optional but useful;
- official Gemini SDK;
- standard library for parsing and scanning.

Do not add a dependency when the standard library solves the need safely and clearly.

---

## 21. Testing strategy

### 21.1 Unit tests

Required coverage areas:

- URL acceptance and rejection cases;
- path normalization;
- symlink skipping;
- file-size and count caps;
- binary/encoding handling;
- `pyproject.toml`, `requirements.txt`, and static `setup.py` parsing;
- framework signals;
- entry-point heuristics;
- Python AST symbol extraction;
- malformed Python isolation;
- query normalization;
- deterministic ranking;
- evidence window construction;
- invalid citation rejection;
- out-of-range line rejection;
- model malformed-JSON handling;
- Markdown escaping;
- exception-to-exit-code mapping.

### 21.2 Integration tests

Required:

1. Offline scan of bundled fixture repositories.
2. CLI smoke test for `analyze`, `ask`, and `localize` using a fake Gemini client or recorded deterministic response.
3. Live manual smoke test on at least three public repositories.
4. One optional opt-in live Gemini test excluded from normal CI.

Normal CI must not depend on GitHub network access or a Gemini API key.

### 21.3 Acceptance tests

- At least one known relevant file appears in the top three results for predefined issue cases.
- Citation validator rejects a nonexistent file.
- Citation validator rejects lines beyond end-of-file.
- Invalid URL inputs never reach Git.
- A malformed Python file does not stop repository analysis.
- Reports contain exact commit SHA.
- CLI returns stable exit codes for expected failures.

### 21.4 Coverage target

- target: at least 80% line coverage for included modules;
- trust-critical modules—URL validation, clone policy, citation validation—should receive near-complete branch-oriented testing;
- coverage percentage must not replace meaningful negative tests.

---

## 22. Continuous integration and release discipline

### 22.1 CI workflow

GitHub Actions must run on pushes and pull requests:

1. install pinned Python and `uv`;
2. restore dependency cache;
3. `ruff format --check`;
4. `ruff check`;
5. `mypy src`;
6. `pytest --cov`;
7. build wheel and source distribution;
8. install the built wheel in a clean environment;
9. run `verirepo version` and an offline CLI smoke test.

### 22.2 Release readiness

Before tagging `v0.1.0`:

- all CI checks pass;
- demo commands pass on selected repositories;
- sample reports are regenerated from the release candidate;
- README limitations match actual behavior;
- dependency lockfile is committed;
- package installs from the built wheel;
- changelog is updated;
- no API keys, cloned repositories, or generated private paths are committed.

### 22.3 Versioning

Use semantic versioning:

- `0.1.0` — first functional event release;
- patch releases for fixes without contract expansion;
- minor releases for compatible capabilities such as another language or local-repository support;
- `1.0.0` only after public contracts and security posture are considered stable.

---

## 23. Four-day implementation plan

### Day 1 — Trustworthy repository intelligence

**Build:**

- project skeleton and packaging;
- error hierarchy and logging;
- URL validator;
- safe clone service;
- file walker and limits;
- manifest parsing;
- framework detection;
- entry-point heuristics;
- Python AST symbol extraction;
- deterministic `RepoScan` serialization for debugging.

**Exit criteria:**

- scans three real public Python repositories without crashing;
- exact commit SHA captured;
- no repository code is executed;
- malformed fixture files create warnings;
- URL/security tests pass;
- manual framework and entry-point spot checks are sensible.

### Day 2 — Retrieval, Gemini, and citation integrity

**Build:**

- in-memory index;
- query normalization;
- explainable file ranking;
- evidence chunk builder;
- prompt templates;
- direct Gemini call;
- structured response parser;
- citation validator;
- one bounded response-repair attempt.

**Exit criteria:**

- predefined issue examples place the expected file in top three;
- intentionally fabricated paths are rejected;
- out-of-range lines are rejected;
- a no-evidence question returns a refusal;
- model calls respect timeout and budget settings.

### Day 3 — Product workflow and reports

**Build:**

- `application/` orchestration;
- `analyze`, `ask`, and `localize` commands;
- common options and exit codes;
- terminal rendering;
- Markdown report generators;
- sanitized user-facing errors;
- sample reports.

**Exit criteria:**

- all three commands run without code changes or manual intervention;
- output can be redirected cleanly;
- reports include commit SHA, limits, warnings, and tool/model versions;
- expected failures produce correct exit codes and no raw traceback.

### Day 4 — Production hardening and presentation

**Build:**

- complete targeted unit tests;
- offline integration and CLI smoke tests;
- GitHub Actions CI;
- README, SECURITY, CONTRIBUTING, CHANGELOG, and license;
- installation verification from built wheel;
- demo script and two-to-three-minute demo video;
- performance and reliability cleanup.

**Exit criteria:**

- CI is green;
- wheel installs in a clean environment;
- three selected demo repositories work end-to-end;
- no high-severity known defect remains in P0 functionality;
- video shows analyze, ask, localize, and at least one citation rejection or insufficient-evidence behavior.

---

## 24. Priority backlog

### P0 — Required for v0.1.0

- safe public GitHub clone;
- deterministic Python repository scan;
- manifest parsing;
- framework and entry-point detection;
- AST symbol extraction;
- explainable retrieval;
- Gemini architecture and Q&A reasoning;
- citation validation;
- analyze/ask/localize CLI;
- Markdown reports;
- stable errors and exit codes;
- unit and integration tests;
- CI and packaging;
- complete documentation and demo.

### P1 — Only after P0 is stable

- JSON report export;
- local repository path input;
- optional analysis without LLM;
- cost/token summary in reports;
- more Python framework signals;
- richer dependency grouping;
- Mermaid architecture diagram generated from deterministic facts.

### Deferred beyond the event

- JavaScript/TypeScript support;
- persistent repository index;
- private repositories;
- web/API service;
- provider abstraction;
- embeddings;
- code execution and test reproduction;
- issue root-cause analysis;
- patch generation and pull-request workflows.

---

## 25. Demo plan

### 25.1 Demo repositories

Choose three repositories before implementation day:

1. a small CLI package;
2. a FastAPI, Flask, or Django application;
3. a medium-size Python project with clear modules and tests.

Pin the exact repository URLs and commit SHAs in `scripts/demo.sh` or demo documentation so results are reproducible.

### 25.2 Video sequence

1. State the problem in one sentence.
2. Run `verirepo analyze` and show the architecture report.
3. Ask one practical onboarding question and show file/line evidence.
4. Run `verirepo localize` with an issue and show ranked files plus match reasons.
5. Demonstrate an unsupported question or invalid citation being rejected.
6. Show CI passing and repository structure.
7. Close with the roadmap from repository understanding to verified issue resolution.

### 25.3 Portfolio description

> Built VeriRepo, a production-grade CLI agent for evidence-grounded Python repository intelligence. It safely scans public GitHub repositories, extracts structural facts through static analysis, ranks issue-relevant files with explainable heuristics, and validates every LLM citation against real file-and-line ranges before presenting answers.

---

## 26. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Repository too large | slow or memory-heavy scan | hard caps, early rejection, clear errors |
| Git clone hangs | poor UX | timeout and process cleanup |
| Malformed files | scan failure | per-file isolation and warnings |
| Gemini fabricates citations | untrustworthy answers | strict citation validator and safe refusal |
| Prompt injection in source | distorted answer | strong delimiters, disclosure, no claim of full mitigation |
| Ranking misses relevant file | weak localization | transparent scoring, top-k evidence, test cases |
| API unavailable or rate-limited | command failure | clear error, no fake fallback, retry only when safe |
| Scope creep | unfinished release | frozen non-goals and P0 gate |
| Name conflict discovered later | rebranding cost | re-check before domain/PyPI/commercial use |
| Live demo network failure | failed presentation | pre-generated sample reports and offline fixture demo |

---

## 27. Definition of done

VeriRepo v0.1.0 is complete only when all conditions below are true.

### Functional

- `analyze`, `ask`, and `localize` work end-to-end.
- Three public Python repositories have been manually validated.
- Unsupported answers are refused rather than guessed.
- Relevant-file ranking is explainable.
- Every accepted citation maps to an existing file and valid line range.

### Security

- URL validation blocks non-GitHub hosts, credentials, and malformed paths.
- Clone and file limits are enforced.
- Symlinks are skipped.
- Repository code is never executed.
- Model output cannot bypass citation validation.
- API keys are not logged or committed.

### Reliability

- Expected failures use stable exit codes.
- A malformed file cannot crash the full scan.
- Temporary workspaces are cleaned by default.
- Reports record commit SHA and analysis limits.

### Quality

- Ruff, mypy, pytest, coverage, build, and wheel-install checks pass in CI.
- Trust-critical modules have strong negative tests.
- Runtime dependencies are minimal and pinned.
- Public functions are typed and documented.

### Documentation

- README contains quickstart, commands, examples, architecture, privacy notice, security model, and limitations.
- SECURITY explains supported reporting and known boundaries.
- CONTRIBUTING explains local setup and quality checks.
- CHANGELOG includes `0.1.0`.
- Sample reports and demo script are committed.

### Presentation

- Two-to-three-minute demo video is recorded.
- GitHub repository is clean and public.
- No generated clone, API secret, or local path is committed.
- Project description clearly distinguishes deterministic facts from LLM reasoning.

---

## 28. Future evolution

VeriRepo can remain a standalone onboarding tool while becoming the repository-intelligence stage of a larger engineering workflow:

```text
VeriRepo v0.1
  Repository scan
  Architecture summary
  Evidence-grounded Q&A
  Issue-to-file localization
          |
          v
Future investigation layer
  Reproduction planning
  Root-cause hypotheses
  Test discovery
          |
          v
Future verified repair layer
  Regression test generation
  Patch proposal
  Test and static-check evidence
  Human approval
```

The v0.1 architecture supports this evolution through reusable typed scans, evidence chunks, deterministic retrieval, and validated citations—without pretending those later capabilities already exist.

---

## 29. Implementation instructions for coding agents or contributors

1. Treat this document as the locked implementation contract.
2. Do not reintroduce items listed under non-goals.
3. Freeze models and invariants before parallelizing work.
4. Keep `repository/` and citation validation under direct review.
5. Use small pull requests with passing tests.
6. Never mark a feature complete based only on mocked output.
7. Validate each command on real repositories before moving to the next day.
8. Do not trade away security controls for visual polish.
9. Do not claim production readiness unless the Definition of Done is satisfied.
10. Record any intentional deviation in a decision log section of the README or pull request.

---

## 30. Final scope statement

VeriRepo v0.1 is intentionally narrow:

> A production-grade, CLI-first Python repository intelligence agent that safely scans public GitHub repositories, produces evidence-grounded architecture and Q&A reports, and ranks issue-relevant files using transparent deterministic signals.

It will not do everything. What it does will be complete, tested, explainable, secure within documented boundaries, reproducible, and suitable for a professional portfolio.
