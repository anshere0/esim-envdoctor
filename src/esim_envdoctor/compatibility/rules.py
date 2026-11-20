"""Compatibility rules loader and data representations."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from esim_envdoctor.domain.enums import Compat, EvidenceLevel
from esim_envdoctor.domain.exceptions import CatalogNotFoundError, CompatibilityError


@dataclass(frozen=True)
class PlatformRule:
    """Rule specifying official support for an operating system and release."""

    id: str
    os: str
    releases: tuple[str, ...] = field(default_factory=tuple)
    install_source: str | None = None
    verdict: Compat = Compat.SUPPORTED
    evidence_level: EvidenceLevel = EvidenceLevel.DOCUMENTED
    source_url: str = ""
    source_note: str = ""


@dataclass(frozen=True)
class InstallSourceExclusion:
    """Exclusion rule for tools not included in a specific install source."""

    id: str
    install_source: str
    excludes: tuple[str, ...] = field(default_factory=tuple)
    evidence_level: EvidenceLevel = EvidenceLevel.DOCUMENTED
    source_url: str = ""
    source_note: str = ""


@dataclass(frozen=True)
class ToolVersionRule:
    """Verified version compatibility bound for a tool."""

    id: str
    tool_id: str
    min_version: str | None = None
    max_version: str | None = None
    verdict: Compat = Compat.SUPPORTED
    evidence_level: EvidenceLevel = EvidenceLevel.DOCUMENTED
    source_url: str = ""
    source_note: str = ""


@dataclass(frozen=True)
class CompatibilityRules:
    """Container for all declarative compatibility rules."""

    schema_version: int
    target_esim_release: str
    platform_rules: tuple[PlatformRule, ...]
    install_source_exclusions: tuple[InstallSourceExclusion, ...]
    tool_version_rules: tuple[ToolVersionRule, ...]


def _parse_compat(val: str) -> Compat:
    """Parse string to Compat enum."""
    try:
        return Compat(val.strip().upper())
    except ValueError:
        return Compat.UNVERIFIED


def _parse_evidence_level(val: str) -> EvidenceLevel:
    """Parse string to EvidenceLevel enum."""
    try:
        return EvidenceLevel(val.strip().lower())
    except ValueError:
        return EvidenceLevel.NONE


def _parse_platform_rules(data: dict[str, Any]) -> list[PlatformRule]:
    """Parse platform rules from dictionary."""
    plat_rules: list[PlatformRule] = []
    for pr in data.get("platform_rules", []):
        plat_rules.append(
            PlatformRule(
                id=pr["id"],
                os=pr["os"],
                releases=tuple(pr.get("releases", [])),
                install_source=pr.get("install_source"),
                verdict=_parse_compat(pr.get("verdict", "supported")),
                evidence_level=_parse_evidence_level(pr.get("evidence_level", "documented")),
                source_url=pr.get("source_url", ""),
                source_note=pr.get("source_note", ""),
            )
        )
    return plat_rules


def _parse_exclusions(data: dict[str, Any]) -> list[InstallSourceExclusion]:
    """Parse install source exclusions from dictionary."""
    excl_rules: list[InstallSourceExclusion] = []
    for ex in data.get("install_source_exclusions", []):
        excl_rules.append(
            InstallSourceExclusion(
                id=ex["id"],
                install_source=ex["install_source"],
                excludes=tuple(ex.get("excludes", [])),
                evidence_level=_parse_evidence_level(ex.get("evidence_level", "documented")),
                source_url=ex.get("source_url", ""),
                source_note=ex.get("source_note", ""),
            )
        )
    return excl_rules


def _parse_version_rules(data: dict[str, Any]) -> list[ToolVersionRule]:
    """Parse tool version compatibility rules from dictionary."""
    ver_rules: list[ToolVersionRule] = []
    for vr in data.get("tool_version_rules", []):
        ver_rules.append(
            ToolVersionRule(
                id=vr["id"],
                tool_id=vr["tool_id"],
                min_version=vr.get("min_version"),
                max_version=vr.get("max_version"),
                verdict=_parse_compat(vr.get("verdict", "supported")),
                evidence_level=_parse_evidence_level(vr.get("evidence_level", "documented")),
                source_url=vr.get("source_url", ""),
                source_note=vr.get("source_note", ""),
            )
        )
    return ver_rules


def _find_default_rules_path() -> Path:
    """Resolve default path to config/compatibility_rules.json."""
    cwd_path = Path.cwd() / "config" / "compatibility_rules.json"
    if cwd_path.is_file():
        return cwd_path

    module_root = Path(__file__).resolve().parent.parent.parent.parent
    repo_path = module_root / "config" / "compatibility_rules.json"
    if repo_path.is_file():
        return repo_path

    return cwd_path


def load_compatibility_rules(path: Path | str | None = None) -> CompatibilityRules:
    """Load compatibility rules from config/compatibility_rules.json.

    Pure function that reads declarative JSON facts without running subprocesses.
    """
    rule_path = _find_default_rules_path() if path is None else Path(path)

    if not rule_path.is_file():
        raise CatalogNotFoundError(f"Compatibility rules file not found: {rule_path}")

    try:
        data = json.loads(rule_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as err:
        raise CompatibilityError(f"Failed to read compatibility rules: {err}") from err

    return CompatibilityRules(
        schema_version=int(data.get("schema_version", 1)),
        target_esim_release=str(data.get("target_esim_release", "2.6")),
        platform_rules=tuple(_parse_platform_rules(data)),
        install_source_exclusions=tuple(_parse_exclusions(data)),
        tool_version_rules=tuple(_parse_version_rules(data)),
    )
