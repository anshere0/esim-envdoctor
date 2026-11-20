"""Post-operation environment verifier."""

from __future__ import annotations

from typing import Any

from esim_envdoctor.diagnostics.smoke_tests import SmokeTestRunner
from esim_envdoctor.discovery.scanner import ToolScanner
from esim_envdoctor.domain.enums import Presence
from esim_envdoctor.domain.models import SmokeResult, ToolDetection, ToolSpec


class EnvironmentVerifier:
    """Verifies tool presence and functional health post-mutation."""

    def __init__(
        self,
        scanner: ToolScanner,
        smoke_runner: SmokeTestRunner | None = None,
    ) -> None:
        self._scanner = scanner
        self._smoke_runner = smoke_runner or SmokeTestRunner()

    def verify(
        self,
        tool: ToolSpec,
    ) -> tuple[bool, dict[str, Any]]:
        """Perform rescan and smoke test for the modified tool."""
        detection: ToolDetection = self._scanner.scan_tool(tool)
        result: dict[str, Any] = {
            "detection": detection,
            "smoke": None,
        }

        if detection.presence != Presence.FOUND or not detection.executable_path:
            result["error"] = detection.error or f"Tool presence is {detection.presence.value}"
            return False, result

        if tool.smoke_test:
            smoke_res: SmokeResult = self._smoke_runner.run_smoke_test(
                tool.id, detection.executable_path, tool.smoke_test
            )
            result["smoke"] = smoke_res
            if not smoke_res.passed:
                result["error"] = smoke_res.error or "Smoke test failed post-install."
                return False, result

        return True, result
