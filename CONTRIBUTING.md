# Contributing to VeriRepo

VeriRepo favors small, reviewable changes that preserve deterministic evidence and clear
security boundaries.

## Before coding

1. Read `docs/PROJECT_BRIEF.md` and the explicit v0.1 non-goals.
2. Write down changed contracts, trust boundaries, resource costs, and failure modes.
3. Consult current primary documentation for Git, Python, Gemini, and any dependency being
   changed.
4. Add tests for normal behavior, malformed input, boundaries, and security regressions.
5. Do not add deferred frameworks, services, databases, languages, or provider abstractions
   without an approved scope change.

## Local checks

```bash
uv sync --all-groups
uv run ruff format .
uv run ruff check .
uv run mypy src
uv run pytest --cov=verirepo --cov-report=term-missing
uv run bandit -r src/verirepo -c pyproject.toml
uv build
```

Coverage must remain at or above 80%. A passing percentage does not replace meaningful
assertions around safety and correctness.

## Pull requests

A pull request should include:

- the problem and intended behavior;
- architecture/security considerations;
- tests added and commands run;
- documentation changes;
- known limitations or follow-up work;
- confirmation that cloned repository code is still never executed.

Do not commit credentials, generated reports containing sensitive content, virtual
environments, build artifacts, or local caches.
