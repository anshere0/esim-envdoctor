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


def _search_path_candidates(
    exe_names: list[str], safe_dirs: list[str], seen: set[str], out: list[CandidateExecutable]
) -> None:
    """Probe candidate executables across safe PATH directories."""
    for exe in exe_names:
        for sdir in safe_dirs:
            direct = Path(sdir) / exe
            if direct.is_file():
                res = str(direct.resolve())
                if res not in seen:
                    out.append(CandidateExecutable(path=res, source="path"))
                    seen.add(res)
                    continue
            found = shutil.which(exe, path=sdir)
            if found:
                res = str(Path(found).resolve())
                if res not in seen:
                    out.append(CandidateExecutable(path=res, source="path"))
                    seen.add(res)


def _search_globs_candidates(
    globs: tuple[str, ...], seen: set[str], out: list[CandidateExecutable]
) -> None:
    """Probe candidate executables across known platform glob paths."""
    for pattern in globs:
        for match in glob.glob(pattern):
            m_path = Path(match)
            if m_path.is_file():
                res = str(m_path.resolve())
                if res not in seen:
                    out.append(CandidateExecutable(path=res, source="known_dir"))
                    seen.add(res)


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

    if config_override_path:
        override = Path(config_override_path).expanduser()
        if override.is_file() and os.access(override, os.X_OK):
            resolved = str(override.resolve())
            candidates.append(CandidateExecutable(path=resolved, source="config"))
            seen_paths.add(resolved)

    exe_names = tool.executables.get(host_os, [])
    safe_dirs = get_safe_path_entries(path_env)
    _search_path_candidates(exe_names, safe_dirs, seen_paths, candidates)

    if host_os == "windows" and tool.windows_search_globs:
        _search_globs_candidates(tool.windows_search_globs, seen_paths, candidates)

    return candidates
