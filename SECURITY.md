# Security Policy

## Supported versions

VeriRepo is pre-release software. Security fixes currently apply only to the latest main
branch. No public version should be treated as a hardened hosted-service component until
a stable release policy is published.

## Reporting a vulnerability

Do not open a public issue for a vulnerability that could expose credentials, escape the
repository boundary, execute cloned code, bypass URL restrictions, overwrite unintended
files, or cause uncontrolled resource consumption. Report it privately to the repository
maintainer with:

- affected commit or version;
- reproduction steps using a harmless test repository;
- expected and actual behavior;
- impact and suggested mitigation, when known.

Never include real API keys, private repositories, personal data, or destructive payloads.

## Security model

VeriRepo treats the URL, cloned repository, repository filenames, source text, configured model-provider
response, and output path as untrusted. The local user and local operating system are
outside the current CLI adversary model.

### Protected boundaries

- The `investigate` and `plan` models can choose only registered read-only tools; they cannot create new tools.
- Repair planning is analysis-only: it cannot execute repository code, install dependencies, apply patches, or claim that an issue was fixed.
- A `plan_ready` result requires deterministic validation of all evidence IDs, repository paths, line ranges, preferred hypotheses, planned files, and required verification steps.
- Agent steps, prompt state, tool results, exact reads, and repeated calls are bounded.
- Agent reports expose tool actions and outcomes, not private chain-of-thought.

- Only public HTTPS repositories on the exact `github.com` host are accepted.
- Cloned code is read but never imported, installed, compiled, or executed.
- Git transport and process behavior are restricted and bounded.
- Symbolic links are not followed; links escaping the repository abort analysis.
- The model receives only selected evidence, not unrestricted filesystem access.
- Model citations are checked against the current scan and supplied evidence windows.
- Output writes reject existing symlinks and accidental overwrite by default.


### Model-provider boundary

- Ollama is restricted to loopback endpoints unless the user explicitly enables remote access.
- Provider URLs cannot contain credentials, paths, queries, or fragments.
- Ollama redirects and environment proxy routing are disabled.
- `verirepo doctor` reports ready only after a real structured-output round trip succeeds.
- Native-schema mode is used only when a small probe and the exact schema probe both succeed.
- If Ollama rejects the exact schema grammar, VeriRepo falls back to JSON mode with the response contract repeated in the prompt and local Pydantic validation.
- Fallback mode parses exactly one JSON object, rejects trailing content, permits at most one repair attempt, and never executes an invalid model action.
- Selecting a remote endpoint changes the privacy boundary; it must be treated as a cloud service.

### Known residual risks

1. **Semantic prompt injection:** malicious source text may still influence how the configured model
   characterizes valid evidence. Citation existence is not semantic entailment.
2. **Git implementation vulnerabilities:** VeriRepo depends on the locally installed Git
   binary and operating-system filesystem behavior. Keep Git and Python patched.
3. **TOCTOU in a hostile local environment:** the CLI assumes another local process is not
   mutating the temporary checkout during analysis.
4. **Resource pressure below caps:** a repository can still consume meaningful CPU and
   memory while remaining below configured limits.
5. **Provider privacy:** local Ollama mode keeps prompts on the configured local service.
   Optional Gemini or explicitly enabled remote Ollama endpoints receive selected repository
   excerpts; review their operator and data-handling terms before use.
6. **Lexical retrieval limitations:** omitted or poorly matched evidence can produce an
   honest refusal or an incomplete answer.
7. **Accidentally committed secrets:** public repositories can still contain credentials.
   Source-evidence secret redaction is a release blocker for the agent path.
8. **Semantic misinterpretation:** valid citations do not prove the answer is entailed by
   the cited text. A separate answer-versus-evidence evaluator remains pending.
9. **Planning is not repair:** a plausible root-cause hypothesis and verification plan may still be wrong. No planning report is proof that a patch will work.
10. **Future execution boundary:** running tests or project commands is intentionally disabled until the isolated-execution design is implemented and separately reviewed.

## Deployment warning

The CLI threat model does not include remote multi-user access. Do not expose VeriRepo as
a network service without authentication, authorization, tenant isolation, rate limits,
request-size limits, egress policy, audit logging, secrets management, and a new security
review.
## Incremental planning ledger

Milestone 2.1 does not let a model submit a complete repair plan as one opaque object. The model records one bounded component at a time. Trusted code immediately validates evidence identifiers, file paths, line ranges, duplicate identifiers, ordering prerequisites, and plan-size ceilings before storing the component. Invalid records are rejected and never enter the ledger.

Final plan assembly is deterministic. A `plan_ready` result still requires a grounded hypothesis, at least one validated change intent, and at least one required reproduction or regression-test step. The ledger remains analysis-only and cannot execute commands or modify repository files.

