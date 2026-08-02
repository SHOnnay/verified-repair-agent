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

| Model | Installed | `doctor` | Selected mode | Live `plan` result on `pallets/itsdangerous` | Notes |
|---|---|---|---|---|---|
| `qwen3.5:9b` | Yes | Ready | `mixed` | `provider_failure` on tested planning prompts | Default configured model. Installed locally during certification. Doctor passed, but live planning still returned malformed or schema-invalid outputs. |
| `qwen2.5:3b` | Yes | Ready | `validated_json_fallback` | `insufficient_evidence` on tested planning prompts | Most reliable small free local profile on this workstation. Stayed bounded and auditable without any hosted API key. |
| `phi3.5:3.8b` | Yes | Ready | `validated_json_fallback` | `insufficient_evidence` or `provider_failure` | Better than raw grammar failure, but still not good enough for a certified `plan_ready` result. |
| `llama3.2:1b` | Yes | not tested | unknown | not run | Installed but not part of milestone certification. |

## Operational guidance

- Default local mode requires no Gemini key.
- Loopback-only Ollama remains the default security boundary.
- Smaller free models may need a higher `VERIREPO_PROVIDER_TIMEOUT_MS` for longer prompts.
- Passing `doctor` means the model completed a real structured-output round trip, not just that the server is reachable.
- Fallback mode preserves safety: invalid actions, malformed JSON, trailing content, schema-invalid outputs, and prompt-echo noise are still rejected unless they can be normalized deterministically without inventing content.

## Current limitations

- No installed local model has yet produced a certified live `plan_ready` output for the Milestone 2 repair-planning flow on this workstation.
- `qwen3.5:9b` now installs and passes `doctor`, but live planning quality is still not sufficient.
- `qwen2.5:3b` stays bounded and auditable, but repeatedly exhausts the planning budget on the tested public repository instead of producing a validated plan.
- Passing `doctor` establishes protocol compatibility, not repair-plan quality.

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

