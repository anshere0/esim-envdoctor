"""Pure compatibility and capability evaluation engine."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from packaging.version import InvalidVersion, Version

from esim_envdoctor.compatibility.rules import CompatibilityRules, PlatformRule, ToolVersionRule
from esim_envdoctor.domain.enums import Compat, EvidenceLevel, Presence, Readiness
from esim_envdoctor.domain.models import (
    CapabilityAssessment,
    CapabilityProfile,
    SmokeResult,
    ToolDetection,
    VersionAssessment,
)


@dataclass(frozen=True)
class PlatformAssessment:
    """Evaluation of host operating system and install source support."""

    host_os: str
    os_release: str
    install_source: str
    compat: Compat
    evidence_level: EvidenceLevel
    rule_id: str | None = None
    reason: str = ""
    source_url: str = ""


def _match_install_source_rule(
    rules: CompatibilityRules, clean_source: str, clean_os: str
) -> PlatformRule | None:
    """Find matching platform rule for install source."""
    for pr in rules.platform_rules:
        if (
            pr.install_source
            and pr.install_source.lower() == clean_source
            and pr.os.lower() in ("linux", "any", clean_os)
        ):
            return pr
    return None


def _match_os_release_rule(
    rules: CompatibilityRules, clean_os: str, clean_rel: str
) -> PlatformRule | None:
    """Find matching platform rule for OS and release."""
    for pr in rules.platform_rules:
        if pr.os.lower() == clean_os or (clean_os == "ubuntu" and pr.os.lower() == "ubuntu"):
            if not pr.releases:
                return pr
            for rel in pr.releases:
                if rel.lower() in clean_rel:
                    return pr
    return None


def assess_platform(
    host_os: str,
    os_release: str,
    install_source: str,
    rules: CompatibilityRules,
) -> PlatformAssessment:
    """Assess host platform compatibility against declarative rules."""
    clean_os = host_os.strip().lower()
    clean_rel = os_release.strip().lower()
    clean_source = install_source.strip().lower()

    matched = _match_install_source_rule(rules, clean_source, clean_os)
    if not matched:
        matched = _match_os_release_rule(rules, clean_os, clean_rel)

    if matched:
        return PlatformAssessment(
            host_os=host_os,
            os_release=os_release,
            install_source=install_source,
            compat=matched.verdict,
            evidence_level=matched.evidence_level,
            rule_id=matched.id,
            reason=matched.source_note,
            source_url=matched.source_url,
        )

    return PlatformAssessment(
        host_os=host_os,
        os_release=os_release,
        install_source=install_source,
        compat=Compat.UNSUPPORTED,
        evidence_level=EvidenceLevel.NONE,
        rule_id=None,
        reason=(
            f"Host platform '{host_os} {os_release}' ({install_source}) has no "
            "documented support rule in configuration."
        ),
        source_url="",
    )


def _eval_version_rule(
    r: ToolVersionRule, current_v: Version, tool_id: str
) -> VersionAssessment | None:
    """Evaluate a single version bound rule against a Version instance."""
    if r.min_version:
        try:
            min_v = Version(r.min_version)
            if current_v < min_v:
                return VersionAssessment(
                    tool_id=tool_id,
                    compat=Compat.UNSUPPORTED,
                    evidence_level=r.evidence_level,
                    rule_id=r.id,
                    reason=f"Version {current_v} is below minimum {min_v}.",
                    source_url=r.source_url,
                )
        except InvalidVersion:
            pass

    if r.max_version:
        try:
            max_v = Version(r.max_version)
            if current_v > max_v:
                return VersionAssessment(
                    tool_id=tool_id,
                    compat=Compat.UNSUPPORTED,
                    evidence_level=r.evidence_level,
                    rule_id=r.id,
                    reason=f"Version {current_v} is above maximum {max_v}.",
                    source_url=r.source_url,
                )
        except InvalidVersion:
            pass

    return VersionAssessment(
        tool_id=tool_id,
        compat=r.verdict,
        evidence_level=r.evidence_level,
        rule_id=r.id,
        reason=f"Version {current_v} satisfies rule {r.id}.",
        source_url=r.source_url,
    )


def assess_tool_version(
    tool_id: str,
    parsed_version: str | None,
    rules: CompatibilityRules,
) -> VersionAssessment:
    """Assess compatibility of a tool version. Defaults strictly to UNVERIFIED."""
    matching = [r for r in rules.tool_version_rules if r.tool_id == tool_id]
    if not matching:
        return VersionAssessment(
            tool_id=tool_id,
            compat=Compat.UNVERIFIED,
            evidence_level=EvidenceLevel.NONE,
            reason=(
                f"No verified version compatibility rules exist for '{tool_id}' "
                "in repository configuration."
            ),
        )

    if not parsed_version:
        return VersionAssessment(
            tool_id=tool_id,
            compat=Compat.UNVERIFIED,
            evidence_level=EvidenceLevel.NONE,
            reason=f"Version for '{tool_id}' is unparseable or unknown.",
        )

    try:
        current_v = Version(parsed_version)
    except InvalidVersion:
        return VersionAssessment(
            tool_id=tool_id,
            compat=Compat.UNVERIFIED,
            evidence_level=EvidenceLevel.NONE,
            reason=f"Version '{parsed_version}' is not valid PEP 440.",
        )

    for r in matching:
        res = _eval_version_rule(r, current_v, tool_id)
        if res:
            return res

    return VersionAssessment(
        tool_id=tool_id,
        compat=Compat.UNVERIFIED,
        evidence_level=EvidenceLevel.NONE,
        reason=f"No matching rule satisfied for '{tool_id}' version {parsed_version}.",
    )


def assess_tools(
    detections: Iterable[ToolDetection],
    rules: CompatibilityRules,
) -> tuple[VersionAssessment, ...]:
    """Assess all detected tools against compatibility rules."""
    return tuple(assess_tool_version(d.tool_id, d.parsed_version, rules) for d in detections)


def _check_required(
    profile: CapabilityProfile,
    detections: dict[str, ToolDetection],
    smoke_results: dict[str, SmokeResult] | None,
) -> tuple[list[str], list[str], list[str]]:
    """Check required tools. Returns (missing_tools, blocked_checks, blocked_reasons)."""
    missing_tools: list[str] = []
    blocked_checks: list[str] = []
    blocked_reasons: list[str] = []

    for tool_id in profile.required:
        det = detections.get(tool_id)
        if det is None or det.presence == Presence.MISSING:
            missing_tools.append(tool_id)
            blocked_checks.append(f"TOOL_MISSING:{tool_id}")
            blocked_reasons.append(f"Required tool '{tool_id}' is missing.")
        elif det.presence in (Presence.BROKEN, Presence.UNPARSEABLE):
            missing_tools.append(tool_id)
            blocked_checks.append(f"TOOL_{det.presence.value}:{tool_id}")
            blocked_reasons.append(
                f"Required tool '{tool_id}' is {det.presence.value.lower()}: "
                f"{det.error or 'check failed'}."
            )

        if smoke_results and tool_id in smoke_results and not smoke_results[tool_id].passed:
            smoke = smoke_results[tool_id]
            blocked_checks.append(f"SMOKE_FAILED:{tool_id}")
            blocked_reasons.append(
                f"Required tool '{tool_id}' failed smoke verification: "
                f"{smoke.error or 'simulation error'}."
            )

    return missing_tools, blocked_checks, blocked_reasons


def _check_optional_and_compat(
    profile: CapabilityProfile,
    detections: dict[str, ToolDetection],
    assessments: dict[str, VersionAssessment] | None,
    smoke_results: dict[str, SmokeResult] | None,
) -> tuple[list[str], list[str], list[str]]:
    """Check optional tools and version compat. Returns (missing, checks, reasons)."""
    degraded_missing: list[str] = []
    degraded_checks: list[str] = []
    degraded_reasons: list[str] = []

    for tool_id in profile.optional:
        det = detections.get(tool_id)
        if det is None or det.presence == Presence.MISSING:
            degraded_missing.append(tool_id)
            degraded_checks.append(f"OPTIONAL_TOOL_MISSING:{tool_id}")
            degraded_reasons.append(f"Optional tool '{tool_id}' is missing.")
        elif det.presence in (Presence.BROKEN, Presence.UNPARSEABLE):
            degraded_missing.append(tool_id)
            degraded_checks.append(f"OPTIONAL_TOOL_{det.presence.value}:{tool_id}")
            degraded_reasons.append(
                f"Optional tool '{tool_id}' is {det.presence.value.lower()}: "
                f"{det.error or 'check failed'}."
            )

        if smoke_results and tool_id in smoke_results and not smoke_results[tool_id].passed:
            degraded_checks.append(f"OPTIONAL_SMOKE_FAILED:{tool_id}")
            degraded_reasons.append(f"Optional tool '{tool_id}' failed smoke verification.")

    for tool_id in profile.required:
        if (
            assessments
            and tool_id in assessments
            and assessments[tool_id].compat == Compat.UNSUPPORTED
        ):
            degraded_checks.append(f"COMPAT_UNSUPPORTED:{tool_id}")
            degraded_reasons.append(
                f"Required tool '{tool_id}' has unsupported version: {assessments[tool_id].reason}"
            )

    return degraded_missing, degraded_checks, degraded_reasons


def _make_not_applicable(
    profile: CapabilityProfile, clean_source: str, install_source: str
) -> CapabilityAssessment:
    """Build NOT_APPLICABLE capability assessment."""
    reason = profile.not_applicable_reason.get(
        clean_source,
        f"Profile '{profile.name}' is not applicable for install source '{install_source}'.",
    )
    return CapabilityAssessment(
        profile_id=profile.id,
        readiness=Readiness.NOT_APPLICABLE,
        failed_checks=(f"PROFILE_NOT_APPLICABLE:{profile.id}",),
        reasons=(reason,),
    )


def evaluate_capability(
    profile: CapabilityProfile,
    detections: dict[str, ToolDetection],
    assessments: dict[str, VersionAssessment] | None = None,
    smoke_results: dict[str, SmokeResult] | None = None,
    install_source: str = "native",
) -> CapabilityAssessment:
    """Evaluate workflow capability readiness per ARCHITECTURE Section 5."""
    clean_source = install_source.strip().lower()
    if clean_source not in [s.lower() for s in profile.applicable_install_sources]:
        return _make_not_applicable(profile, clean_source, install_source)

    missing_r, blocked_checks, blocked_reasons = _check_required(profile, detections, smoke_results)
    if blocked_checks:
        return CapabilityAssessment(
            profile_id=profile.id,
            readiness=Readiness.BLOCKED,
            satisfied=tuple(t for t in profile.required if t not in missing_r),
            missing=tuple(missing_r),
            failed_checks=tuple(blocked_checks),
            reasons=tuple(blocked_reasons),
        )

    missing_o, deg_checks, deg_reasons = _check_optional_and_compat(
        profile, detections, assessments, smoke_results
    )
    if deg_checks:
        satisfied = tuple(
            list(profile.required) + [t for t in profile.optional if t not in missing_o]
        )
        return CapabilityAssessment(
            profile_id=profile.id,
            readiness=Readiness.DEGRADED,
            satisfied=satisfied,
            missing=tuple(missing_o),
            failed_checks=tuple(deg_checks),
            reasons=tuple(deg_reasons),
        )

    all_sat = list(profile.required) + [
        t
        for t in profile.optional
        if detections.get(t) and detections[t].presence == Presence.FOUND
    ]
    return CapabilityAssessment(
        profile_id=profile.id,
        readiness=Readiness.READY,
        satisfied=tuple(all_sat),
        reasons=(f"All required tools for '{profile.name}' are satisfied.",),
    )


def assess_all_capabilities(
    profiles: Iterable[CapabilityProfile],
    detections: dict[str, ToolDetection],
    assessments: dict[str, VersionAssessment] | None = None,
    smoke_results: dict[str, SmokeResult] | None = None,
    install_source: str = "native",
) -> tuple[CapabilityAssessment, ...]:
    """Evaluate all declared capability profiles."""
    return tuple(
        evaluate_capability(
            profile=p,
            detections=detections,
            assessments=assessments,
            smoke_results=smoke_results,
            install_source=install_source,
        )
        for p in profiles
    )
