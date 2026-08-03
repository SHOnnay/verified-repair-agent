# Certified provider check — `verirepo doctor`

Run with the certified local planning model `qwen3.5:9b`.

| Field | Value |
|---|---|
| Provider | `ollama` (local, no hosted API key) |
| Model | `qwen3.5:9b` (parameter size 9.7B, quantization Q4_K_M, context 262144) |
| Ollama reachability | Reachable (local endpoint `http://127.0.0.1:11434`) |
| Model availability | Available (loaded/quantized Q4_K_M) |
| Structured-output mode | Native schema supported (small/action/grounded/planning probes all succeeded) |
| Validated JSON fallback | Supported (action/grounded/planning fallback probes all succeeded) |
| Selected runtime mode | `mixed` (planning uses `validated_json_fallback`) |
| Readiness result | **Ready: yes** — "Structured round-trip probe succeeded." |
| Provider version | `0.31.1` |
| Approximate elapsed time | ≈ 61 s wall time, including ~6 s environment build/install overhead |

This summary is redacted: it contains no usernames, environment values, API keys,
machine paths, or private model reasoning. The full doctor probe exercises only
small illustrative prompts against the certified model.
