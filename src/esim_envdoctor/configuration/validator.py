"""Configuration schema and executable path validation."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

VALID_INSTALL_SOURCES = {"native", "flatpak", "docker", "unknown"}


def validate_config_dict(data: dict[str, Any]) -> tuple[bool, list[str]]:
    """Validate raw configuration dictionary structure and types."""
    errors: list[str] = []

    if data.get("schema_version") != 1:
        errors.append(f"Unsupported schema_version: {data.get('schema_version')} (expected 1)")

    esim = data.get("esim")
    if not isinstance(esim, dict):
        errors.append("'esim' section must be a dictionary")
    else:
        src = esim.get("install_source", "unknown")
        if src not in VALID_INSTALL_SOURCES:
            errors.append(f"Invalid install_source: '{src}'")

    tools = data.get("tools")
    if not isinstance(tools, dict):
        errors.append("'tools' section must be a dictionary")
    else:
        for t_id, entry in tools.items():
            if not isinstance(entry, dict):
                errors.append(f"Tool entry '{t_id}' must be a dictionary")
                continue
            exe_path = entry.get("executable_path")
            if exe_path is not None and not isinstance(exe_path, str):
                errors.append(f"Tool '{t_id}' executable_path must be string or null")

    prefs = data.get("preferences")
    if prefs is not None and not isinstance(prefs, dict):
        errors.append("'preferences' section must be a dictionary")

    return (len(errors) == 0, errors)


def verify_path_properties(path_str: str) -> tuple[bool, str | None]:
    """Verify that a path is absolute, exists, is a regular file, and executable."""
    p = Path(path_str)
    if not p.is_absolute():
        return False, f"Path must be absolute: '{path_str}'"
    if not p.exists():
        return False, f"Path does not exist: '{path_str}'"
    if not p.is_file():
        return False, f"Path is not a regular file: '{path_str}'"
    if not os.access(p, os.X_OK):
        return False, f"Path is not executable: '{path_str}'"
    return True, None
