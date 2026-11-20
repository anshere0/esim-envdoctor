"""Environment variable handling and child environment overlay."""

from __future__ import annotations

import os
from pathlib import Path

from esim_envdoctor.domain.models import ConfigFile


def build_child_env(
    config: ConfigFile,
    base_env: dict[str, str] | None = None,
) -> dict[str, str]:
    """Build a child process environment with configured tool directories prepended.

    Returns a new copy of the environment dictionary without mutating os.environ.
    """
    env_copy = dict(os.environ) if base_env is None else dict(base_env)

    dirs_to_prepend: list[str] = []
    seen: set[str] = set()

    for tool_entry in config.tools.values():
        if not isinstance(tool_entry, dict):
            continue
        if not tool_entry.get("enabled", True):
            continue
        exe_path = tool_entry.get("executable_path")
        if not exe_path:
            continue

        parent_dir = str(Path(exe_path).parent)
        if parent_dir and parent_dir not in seen:
            seen.add(parent_dir)
            dirs_to_prepend.append(parent_dir)

    if dirs_to_prepend:
        current_path = env_copy.get("PATH", "")
        new_path_entries = list(dirs_to_prepend)
        if current_path:
            new_path_entries.append(current_path)
        env_copy["PATH"] = os.pathsep.join(new_path_entries)

    return env_copy
