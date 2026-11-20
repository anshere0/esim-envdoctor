"""Tool scanner probing executables and parsing version output."""

from __future__ import annotations

from datetime import datetime, timezone

from esim_envdoctor.discovery.executable_finder import CandidateExecutable, find_executables
from esim_envdoctor.discovery.version_parser import parse_tool_version
from esim_envdoctor.domain.enums import Presence
from esim_envdoctor.domain.interfaces import ICommandRunner
from esim_envdoctor.domain.models import CommandResult, ToolDetection, ToolSpec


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

    def _classify_probe_result(
        self,
        tool: ToolSpec,
        cand: CandidateExecutable,
        all_cands: tuple[str, ...],
        res: CommandResult,
        now_iso: str,
    ) -> ToolDetection:
        """Classify probe execution outcome into a ToolDetection."""
        if res.timed_out:
            err = res.error or "Version probe timed out after 10.0s"
            return ToolDetection(
                tool.id, Presence.BROKEN, cand.path, all_cands, res.stdout + res.stderr,
                None, cand.source, err, now_iso,
            )
        if res.error and res.returncode is None:
            return ToolDetection(
                tool.id, Presence.BROKEN, cand.path, all_cands, "",
                None, cand.source, res.error, now_iso,
            )
        raw_output = res.stdout if not res.stderr else f"{res.stdout}\n{res.stderr}".strip()
        parsed_ver, presence = parse_tool_version(raw_output, tool.version_regex)
        if presence == Presence.FOUND and parsed_ver is not None:
            err = None
        elif res.returncode != 0:
            presence, err = Presence.BROKEN, f"Command exited with return code {res.returncode}"
        else:
            presence, err = Presence.UNPARSEABLE, "Version regex did not match tool output"

        return ToolDetection(
            tool_id=tool.id,
            presence=presence,
            executable_path=cand.path,
            candidates=all_cands,
            raw_version_output=raw_output,
            parsed_version=parsed_ver if presence == Presence.FOUND else None,
            source=cand.source,
            error=err,
            checked_at=now_iso,
        )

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
        cmd = [active_candidate.path, *tool.version_args]
        res = self.runner.run(cmd, timeout=10.0)
        return self._classify_probe_result(
            tool, active_candidate, candidate_paths, res, now_iso
        )

    def scan_all(self, tools: list[ToolSpec]) -> list[ToolDetection]:
        """Scan all provided tools in order."""
        return [self.scan_tool(tool) for tool in tools]
