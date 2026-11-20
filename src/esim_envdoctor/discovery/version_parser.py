"""Version parsing and normalization rules per DATA_MODELS."""

from __future__ import annotations

import re

from packaging.version import InvalidVersion, Version

from esim_envdoctor.domain.enums import Presence


def normalize_debian_version(raw: str) -> str | None:
    """Normalize a version string using Debian and PEP 440 rules.

    Rules:
    1. Strip epoch (e.g. '1:2.3-1' -> '2.3-1').
    2. Drop everything from the first '+', '~', or '-' (e.g. '42+ds-3build1' -> '42').
    3. Extract leading numeric dotted components (e.g. 1 to 4 components).
    4. Validate using packaging.version.Version.
    """
    if not raw or not isinstance(raw, str):
        return None

    cleaned = raw.strip()

    # 1. Strip epoch ^\d+:
    cleaned = re.sub(r"^\d+:", "", cleaned)

    # 2. Drop everything from the first '+', '~', or '-'
    cleaned = re.split(r"[+~-]", cleaned, maxsplit=1)[0].strip()

    # 3. Take leading \d+(\.\d+)*
    match = re.match(r"^(\d+(?:\.\d+)*)", cleaned)
    if not match:
        return None

    candidate = match.group(1)

    # Accept 1, 2, 3, or 4 components (42, 0.37, 4.1.0, 5.020)
    components = candidate.split(".")
    if len(components) > 4:
        return None

    # 4. Compare / validate with packaging.version.Version
    try:
        Version(candidate)
    except InvalidVersion:
        return None

    return candidate


def parse_tool_version(output: str, regex_pattern: str) -> tuple[str | None, Presence]:
    """Apply tool regex pattern to output and return (parsed_version, presence).

    If no regex match or parsing fails, returns (None, Presence.UNPARSEABLE).
    Never returns Presence.MISSING.
    """
    if not output or not regex_pattern:
        return None, Presence.UNPARSEABLE

    try:
        compiled = re.compile(regex_pattern)
    except re.error:
        return None, Presence.UNPARSEABLE

    match = compiled.search(output)
    if not match:
        return None, Presence.UNPARSEABLE

    # Prefer first capture group if present, otherwise entire match
    captured = match.group(1) if match.groups() else match.group(0)

    normalized = normalize_debian_version(captured)
    if normalized is None:
        return None, Presence.UNPARSEABLE

    return normalized, Presence.FOUND


def parse_apt_policy(output: str) -> dict[str, str | None]:
    """Extract and normalize Installed and Candidate versions from apt-cache policy."""
    result: dict[str, str | None] = {
        "installed": None,
        "candidate": None,
        "raw_installed": None,
        "raw_candidate": None,
    }

    if not output:
        return result

    installed_m = re.search(r"Installed:\s*(\S+)", output)
    if installed_m:
        raw_val = installed_m.group(1).strip()
        if raw_val and raw_val != "(none)":
            result["raw_installed"] = raw_val
            result["installed"] = normalize_debian_version(raw_val)

    candidate_m = re.search(r"Candidate:\s*(\S+)", output)
    if candidate_m:
        raw_val = candidate_m.group(1).strip()
        if raw_val and raw_val != "(none)":
            result["raw_candidate"] = raw_val
            result["candidate"] = normalize_debian_version(raw_val)

    return result
