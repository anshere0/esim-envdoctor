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
        self.host: HostInfo = detect_host()
        self.tools: list[ToolSpec] = load_catalog(self.catalog_path)
        self.path_env = path_env

        if config_overrides is None:
            self.config_overrides = self._load_configured_overrides()
        else:
            self.config_overrides = config_overrides

        self.scanner = ToolScanner(
            command_runner=self.runner,
            host_os=self.host.os,
            config_overrides=self.config_overrides,
            path_env=self.path_env,
        )

    @staticmethod
    def _load_configured_overrides() -> dict[str, str]:
        """Load configured tool path overrides from user ConfigStore."""
        try:
            from esim_envdoctor.configuration.store import ConfigStore

            cfg = ConfigStore().load()
            overrides: dict[str, str] = {}
            for t_id, entry in cfg.tools.items():
                if isinstance(entry, dict) and entry.get("enabled", True):
                    p = entry.get("executable_path")
                    if p:
                        overrides[t_id] = p
            return overrides
        except Exception:
            return {}

    def scan_all(self) -> list[ToolDetection]:
        """Execute full scan across all catalog tools."""
        return self.scanner.scan_all(self.tools)

    def scan_tool_by_id(self, tool_id: str) -> ToolDetection | None:
        """Scan a single tool by its catalogue ID."""
        for tool in self.tools:
            if tool.id == tool_id:
                return self.scanner.scan_tool(tool)
        return None
