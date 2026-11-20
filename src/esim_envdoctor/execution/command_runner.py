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
            return CommandResult(
                argv=[],
                returncode=1,
                stdout="",
                stderr="",
                duration_s=0.0,
                timed_out=False,
                error="Empty argv provided",
            )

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
        except FileNotFoundError as exc:
            duration_s = time.monotonic() - start_time
            return CommandResult(
                argv=list(argv),
                returncode=None,
                stdout="",
                stderr="",
                duration_s=duration_s,
                timed_out=False,
                error=str(exc),
            )
        except PermissionError as exc:
            duration_s = time.monotonic() - start_time
            return CommandResult(
                argv=list(argv),
                returncode=None,
                stdout="",
                stderr="",
                duration_s=duration_s,
                timed_out=False,
                error=str(exc),
            )

        # Concurrently read stdout and stderr to prevent pipe buffer deadlocks
        stdout_thread = threading.Thread(
            target=_drain_stream,
            args=(proc.stdout, stdout_deque),
            daemon=True,
        )
        stderr_thread = threading.Thread(
            target=_drain_stream,
            args=(proc.stderr, stderr_deque),
            daemon=True,
        )
        stdout_thread.start()
        stderr_thread.start()

        timed_out = False
        error_msg: str | None = None

        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            error_msg = f"Command timed out after {timeout} seconds"
            proc.terminate()
            try:
                proc.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()

        stdout_thread.join(timeout=1.0)
        stderr_thread.join(timeout=1.0)

        duration_s = time.monotonic() - start_time
        stdout_text = "".join(stdout_deque)
        stderr_text = "".join(stderr_deque)

        return CommandResult(
            argv=list(argv),
            returncode=proc.returncode,
            stdout=stdout_text,
            stderr=stderr_text,
            duration_s=duration_s,
            timed_out=timed_out,
            error=error_msg,
        )
