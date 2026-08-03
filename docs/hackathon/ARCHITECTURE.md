# Hackathon architecture

```mermaid
flowchart TD
    U[User: repository URL + issue] --> C[CLI / application service]
    C --> V[URL and policy validation]
    V --> G[Safe shallow Git clone]
    G --> S[Deterministic repository scan]
    S --> I[Bounded in-memory index]

    C --> A[Planning agent controller]
    A --> M[Local Ollama model\nqwen3.5:9b]
    M -->|schema-validated action| T{Registered read-only tools}

    T --> T1[Inspect structure]
    T --> T2[Search source]
    T --> T3[Find symbols]
    T --> T4[Read bounded lines]
    T --> T5[Search tests]
    T --> T6[Record hypothesis]
    T --> T7[Record change intent]
    T --> T8[Record verification step]

    T1 --> A
    T2 --> A
    T3 --> A
    T4 --> A
    T5 --> A
    T6 --> L[Validated planning ledger]
    T7 --> L
    T8 --> L
    L --> A

    A --> F{Terminal outcome}
    F -->|Plan ready| P[Deterministic plan assembly]
    F -->|Needs input| H[Focused human question]
    F -->|Insufficient evidence| R[Safe refusal]
    F -->|Provider failure| E[Actionable error]

    P --> X[File/line citation validation]
    X --> O[Commit-pinned Markdown + JSON report]

    classDef blocked fill:#eee,stroke:#777,stroke-dasharray: 5 5;
    B[Not in hackathon release:\nexecute, modify, patch, push]:::blocked
```

## Trust boundary

The model can choose only registered actions. It never receives a shell, filesystem path outside the cloned repository, dependency installer, patch tool, Git push tool, or pull-request tool in the hackathon release.

Repository content is untrusted data. Trusted Python code validates URLs, paths, line ranges, evidence IDs, action schemas, budgets, output paths, and final report invariants.
