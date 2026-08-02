# Model Compatibility Notes

## Structured-output modes

VeriRepo's Ollama backend uses two safe modes:

1. **Native schema mode** — pass the exact JSON schema in `format` when Ollama accepts it.
2. **Validated JSON fallback mode** — use `format: "json"`, repeat the response contract in the prompt, parse exactly one JSON object, and validate it locally.

`verirepo doctor` probes both modes and reports the selected runtime mode.

## Root compatibility findings

On Ollama `0.31.1`, exact native schemas remain inconsistent across response shapes and prompt sizes:

- larger schemas can still fail grammar initialization outright;
- some native-schema planning probes pass, then fail on real planning prompts;
- smaller models frequently echo prompt wrapper keys or omit required fields unless the backend normalizes a few safe aliases.

The backend now adds three deterministic compatibility shims before validation:

- expand a top-level `arguments` object into allowed action fields;
- map `reason` to `action_reason` when that alias is the only missing field;
- drop known prompt-echo wrapper keys such as `response`, `result`, and `tool_output` before strict schema validation.

Planning actions now prefer validated JSON fallback mode by default because it was more stable than native schema mode in live certification.

## Tested local models on this workstation

| Model | Installed | `doctor` | Selected mode | Controlled known-issue result | Notes |
|---|---|---|---|---|---|
| `qwen3.5:9b` | Yes | Ready | `mixed` (planning uses `validated_json_fallback`) | **`plan_ready` (certified)** | **Certified planning model.** Produced a correct `plan_ready` plan for the controlled fixture issue on this workstation (8 steps: preferred hypothesis, `modify` change intent, required `regression_test`). Public-repo run on `pallets/itsdangerous` ended in an honest `insufficient_evidence` refusal. Default configured model. |
| `qwen2.5:3b` | Yes | Ready | `validated_json_fallback` | `provider_failure` | **Experimental, not supported.** Native schema unsupported (grammar initialization fails); every controlled run ended in `provider_failure` at the first decision (missing `query`, flattened record objects, hallucinated evidence IDs rejected by trusted validation). |
| `phi3.5:3.8b` | Yes | Ready | `validated_json_fallback` | `provider_failure` | Experimental. Not good enough for a certified `plan_ready` result. |
| `llama3.2:1b` | Yes | not tested | unknown | `provider_failure` | Installed but not part of milestone certification. |

## Operational guidance

- Default local mode requires no Gemini key.
- Loopback-only Ollama remains the default security boundary.
- Smaller free models may need a higher `VERIREPO_PROVIDER_TIMEOUT_MS` for longer prompts.
- Passing `doctor` means the model completed a real structured-output round trip, not just that the server is reachable.
- Fallback mode preserves safety: invalid actions, malformed JSON, trailing content, schema-invalid outputs, and prompt-echo noise are still rejected unless they can be normalized deterministically without inventing content.

## Current limitations

- The certified planning model on this workstation is `qwen3.5:9b`; it produced a correct `plan_ready` plan for the controlled fixture issue, and an honest bounded refusal on a public repository. The result is scoped to this hardware and Ollama `0.31.1`.
- `qwen2.5:3b` is experimental and not supported: it stays bounded and auditable, but every controlled planning run ended in `provider_failure` on schema-invalid output instead of a validated plan.
- `phi3.5:3.8b` and `llama3.2:1b` are experimental and are not part of milestone certification.
- Passing `doctor` establishes protocol compatibility, not repair-plan quality; live planning quality must be certified separately against known issues and evidence.

## Repair-planning schema

Milestone 2 adds `ModelPlanningDecision`, which is more complex than the earlier investigation action schema. The Ollama backend now probes this exact schema as part of `doctor`, records the selected runtime mode in each repair-planning run, and prefers validated JSON fallback for planning so that malformed native-schema behavior does not silently bypass local validation. Live planning quality still must be certified separately against known issues and evidence.
## Milestone 2.1 planner-reliability architecture

The original Milestone 2 planner required one model response to contain hypotheses, evidence citations, planned changes, verification steps, risks, assumptions, open questions, and final status. That response contract was safe after validation but too demanding for the tested free local models.

Milestone 2.1 changes the protocol to small validated records:

```text
read/search action
  → record one hypothesis
  → record one planned change
  → record one verification step
  → deterministic final assembly
```

The model-facing schema no longer contains a monolithic `plan` payload. Each accepted record is immediately resolved against the currently visible evidence and stored as a trusted immutable object. Later prompt-window trimming cannot invalidate an already resolved evidence reference.

`finish_plan` now carries only optional plan metadata. The controller selects the highest-confidence recorded hypothesis when no valid preference is supplied. If the action budget ends after the ledger is already complete, trusted code may finalize it and records that fact as a risk note. An incomplete ledger still ends as `insufficient_evidence`.

This design improves small-model reliability without accepting unvalidated prose, weakening citation rules, or pretending that repeated loops guarantee correctness. Live local-model certification remains required.

