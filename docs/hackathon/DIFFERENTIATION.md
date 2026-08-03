# Product differentiation

## What this project does not claim

It does not claim to be the first tool that can discuss a repository, generate code, or work on GitHub issues. IDE assistants, repository-chat products, and autonomous coding agents already exist.

## The focused claim

Verified Repair Agent focuses on a narrower trust problem:

> Before changing unfamiliar code, can an agent produce a bounded, reproducible, evidence-backed repair plan and stop honestly when the repository does not support a conclusion?

## Differentiators in the hackathon release

| Dimension | Verified Repair Agent approach |
|---|---|
| Model access | Free local Ollama by default; optional hosted provider |
| Agent loop | Model-selected read-only tools with hard budgets |
| Repository scope | Whole-project targeted retrieval, not full-repo prompt dumping |
| Evidence | Commit-pinned file and line references validated locally |
| Planning | Incremental hypothesis, change, and verification records |
| Failure behavior | Human-input, insufficient-evidence, unsupported, and provider-failure states |
| Auditability | Operational tool trace plus Markdown and JSON run records |
| Current safety boundary | No code execution or target modification |
| Future direction | Sandboxed reproduce → patch → verify with human approval |

## Why a developer might use it

- onboarding to an unfamiliar Python repository;
- triaging a bug report before assigning engineering work;
- identifying likely files and missing regression tests;
- generating a reviewable investigation artifact;
- keeping proprietary code local when a local model is configured;
- avoiding a premature AI-generated patch when evidence is weak.
