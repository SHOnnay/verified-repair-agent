# Two-and-a-half-minute demo script

## 0:00–0:15 — Problem

“Hi, this is my project for MLH Global Hack Week: Agents. Coding assistants often jump straight from a bug report to a patch. But before changing unfamiliar code, engineers need evidence: where is the behavior implemented, what contradicts the first hypothesis, and how should a fix be verified?”

## 0:15–0:30 — Product

“Verified Repair Agent is a local-first, read-only agent that turns a repository and issue into an evidence-backed repair plan. It runs with Ollama, requires no paid API key, and does not execute or modify the target repository.”

## 0:30–0:45 — Controlled issue

Show the open issue in `orderflow-repair-demo`:

- sale orders accept zero or negative quantities;
- the service should raise `InvalidQuantityError`;
- the signed pricing utility must remain unchanged.

Mention that the existing tests are green, so the agent must inspect source, docs, and tests rather than simply reading a failure.

## 0:45–1:00 — Readiness

Run:

```bash
verirepo doctor
```

Highlight:

- provider: Ollama;
- model: `qwen3.5:9b`;
- structured round trip: ready;
- no hosted API key.

## 1:00–1:35 — Agent run

Run:

```bash
verirepo plan https://github.com/SHOnnay/orderflow-repair-demo \
  --issue-file DEMO_ISSUE.md \
  --output repair-plan.md \
  --json-output repair-run.json \
```

Show the operational trace. Emphasize that the model chooses bounded tools, reads exact sections, records one hypothesis/change/verification step at a time, and cannot execute arbitrary commands.

## 1:35–2:05 — Evidence-backed result

Open the plan and highlight:

- pinned repository commit;
- preferred root-cause hypothesis;
- citations to service, domain errors, API mapping, docs, and tests;
- preservation of signed pricing behavior;
- minimal proposed change;
- zero and negative regression tests;
- explicit risks and unknowns.

## 2:05–2:20 — Safety outcome

Show a saved insufficient-evidence or prompt-injection safety run. Explain:

“The agent is allowed to stop. It never converts missing evidence into a confident repair claim.”

## 2:20–2:30 — Roadmap

“The next milestone adds an isolated worktree and sandbox so the agent can reproduce, patch, and verify safely. This release deliberately stops at the trust boundary.”
