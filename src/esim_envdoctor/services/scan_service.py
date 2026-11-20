"""Application service coordinating host detection and tool scanning."""

from __future__ import annotations

from pathlib import Path

from esim_envdoctor.discovery.catalog import load_catalog
from esim_envdoctor.discovery.scanner import ToolScanner
from esim_envdoctor.domain.interfaces import ICommandRunner
from esim_envdoctor.domain.models import ToolDetection, ToolSpec
from esim_envdoctor.execution.command_runner import CommandRunner
from esim_envdoctor.platform.host import HostInfo, detect_host


class ScanService:
    """Service orchestrating environment tool scanning."""

    def __init__(
        self,
        command_runner: ICommandRunner | None = None,
        catalog_path: str | Path | None = None,
        config_overrides: dict[str, str] | None = None,
        path_env: str | None = None,
    ) -> None:
        self.runner = command_runner or CommandRunner()
        self.catalog_path = catalog_path
        self.config_overrides = config_overrides or {}
        self.path_env = path_env
        self.host: HostInfo = detect_host()
        self.tools: list[ToolSpec] = load_catalog(self.catalog_path)
        self.scanner = ToolScanner(
            command_runner=self.runner,
            host_os=self.host.os,
            config_overrides=self.config_overrides,
            path_env=self.path_env,
        )

    def scan_all(self) -> list[ToolDetection]:
        """Execute full scan across all catalog tools."""
        return self.scanner.scan_all(self.tools)

    def scan_tool_by_id(self, tool_id: str) -> ToolDetection | None:
        """Scan a single tool by its catalogue ID."""
        for tool in self.tools:
            if tool.id == tool_id:
                return self.scanner.scan_tool(tool)
        return None
