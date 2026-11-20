"""Multi-path executable finder enforcing priority order and CWD isolation."""

from __future__ import annotations

import glob
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from esim_envdoctor.domain.models import ToolSpec


@dataclass(frozen=True)
class CandidateExecutable:
    """Discovered candidate executable path and discovery source."""

    path: str
    source: str  # "config" | "path" | "known_dir"


def get_safe_path_entries(raw_path_env: str | None = None) -> list[str]:
    """Parse PATH variable while strictly removing CWD ('.' and current working directory)."""
    raw_env = os.environ.get("PATH", "") if raw_path_env is None else raw_path_env
    if not raw_env:
        return []

    cwd_abs = os.path.abspath(os.getcwd())
    safe_entries: list[str] = []

    for entry in raw_env.split(os.pathsep):
        entry_clean = entry.strip()
        if not entry_clean or entry_clean == ".":
            continue
        try:
            entry_abs = os.path.abspath(entry_clean)
        except (ValueError, OSError):
            continue

        # Strictly exclude CWD
        if entry_abs == cwd_abs:
            continue

        if os.path.isdir(entry_abs):
            safe_entries.append(entry_abs)

    return safe_entries


def find_executables(
    tool: ToolSpec,
    host_os: str,
    config_override_path: str | None = None,
    path_env: str | None = None,
) -> list[CandidateExecutable]:
    """Search for tool executables across config override, PATH, and catalogue globs.

    Returns all valid candidates in priority order without searching CWD.
    """
    candidates: list[CandidateExecutable] = []
    seen_paths: set[str] = set()

    # 1. Config override
    if config_override_path:
        override = Path(config_override_path).expanduser()
        if override.is_file() and os.access(override, os.X_OK):
            resolved = str(override.resolve())
            candidates.append(CandidateExecutable(path=resolved, source="config"))
            seen_paths.add(resolved)

    # 2. PATH search across declared executable names
    exe_names = tool.executables.get(host_os, [])
    safe_dirs = get_safe_path_entries(path_env)

    for exe_name in exe_names:
        for sdir in safe_dirs:
            # Check direct file presence (handles extensionless files or mock tests)
            direct_path = Path(sdir) / exe_name
            if direct_path.is_file():
                resolved = str(direct_path.resolve())
                if resolved not in seen_paths:
                    candidates.append(CandidateExecutable(path=resolved, source="path"))
                    seen_paths.add(resolved)
                    continue

            # Standard shutil.which lookup for platform extensions
            found = shutil.which(exe_name, path=sdir)
            if found:
                resolved = str(Path(found).resolve())
                if resolved not in seen_paths:
                    candidates.append(CandidateExecutable(path=resolved, source="path"))
                    seen_paths.add(resolved)

    # 3. Known directory search globs from catalogue
    if host_os == "windows" and tool.windows_search_globs:
        for pattern in tool.windows_search_globs:
            for match in glob.glob(pattern):
                match_path = Path(match)
                if match_path.is_file():
                    resolved = str(match_path.resolve())
                    if resolved not in seen_paths:
                        candidates.append(CandidateExecutable(path=resolved, source="known_dir"))
                        seen_paths.add(resolved)

    return candidates
