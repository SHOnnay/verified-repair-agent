from __future__ import annotations

import sys

import pytest

from verirepo.errors import CloneTimeoutError, ProcessOutputLimitError
from verirepo.repository.clone import run_bounded_process


def test_process_runner_captures_output() -> None:
    result = run_bounded_process(
        [sys.executable, "-c", "print('ok')"],
        timeout_seconds=5,
        max_output_bytes=1024,
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "ok"


def test_process_runner_enforces_output_limit() -> None:
    with pytest.raises(ProcessOutputLimitError):
        run_bounded_process(
            [sys.executable, "-c", "import sys; sys.stdout.write('x' * 5000)"],
            timeout_seconds=5,
            max_output_bytes=100,
        )


def test_process_runner_enforces_timeout() -> None:
    with pytest.raises(CloneTimeoutError):
        run_bounded_process(
            [sys.executable, "-c", "import time; time.sleep(2)"],
            timeout_seconds=1,
            max_output_bytes=1024,
        )


def test_process_runner_enforces_combined_output_limit() -> None:
    code = "import sys; sys.stdout.write('a' * 80); sys.stderr.write('b' * 80)"
    with pytest.raises(ProcessOutputLimitError):
        run_bounded_process(
            [sys.executable, "-c", code],
            timeout_seconds=5,
            max_output_bytes=100,
        )
