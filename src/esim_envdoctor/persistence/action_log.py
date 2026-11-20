"""Append-only action audit log and concurrency lock manager."""

from __future__ import annotations

import contextlib
import json
import os
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from types import TracebackType
from typing import Any

import platformdirs

from esim_envdoctor.domain.exceptions import ConfigurationError
from esim_envdoctor.domain.models import InstallPlan, OperationResult


def get_data_dir() -> Path:
    """Resolve persistence data directory honoring ENVDOCTOR_HOME override."""
    env_home = os.environ.get("ENVDOCTOR_HOME")
    base = Path(env_home) if env_home else Path(platformdirs.user_data_dir("esim-envdoctor"))
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_action_log_path(data_dir: Path | None = None) -> Path:
    """Return path to actions.jsonl."""
    return (data_dir or get_data_dir()) / "actions.jsonl"


def get_lock_path(data_dir: Path | None = None) -> Path:
    """Return path to install.lock."""
    return (data_dir or get_data_dir()) / "install.lock"


class LockError(ConfigurationError):
    """Raised when an operation lock cannot be acquired."""


class ActionLogger:
    """Append-only action logger with immediate per-line disk flushing."""

    def __init__(self, log_path: Path | str | None = None) -> None:
        self.log_path = Path(log_path) if log_path else get_action_log_path()
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def log_event(self, event_type: str, data: dict[str, Any]) -> None:
        """Append an event record to the JSON Lines log file."""
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": event_type,
            **data,
        }
        line = json.dumps(record, default=str) + "\n"
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(line)
            f.flush()
            with contextlib.suppress(OSError):
                os.fsync(f.fileno())

    def log_plan(self, plan: InstallPlan) -> None:
        """Log plan creation."""
        self.log_event("plan_created", {"plan": asdict(plan)})

    def log_transition(self, plan_id: str, from_state: str, to_state: str) -> None:
        """Log state transition."""
        self.log_event(
            "state_transition",
            {"plan_id": plan_id, "from_state": from_state, "to_state": to_state},
        )

    def log_result(self, result: OperationResult) -> None:
        """Log operation completion."""
        self.log_event("operation_result", {"result": asdict(result)})

    def get_history(self, limit: int | None = None) -> list[dict[str, Any]]:
        """Read and return parsed history records, newest first."""
        if not self.log_path.is_file():
            return []

        records: list[dict[str, Any]] = []
        for line in self.log_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            with contextlib.suppress(json.JSONDecodeError):
                records.append(json.loads(line))

        records.reverse()
        if limit is not None and limit > 0:
            return records[:limit]
        return records


class OperationLock:
    """File lock preventing concurrent mutating operations."""

    def __init__(self, lock_path: Path | str | None = None) -> None:
        self.lock_path = Path(lock_path) if lock_path else get_lock_path()
        self._acquired = False

    def acquire(self) -> None:
        """Acquire lock exclusively or raise LockError."""
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        if self.lock_path.is_file():
            content = self.lock_path.read_text(encoding="utf-8").strip()
            msg = (
                f"Another installation operation is in progress "
                f"(lock held at {self.lock_path}: {content})"
            )
            raise LockError(msg)

        info = f"pid={os.getpid()};time={datetime.now(timezone.utc).isoformat()}"
        try:
            # Open with 'x' (O_CREAT | O_EXCL) for atomic lock file creation
            with open(self.lock_path, "x", encoding="utf-8") as f:
                f.write(info)
                f.flush()
            self._acquired = True
        except FileExistsError as err:
            raise LockError(f"Concurrency lock held by another process: {self.lock_path}") from err

    def release(self) -> None:
        """Release lock file."""
        if self._acquired and self.lock_path.is_file():
            with contextlib.suppress(OSError):
                self.lock_path.unlink()
            self._acquired = False

    def __enter__(self) -> OperationLock:
        self.acquire()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.release()
