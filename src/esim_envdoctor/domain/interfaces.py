"""Domain interfaces and protocols for eSim EnvDoctor."""

from __future__ import annotations

from typing import Protocol

from esim_envdoctor.domain.models import (
    CommandResult,
    ConfigFile,
    ToolDetection,
    ToolSpec,
)


class ICommandRunner(Protocol):
    """Protocol for isolated process execution."""

    def run(
        self,
        argv: list[str],
        timeout: float = 30.0,
        cwd: str | None = None,
        env: dict[str, str] | None = None,
    ) -> CommandResult:
        """Execute a command and return CommandResult."""
        ...


class IToolScanner(Protocol):
    """Protocol for scanning toolchain components."""

    def scan_tool(self, tool: ToolSpec) -> ToolDetection:
        """Scan a single tool and return detection record."""
        ...

    def scan_all(self) -> list[ToolDetection]:
        """Scan all tools in catalog."""
        ...


class IConfigStore(Protocol):
    """Protocol for user configuration persistence."""

    def load(self) -> ConfigFile:
        """Load user configuration."""
        ...

    def save(self, config: ConfigFile) -> None:
        """Save user configuration."""
        ...
