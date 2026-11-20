"""Application service managing user configuration and tool paths."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from esim_envdoctor.configuration.store import ConfigStore, config_to_dict
from esim_envdoctor.configuration.validator import (
    validate_config_dict,
    verify_path_properties,
)
from esim_envdoctor.discovery.catalog import load_catalog
from esim_envdoctor.discovery.scanner import ToolScanner
from esim_envdoctor.domain.enums import Presence
from esim_envdoctor.domain.interfaces import ICommandRunner
from esim_envdoctor.domain.models import ConfigFile, ToolSpec
from esim_envdoctor.execution.command_runner import CommandRunner
from esim_envdoctor.platform.host import detect_host


class ConfigService:
    """Service orchestrating user configuration viewing, updates, and validation."""

    def __init__(
        self,
        store: ConfigStore | None = None,
        catalog_path: Path | str | None = None,
        command_runner: ICommandRunner | None = None,
        scanner: ToolScanner | None = None,
        host_os: str | None = None,
    ) -> None:
        self._store = store or ConfigStore()
        self._runner = command_runner or CommandRunner()
        tools = load_catalog(catalog_path)
        self._tools_map: dict[str, ToolSpec] = {t.id: t for t in tools}
        self._host_os = host_os or detect_host().os
        self._scanner = scanner

    def show(self) -> ConfigFile:
        """Return currently loaded user configuration."""
        return self._store.load()

    def set_path(self, tool_id: str, path_str: str) -> tuple[bool, str]:
        """Verify executable candidate and save path override in configuration."""
        spec = self._tools_map.get(tool_id)
        if not spec:
            return False, f"Tool '{tool_id}' not found in tool catalog."

        ok, err = verify_path_properties(path_str)
        if not ok:
            return False, f"Path verification failed: {err}"

        resolved_path = str(Path(path_str).resolve())

        scanner = self._scanner or ToolScanner(
            command_runner=self._runner,
            host_os=self._host_os,
            config_overrides={tool_id: resolved_path},
        )
        detection = scanner.scan_tool(spec)
        if detection.presence != Presence.FOUND:
            err_msg = detection.error or f"Tool returned {detection.presence.value}"
            return False, f"Version probe failed: {err_msg}"

        cfg = self._store.load()
        updated_tools = dict(cfg.tools)
        updated_tools[tool_id] = {
            "executable_path": resolved_path,
            "enabled": True,
        }

        new_cfg = replace(cfg, tools=updated_tools)
        self._store.save(new_cfg)
        return True, f"Successfully set path override for '{tool_id}' -> '{resolved_path}'."

    def unset_path(self, tool_id: str) -> tuple[bool, str]:
        """Remove configured path override for a tool."""
        cfg = self._store.load()
        if tool_id not in cfg.tools:
            return True, f"Tool '{tool_id}' has no configured path override."

        updated_tools = dict(cfg.tools)
        del updated_tools[tool_id]
        new_cfg = replace(cfg, tools=updated_tools)
        self._store.save(new_cfg)
        return True, f"Removed path override for '{tool_id}'."

    def validate(self) -> tuple[bool, list[str]]:
        """Validate configuration structure and all configured tool paths."""
        cfg = self._store.load()
        valid, errors = validate_config_dict(config_to_dict(cfg))

        for tool_id, entry in cfg.tools.items():
            if not isinstance(entry, dict):
                continue
            exe_path = entry.get("executable_path")
            if not exe_path:
                continue

            path_ok, path_err = verify_path_properties(exe_path)
            if not path_ok:
                errors.append(f"Configured path for '{tool_id}' invalid: {path_err}")
                continue

            spec = self._tools_map.get(tool_id)
            if spec:
                scanner = self._scanner or ToolScanner(
                    command_runner=self._runner,
                    host_os=self._host_os,
                    config_overrides={tool_id: exe_path},
                )
                det = scanner.scan_tool(spec)
                if det.presence != Presence.FOUND:
                    errors.append(
                        f"Configured executable for '{tool_id}' probe failed: "
                        f"{det.error or det.presence.value}"
                    )

        return (len(errors) == 0, errors)
