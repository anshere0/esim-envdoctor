"""Process execution runner enforcing safety, bounds, and error mapping."""

from __future__ import annotations

import subprocess
import threading
import time
from collections import deque

from esim_envdoctor.domain.models import CommandResult

MAX_TAIL_LINES = 2000


def _drain_stream(stream: subprocess.PIPE, line_buffer: deque[str]) -> None:
    """Read lines from stream into bounded deque using errors='replace'."""
    try:
        for raw_line in iter(stream.readline, b""):
            line_buffer.append(raw_line.decode("utf-8", errors="replace"))
    finally:
        stream.close()


def _wait_process(proc: subprocess.Popen, timeout: float) -> tuple[bool, str | None]:
    """Wait for child process completion with graceful termination and kill escalation."""
    try:
        proc.wait(timeout=timeout)
        return False, None
    except subprocess.TimeoutExpired:
        proc.terminate()
        try:
            proc.wait(timeout=1.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        return True, f"Command timed out after {timeout} seconds"


def _start_stream_readers(
    proc: subprocess.Popen,
    stdout_deque: deque[str],
    stderr_deque: deque[str],
) -> tuple[threading.Thread, threading.Thread]:
    """Spawn concurrent reader threads to drain stdout and stderr."""
    t_out = threading.Thread(target=_drain_stream, args=(proc.stdout, stdout_deque), daemon=True)
    t_err = threading.Thread(target=_drain_stream, args=(proc.stderr, stderr_deque), daemon=True)
    t_out.start()
    t_err.start()
    return t_out, t_err


class CommandRunner:
    """Command runner executing processes safely without shell expansion."""

    def run(
        self,
        argv: list[str],
        timeout: float = 30.0,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
    ) -> CommandResult:
        """Execute external command with isolation, timeout, and bounded output."""
        if not isinstance(argv, list) or not all(isinstance(arg, str) for arg in argv):
            raise TypeError("argv must be a list of strings")
        if not argv:
            return CommandResult([], 1, "", "", 0.0, False, "Empty argv provided")

        env_copy = dict(env) if env is not None else None
        stdout_deque: deque[str] = deque(maxlen=MAX_TAIL_LINES)
        stderr_deque: deque[str] = deque(maxlen=MAX_TAIL_LINES)
        start_time = time.monotonic()

        try:
            proc = subprocess.Popen(
                argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=cwd,
                env=env_copy,
                shell=False,
            )
        except (FileNotFoundError, PermissionError) as exc:
            return CommandResult(
                list(argv), None, "", "", time.monotonic() - start_time, False, str(exc)
            )

        t_out, t_err = _start_stream_readers(proc, stdout_deque, stderr_deque)
        timed_out, error_msg = _wait_process(proc, timeout)
        t_out.join(timeout=1.0)
        t_err.join(timeout=1.0)

        return CommandResult(
            argv=list(argv),
            returncode=proc.returncode,
            stdout="".join(stdout_deque),
            stderr="".join(stderr_deque),
            duration_s=time.monotonic() - start_time,
            timed_out=timed_out,
            error=error_msg,
        )
