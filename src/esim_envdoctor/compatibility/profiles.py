"""Capability profile definitions and catalog loader."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from esim_envdoctor.domain.exceptions import CatalogNotFoundError, CompatibilityError
from esim_envdoctor.domain.models import CapabilityProfile


@dataclass(frozen=True)
class InformationalCheck:
    """Informational check definition from capability profile configuration."""

    id: str
    description: str
    evidence: str


def _find_default_profiles_path() -> Path:
    """Resolve default path to config/capability_profiles.json."""
    cwd_path = Path.cwd() / "config" / "capability_profiles.json"
    if cwd_path.is_file():
        return cwd_path

    module_root = Path(__file__).resolve().parent.parent.parent.parent
    repo_path = module_root / "config" / "capability_profiles.json"
    if repo_path.is_file():
        return repo_path

    return cwd_path


def load_capability_profiles(path: Path | str | None = None) -> tuple[CapabilityProfile, ...]:
    """Load capability profiles from config/capability_profiles.json.

    Pure function that reads declarative JSON workflows without running subprocesses.
    """
    profile_path = _find_default_profiles_path() if path is None else Path(path)

    if not profile_path.is_file():
        raise CatalogNotFoundError(f"Capability profiles file not found: {profile_path}")

    try:
        data = json.loads(profile_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as err:
        raise CompatibilityError(f"Failed to read capability profiles: {err}") from err

    profiles: list[CapabilityProfile] = []
    for item in data.get("profiles", []):
        profiles.append(
            CapabilityProfile(
                id=item["id"],
                name=item["name"],
                required=tuple(item.get("required", [])),
                optional=tuple(item.get("optional", [])),
                applicable_install_sources=tuple(item.get("applicable_install_sources", [])),
                evidence=item.get("evidence", ""),
                not_applicable_reason=dict(item.get("not_applicable_reason", {})),
            )
        )

    return tuple(profiles)


def load_informational_checks(
    path: Path | str | None = None,
) -> tuple[InformationalCheck, ...]:
    """Load declared informational checks from capability_profiles.json."""
    check_path = _find_default_profiles_path() if path is None else Path(path)

    if not check_path.is_file():
        return ()

    try:
        data = json.loads(check_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return ()

    checks: list[InformationalCheck] = []
    for item in data.get("informational_checks", []):
        checks.append(
            InformationalCheck(
                id=item["id"],
                description=item.get("description", ""),
                evidence=item.get("evidence", ""),
            )
        )

    return tuple(checks)


def get_profile_by_id(
    profiles: Iterable[CapabilityProfile], profile_id: str
) -> CapabilityProfile | None:
    """Find a capability profile by ID."""
    for p in profiles:
        if p.id == profile_id:
            return p
    return None
