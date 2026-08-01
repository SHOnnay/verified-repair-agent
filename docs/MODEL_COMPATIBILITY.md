# Model Compatibility Notes

## Structured-output modes

VeriRepo's Ollama backend uses two safe modes:

1. **Native schema mode** — pass the exact JSON schema in `format` when Ollama accepts it.
2. **Validated JSON fallback mode** — use `format: "json"`, repeat the response contract in the prompt, parse exactly one JSON object, and validate it locally.

`verirepo doctor` probes both modes and reports the selected runtime mode.

## Root compatibility finding

On Ollama `0.31.1`, the exact native schemas used by VeriRepo can fail grammar initialization because the generated grammar includes large repetition counts such as:

- `answer_text` with `maxLength=16000`
- `refusal_reason` with `maxLength=2000`
- `query` with `maxLength=4000`

Observed Ollama server log excerpt:

```text
parse: error parsing grammar: number of repetitions exceeds sane defaults, please reduce the number of repetitions
answer-text ::= "\"" char{1,16000} "\""
failed to parse grammar
srv    send_error: task id = 13, error: Failed to initialize samplers: failed to parse grammar
```

Because of that, the backend now probes native support and falls back automatically when the exact schema is incompatible with Ollama's grammar parser.

## Tested local models on this workstation

| Model | Installed | `doctor` | Selected mode | `analyze` on `pallets/itsdangerous` | `investigate` on `pallets/itsdangerous` | Notes |
|---|---|---|---|---|---|---|
| `qwen3.5:9b` | No | Fails | n/a | not run | not run | Default configured model. Not auto-downloaded. Official download is about 6.6 GB. |
| `qwen2.5:3b` | Yes | Ready | `validated_json_fallback` | Succeeds | Completes bounded loop; stops at `step_budget_exhausted` | Free local profile validated end-to-end without any hosted API key. |
| `phi3.5:3.8b` | Yes | Ready | `validated_json_fallback` | Succeeds | not certified | Free local profile validated for doctor and analyze. |
| `llama3.2:1b` | Yes | not tested | unknown | not run | not run | Installed but not part of milestone validation. |

## Operational guidance

- Default local mode requires no Gemini key.
- Loopback-only Ollama remains the default security boundary.
- Smaller free models may need a higher `VERIREPO_PROVIDER_TIMEOUT_MS` for longer prompts.
- Passing `doctor` means the model completed a real structured-output round trip, not just that the server is reachable.
- Fallback mode preserves safety: invalid actions, malformed JSON, trailing content, and schema-invalid outputs are still rejected.

## Current limitations

- The default configured model `qwen3.5:9b` is still not installed on this machine.
- Smaller local models can complete the protocol, but answer quality remains limited.
- The current `investigate` run on `qwen2.5:3b` stays bounded and auditable but does not yet finish with a grounded answer on the demo repository.
