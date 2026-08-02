# Future Execution Sandbox — Threat Model and Design Gate

## Status

Design only. No repository code execution is enabled by Milestone 2.

## Security objective

Future reproduction and patch verification must run untrusted repository code without
exposing host credentials, arbitrary host paths, the container runtime socket, unrestricted
network access, or uncontrolled CPU, memory, process, disk, and time resources.

A container alone is not considered a sufficient security guarantee.

## Proposed boundary

1. Keep the user's checkout untouched.
2. Create a disposable linked Git worktree pinned to the inspected commit.
3. Copy or mount only that isolated workspace into a fresh sandbox.
4. Run as a non-root user with no added capabilities and `no-new-privileges`.
5. Disable networking by default.
6. Apply memory, CPU, PID, disk, output, and wall-clock limits.
7. Never mount Docker/Podman sockets, SSH agents, cloud credentials, home directories,
   Git credentials, or provider keys.
8. Permit only reviewed command templates with argument-array execution; never interpolate
   model text into a shell.
9. Capture stdout, stderr, exit status, duration, resource signals, and exact environment
   metadata as bounded evidence.
10. Destroy the sandbox and linked worktree after success, failure, timeout, or cancellation.

## Threats

- malicious tests or build scripts;
- dependency-install scripts and supply-chain compromise;
- fork bombs and process exhaustion;
- memory, CPU, disk, log, and timeout exhaustion;
- network exfiltration or internal-network scanning;
- filesystem escape through mounts, symlinks, devices, or runtime sockets;
- privilege escalation and kernel/runtime vulnerabilities;
- commands hidden in project configuration;
- prompt injection that attempts to approve unsafe commands;
- TOCTOU changes between planning, execution, and evidence capture;
- residual containers, worktrees, volumes, images, or secrets after cancellation.

## Required controls before implementation can be enabled

- runtime capability detection for Docker rootless and Podman rootless;
- explicit unsupported-mode refusal when required isolation controls are unavailable;
- detached, disposable Git worktrees and clean rollback;
- network `none` by default, with narrowly scoped opt-in only for an approved dependency phase;
- root filesystem read-only where practical and a single bounded writable workspace;
- non-root UID/GID, dropped capabilities, seccomp/AppArmor/SELinux defaults retained,
  and `no-new-privileges`;
- memory/swap, CPU, PID, file-size, open-file, output, and timeout limits;
- image allowlist or reproducible image digest policy;
- command allowlist plus human approval for discovered commands;
- environment allowlist with secret redaction;
- no privileged containers, host networking, host PID/IPC namespaces, devices, or runtime socket;
- cleanup verification and orphan detection;
- adversarial fixture repositories and runtime escape tests;
- separate certification on Linux rootless and macOS Docker Desktop/Podman environments.

## Dependency installation policy

Default: disabled.

A later opt-in dependency phase must use a separate sandbox, explicit package-manager
allowlist, bounded network egress, lockfile preference, timeout/resource limits, and a clear
warning that install scripts execute untrusted code. Dependencies downloaded in that phase
must not inherit credentials or unrestricted access to the verification sandbox.

## Evidence and state

Each execution attempt must record the repository commit, worktree identity, sandbox runtime
and version, image digest, command array, sanitized environment names, limits, start/end time,
exit status, bounded output hashes, diff before/after, and cleanup result. A repair cannot be
`VERIFIED` unless required checks complete inside the approved boundary.

## Research basis

The design follows current official Git worktree guidance and container-runtime controls for
rootless operation, no-new-privileges, network isolation, PID limits, and memory limits. The
implementation must re-check current runtime documentation during Milestone 3 because these
capabilities and platform limitations can change.
