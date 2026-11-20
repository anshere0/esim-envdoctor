"""Tool scanner probing executables and parsing version output."""

from __future__ import annotations

from datetime import datetime, timezone

from esim_envdoctor.discovery.executable_finder import find_executables
from esim_envdoctor.discovery.version_parser import parse_tool_version
from esim_envdoctor.domain.enums import Presence
from esim_envdoctor.domain.interfaces import ICommandRunner
from esim_envdoctor.domain.models import ToolDetection, ToolSpec


class ToolScanner:
    """Scanner detecting tool presence and determining version state."""

    def __init__(
        self,
        command_runner: ICommandRunner,
        host_os: str,
        config_overrides: dict[str, str] | None = None,
        path_env: str | None = None,
    ) -> None:
        self.runner = command_runner
        self.host_os = host_os
        self.config_overrides = config_overrides or {}
        self.path_env = path_env

    def scan_tool(self, tool: ToolSpec) -> ToolDetection:
        """Scan a single tool and return its detection record."""
        now_iso = datetime.now(timezone.utc).isoformat()
        override_path = self.config_overrides.get(tool.id)

        candidates = find_executables(
            tool=tool,
            host_os=self.host_os,
            config_override_path=override_path,
            path_env=self.path_env,
        )

        if not candidates:
            return ToolDetection(
                tool_id=tool.id,
                presence=Presence.MISSING,
                executable_path=None,
                candidates=(),
                raw_version_output=None,
                parsed_version=None,
                source="path",
                error="Executable not found in PATH or configured directories",
                checked_at=now_iso,
            )

        candidate_paths = tuple(c.path for c in candidates)
        active_candidate = candidates[0]

        # Probe version with command runner
        cmd = [active_candidate.path, *tool.version_args]
        res = self.runner.run(cmd, timeout=10.0)

        # Failure during process execution (timeout or OS permission error)
        if res.timed_out:
            return ToolDetection(
                tool_id=tool.id,
                presence=Presence.BROKEN,
                executable_path=active_candidate.path,
                candidates=candidate_paths,
                raw_version_output=res.stdout + res.stderr,
                parsed_version=None,
                source=active_candidate.source,
                error=res.error or "Version probe timed out after 10.0s",
                checked_at=now_iso,
            )

        if res.error and res.returncode is None:
            return ToolDetection(
                tool_id=tool.id,
                presence=Presence.BROKEN,
                executable_path=active_candidate.path,
                candidates=candidate_paths,
                raw_version_output="",
                parsed_version=None,
                source=active_candidate.source,
                error=res.error,
                checked_at=now_iso,
            )

        # Combine stdout and stderr for parsing
        raw_output = res.stdout
        if res.stderr:
            raw_output = f"{raw_output}\n{res.stderr}".strip()

        parsed_ver, presence = parse_tool_version(raw_output, tool.version_regex)

        if presence == Presence.FOUND and parsed_ver is not None:
            return ToolDetection(
                tool_id=tool.id,
                presence=Presence.FOUND,
                executable_path=active_candidate.path,
                candidates=candidate_paths,
                raw_version_output=raw_output,
                parsed_version=parsed_ver,
                source=active_candidate.source,
                error=None,
                checked_at=now_iso,
            )

        # If non-zero exit code and could not parse, mark BROKEN
        if res.returncode != 0:
            return ToolDetection(
                tool_id=tool.id,
                presence=Presence.BROKEN,
                executable_path=active_candidate.path,
                candidates=candidate_paths,
                raw_version_output=raw_output,
                parsed_version=None,
                source=active_candidate.source,
                error=f"Command exited with return code {res.returncode}",
                checked_at=now_iso,
            )

        # Ran successfully with code 0 but version regex did not match
        return ToolDetection(
            tool_id=tool.id,
            presence=Presence.UNPARSEABLE,
            executable_path=active_candidate.path,
            candidates=candidate_paths,
            raw_version_output=raw_output,
            parsed_version=None,
            source=active_candidate.source,
            error="Version regex did not match tool output",
            checked_at=now_iso,
        )

    def scan_all(self, tools: list[ToolSpec]) -> list[ToolDetection]:
        """Scan all provided tools in order."""
        return [self.scan_tool(tool) for tool in tools]
