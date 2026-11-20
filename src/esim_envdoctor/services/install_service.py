"""Application service coordinating package updates, planning, and execution."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from esim_envdoctor.diagnostics.smoke_tests import SmokeTestRunner
from esim_envdoctor.discovery.catalog import load_catalog
from esim_envdoctor.discovery.scanner import ToolScanner
from esim_envdoctor.domain.interfaces import ICommandRunner
from esim_envdoctor.domain.models import InstallPlan, OperationResult, ToolDetection, ToolSpec
from esim_envdoctor.execution.command_runner import CommandRunner
from esim_envdoctor.installers.adapters.apt import AptAdapter
from esim_envdoctor.installers.adapters.base import IPackageManagerAdapter
from esim_envdoctor.installers.executor import InstallationExecutor
from esim_envdoctor.installers.planner import InstallationPlanner
from esim_envdoctor.installers.verifier import EnvironmentVerifier
from esim_envdoctor.persistence.action_log import ActionLogger, OperationLock
from esim_envdoctor.platform.host import HostInfo, detect_host


class InstallService:
    """Service orchestrating package update checks, installation planning, and execution."""

    def __init__(
        self,
        command_runner: ICommandRunner | None = None,
        catalog_path: Path | str | None = None,
        adapter: IPackageManagerAdapter | None = None,
        scanner: ToolScanner | None = None,
        smoke_runner: SmokeTestRunner | None = None,
        logger: ActionLogger | None = None,
        host: HostInfo | None = None,
    ) -> None:
        self._runner = command_runner or CommandRunner()
        self._host = host or detect_host()
        self._tools = load_catalog(catalog_path)
        self._tools_map: dict[str, ToolSpec] = {t.id: t for t in self._tools}
        self._adapter = adapter or AptAdapter(self._runner)
        self._scanner = scanner or ToolScanner(self._runner, self._host.os)
        self._smoke_runner = smoke_runner or SmokeTestRunner(self._runner)
        self._logger = logger or ActionLogger()

        self._verifier = EnvironmentVerifier(self._scanner, self._smoke_runner)
        self._planner = InstallationPlanner(
            self._tools, self._adapter, self._scanner, self._host
        )
        self._executor = InstallationExecutor(
            self._runner, self._verifier, self._logger, self._tools_map
        )

    def check_updates(self) -> list[dict[str, Any]]:
        """Check all catalog tools for candidate updates in system repositories."""
        updates: list[dict[str, Any]] = []
        for tool in self._tools:
            if not tool.apt_package:
                continue

            detection: ToolDetection = self._scanner.scan_tool(tool)
            installed_ver, candidate_ver = self._adapter.get_package_policy(tool.apt_package)

            curr_ver = detection.parsed_version or installed_ver
            update_avail = False
            if installed_ver and candidate_ver and installed_ver != candidate_ver:
                update_avail = True

            updates.append({
                "tool_id": tool.id,
                "tool_name": tool.name,
                "package": tool.apt_package,
                "installed_version": curr_ver,
                "candidate_version": candidate_ver,
                "update_available": update_avail,
            })
        return updates

    def create_plan(self, action: str, tool_id: str, force: bool = False) -> InstallPlan:
        """Create and log an installation or upgrade plan."""
        plan = self._planner.create_plan(action, tool_id, force=force)
        self._logger.log_plan(plan)
        return plan

    def execute_plan(
        self,
        plan: InstallPlan,
        on_output_line: Callable[[str], None] | None = None,
    ) -> OperationResult:
        """Acquire operation lock and execute plan through state machine."""
        with OperationLock():
            return self._executor.execute(plan, on_output_line=on_output_line)

    def get_history(self, limit: int | None = None) -> list[dict[str, Any]]:
        """Retrieve audit history from action log."""
        return self._logger.get_history(limit=limit)
