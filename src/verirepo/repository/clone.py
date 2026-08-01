"""Hardened, bounded Git clone operations for untrusted public repositories."""

from __future__ import annotations

import contextlib
import logging
import os
import re
import signal
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import IO, TYPE_CHECKING

from verirepo.errors import (
    CloneError,
    CloneTimeoutError,
    ProcessOutputLimitError,
    RepositoryLimitError,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from verirepo.config import Settings
    from verirepo.repository.url import ValidatedRepositoryURL

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ProcessResult:
    """Bounded subprocess result used by the Git adapter."""

    returncode: int
    stdout: str
    stderr: str
    elapsed_ms: int


@dataclass(frozen=True, slots=True)
class ClonedRepository:
    """A temporary checked-out repository and its immutable identity."""

    root: Path
    commit_sha: str
    repository_url: str
    clone_elapsed_ms: int
    repository_size_bytes: int


class _OutputBudget:
    def __init__(self, limit: int, overflow_event: threading.Event) -> None:
        self._remaining = limit
        self._overflow_event = overflow_event
        self._lock = threading.Lock()

    def consume(self, chunk: bytes) -> bytes:
        with self._lock:
            accepted = chunk[: self._remaining]
            self._remaining -= len(accepted)
            if len(accepted) < len(chunk):
                self._overflow_event.set()
            return accepted


class _BoundedBuffer:
    def __init__(self, budget: _OutputBudget) -> None:
        self._budget = budget
        self._data = bytearray()
        self._lock = threading.Lock()

    def append(self, chunk: bytes) -> None:
        accepted = self._budget.consume(chunk)
        if not accepted:
            return
        with self._lock:
            self._data.extend(accepted)

    def decode(self) -> str:
        with self._lock:
            return bytes(self._data).decode("utf-8", errors="replace")


def _drain_stream(stream: IO[bytes], buffer: _BoundedBuffer) -> None:
    reader = stream.read
    try:
        while True:
            chunk = reader(8192)
            if not chunk:
                return
            buffer.append(chunk)
    finally:
        close = getattr(stream, "close", None)
        if close is not None:
            close()


def _kill_process_tree(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    with contextlib.suppress(ProcessLookupError, PermissionError):
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()


def run_bounded_process(
    args: Sequence[str],
    *,
    timeout_seconds: int,
    max_output_bytes: int,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> ProcessResult:
    """Run a command without a shell while bounding time and captured output."""

    if not args:
        msg = "Cannot execute an empty command."
        raise CloneError(msg)

    started = time.monotonic()
    popen_env = dict(env) if env is not None else None

    try:
        if os.name == "nt":
            creationflags = int(getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
            process = subprocess.Popen(  # noqa: S603 - callers provide explicit argv without a shell.
                list(args),
                cwd=cwd,
                env=popen_env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                creationflags=creationflags,
            )
        else:
            process = subprocess.Popen(  # noqa: S603 - callers provide explicit argv without a shell.
                list(args),
                cwd=cwd,
                env=popen_env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                start_new_session=True,
            )
    except OSError as exc:
        msg = f"Could not start command {args[0]!r}: {exc}"
        raise CloneError(msg) from exc

    if process.stdout is None or process.stderr is None:
        _kill_process_tree(process)
        msg = "Subprocess pipes were not created as expected."
        raise CloneError(msg)

    overflow_event = threading.Event()
    output_budget = _OutputBudget(max_output_bytes, overflow_event)
    stdout_buffer = _BoundedBuffer(output_budget)
    stderr_buffer = _BoundedBuffer(output_budget)
    stdout_thread = threading.Thread(
        target=_drain_stream,
        args=(process.stdout, stdout_buffer),
        name="verirepo-stdout-reader",
        daemon=True,
    )
    stderr_thread = threading.Thread(
        target=_drain_stream,
        args=(process.stderr, stderr_buffer),
        name="verirepo-stderr-reader",
        daemon=True,
    )
    stdout_thread.start()
    stderr_thread.start()

    deadline = started + timeout_seconds
    timed_out = False
    while process.poll() is None:
        if overflow_event.is_set():
            _kill_process_tree(process)
            break
        if time.monotonic() >= deadline:
            timed_out = True
            _kill_process_tree(process)
            break
        time.sleep(0.02)

    with contextlib.suppress(subprocess.TimeoutExpired):
        process.wait(timeout=2)
    stdout_thread.join(timeout=2)
    stderr_thread.join(timeout=2)
    elapsed_ms = int((time.monotonic() - started) * 1000)

    if timed_out:
        msg = f"Command {args[0]!r} exceeded the {timeout_seconds}s timeout."
        raise CloneTimeoutError(msg)
    if overflow_event.is_set():
        msg = f"Command {args[0]!r} exceeded the {max_output_bytes}-byte output limit."
        raise ProcessOutputLimitError(msg)

    return ProcessResult(
        returncode=process.returncode if process.returncode is not None else -1,
        stdout=stdout_buffer.decode(),
        stderr=stderr_buffer.decode(),
        elapsed_ms=elapsed_ms,
    )


def _sanitized_git_environment() -> dict[str, str]:
    # Remove every inherited GIT_* variable rather than attempting to maintain a
    # fragile denylist. This blocks repository/worktree overrides, config injection,
    # disabled TLS verification, alternate object stores, tracing, and custom helpers.
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}

    env.update(
        {
            "GCM_INTERACTIVE": "never",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_LFS_SKIP_SMUDGE": "1",
            "GIT_TERMINAL_PROMPT": "0",
        }
    )
    return env


def _safe_git_prefix(hooks_directory: Path) -> list[str]:
    return [
        "git",
        "-c",
        "credential.helper=",
        "-c",
        f"core.hooksPath={hooks_directory}",
        "-c",
        "http.followRedirects=false",
        "-c",
        "protocol.ext.allow=never",
        "-c",
        "protocol.file.allow=never",
        "-c",
        "fetch.fsckObjects=true",
        "-c",
        "transfer.fsckObjects=true",
    ]


def calculate_directory_size(root: Path, *, max_bytes: int) -> int:
    """Calculate repository bytes without following symlinks, aborting at the cap."""

    total = 0
    pending = [root]
    while pending:
        directory = pending.pop()
        try:
            entries = list(os.scandir(directory))
        except OSError as exc:
            detail = exc.strerror or type(exc).__name__
            msg = f"Could not inspect cloned repository size: {detail}"
            raise CloneError(msg) from exc
        for entry in entries:
            try:
                if entry.is_symlink():
                    total += entry.stat(follow_symlinks=False).st_size
                elif entry.is_dir(follow_symlinks=False):
                    pending.append(Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    total += entry.stat(follow_symlinks=False).st_size
            except OSError as exc:
                detail = exc.strerror or type(exc).__name__
                msg = f"Could not inspect cloned repository entry {entry.name!r}: {detail}"
                raise CloneError(msg) from exc
            if total > max_bytes:
                msg = f"Repository exceeds the configured {max_bytes}-byte size cap."
                raise RepositoryLimitError(msg)
    return total


@contextlib.contextmanager
def clone_repository(
    repository: ValidatedRepositoryURL,
    settings: Settings,
) -> Iterator[ClonedRepository]:
    """Clone a validated GitHub repository into an automatically cleaned workspace."""

    temporary_parent = (
        str(settings.temporary_parent) if settings.temporary_parent is not None else None
    )
    with tempfile.TemporaryDirectory(prefix="verirepo-", dir=temporary_parent) as temp:
        workspace = Path(temp)
        destination = workspace / "repository"
        hooks_directory = workspace / "disabled-hooks"
        template_directory = workspace / "empty-git-template"
        hooks_directory.mkdir(mode=0o700)
        template_directory.mkdir(mode=0o700)

        env = _sanitized_git_environment()
        env["GIT_TEMPLATE_DIR"] = str(template_directory)
        command = [
            *_safe_git_prefix(hooks_directory),
            "clone",
            "--depth",
            "1",
            "--single-branch",
            "--no-tags",
            "--no-recurse-submodules",
            "--",
            repository.clone_url,
            str(destination),
        ]
        _LOGGER.info("clone_started repository=%s", repository.display_url)
        result = run_bounded_process(
            command,
            timeout_seconds=settings.clone_timeout_seconds,
            max_output_bytes=settings.max_process_output_bytes,
            env=env,
        )
        if result.returncode != 0:
            excerpt = result.stderr.strip()[-1000:] or "Git returned no diagnostic output."
            excerpt = excerpt.replace(str(workspace), "<temporary-workspace>")
            msg = f"Git clone failed: {excerpt}"
            raise CloneError(msg)

        repository_size = calculate_directory_size(
            destination,
            max_bytes=settings.max_repository_bytes,
        )
        sha_result = run_bounded_process(
            [*_safe_git_prefix(hooks_directory), "rev-parse", "--verify", "HEAD"],
            timeout_seconds=settings.git_command_timeout_seconds,
            max_output_bytes=settings.max_process_output_bytes,
            cwd=destination,
            env=env,
        )
        commit_sha = sha_result.stdout.strip()
        if sha_result.returncode != 0 or re.fullmatch(r"[0-9a-fA-F]{40}", commit_sha) is None:
            msg = "Could not determine a valid 40-character hexadecimal commit SHA after clone."
            raise CloneError(msg)

        _LOGGER.info(
            "clone_completed repository=%s elapsed_ms=%s bytes=%s commit=%s",
            repository.display_url,
            result.elapsed_ms,
            repository_size,
            commit_sha,
        )
        try:
            yield ClonedRepository(
                root=destination,
                commit_sha=commit_sha,
                repository_url=repository.display_url,
                clone_elapsed_ms=result.elapsed_ms,
                repository_size_bytes=repository_size,
            )
        finally:
            # TemporaryDirectory performs the actual recursive cleanup after this
            # generator resumes. Do not add repository-specific cleanup logic here:
            # it would create a second, divergent deletion path.
            _LOGGER.debug("workspace_cleanup_started repository=%s", repository.display_url)
