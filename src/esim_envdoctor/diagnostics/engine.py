"""Diagnostic engine synthesizing detections, assessments, and capabilities into findings."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from esim_envdoctor.compatibility.engine import PlatformAssessment
from esim_envdoctor.diagnostics.findings import (
    make_compat_unsupported_finding,
    make_compat_unverified_finding,
    make_host_unsupported_finding,
    make_ihp_ngspice_note_finding,
    make_profile_not_applicable_finding,
    make_smoke_failed_finding,
    make_tool_broken_finding,
    make_tool_missing_finding,
    make_version_unparseable_finding,
)
from esim_envdoctor.domain.enums import Compat, Presence, Readiness, Severity
from esim_envdoctor.domain.models import (
    CapabilityAssessment,
    DiagnosticFinding,
    SmokeResult,
    ToolDetection,
    ToolSpec,
    VersionAssessment,
)

_SEVERITY_ORDER = {
    Severity.CRITICAL: 0,
    Severity.WARNING: 1,
    Severity.INFO: 2,
}


def _collect_detection_findings(
    detections: Sequence[ToolDetection],
    tool_specs: dict[str, ToolSpec] | None,
    out: dict[str, DiagnosticFinding],
) -> None:
    """Collect tool presence and execution findings."""
    for d in detections:
        spec = tool_specs.get(d.tool_id) if tool_specs else None
        tier = spec.tier.value if spec else "critical"
        auto_repair = spec.auto_install_allowed if spec else False

        if d.presence == Presence.MISSING:
            f = make_tool_missing_finding(
                d.tool_id, tier=tier, auto_repair_available=auto_repair
            )
            out[f.id] = f
        elif d.presence == Presence.BROKEN:
            f = make_tool_broken_finding(d.tool_id, error=d.error)
            out[f.id] = f
        elif d.presence == Presence.UNPARSEABLE:
            f = make_version_unparseable_finding(
                d.tool_id, raw_output=d.raw_version_output
            )
            out[f.id] = f


def _collect_assessment_findings(
    assessments: Sequence[VersionAssessment],
    out: dict[str, DiagnosticFinding],
) -> None:
    """Collect version compatibility findings."""
    for a in assessments:
        if a.compat == Compat.UNVERIFIED:
            f = make_compat_unverified_finding(a.tool_id, reason=a.reason)
            out[f.id] = f
        elif a.compat == Compat.UNSUPPORTED:
            f = make_compat_unsupported_finding(a.tool_id, reason=a.reason)
            out[f.id] = f


def _collect_smoke_findings(
    smoke_results: Sequence[SmokeResult] | None,
    out: dict[str, DiagnosticFinding],
) -> None:
    """Collect smoke test failure findings."""
    if not smoke_results:
        return
    for s in smoke_results:
        if not s.passed:
            f = make_smoke_failed_finding(
                tool_id=s.tool_id,
                test_id=s.test_id,
                error=s.error,
                evidence=s.evidence,
            )
            out[f.id] = f


def generate_findings(
    detections: Sequence[ToolDetection],
    assessments: Sequence[VersionAssessment],
    capabilities: Sequence[CapabilityAssessment],
    platform_assessment: PlatformAssessment | None = None,
    smoke_results: Sequence[SmokeResult] | None = None,
    tool_specs: dict[str, ToolSpec] | None = None,
    include_ihp_note: bool = True,
) -> tuple[DiagnosticFinding, ...]:
    """Generate structured, deterministic diagnostic findings from environment facts."""
    findings_map: dict[str, DiagnosticFinding] = {}

    if platform_assessment and platform_assessment.compat != Compat.SUPPORTED:
        f = make_host_unsupported_finding(
            host_os=platform_assessment.host_os,
            os_release=platform_assessment.os_release,
            reason=platform_assessment.reason,
        )
        findings_map[f.id] = f

    _collect_detection_findings(detections, tool_specs, findings_map)
    _collect_assessment_findings(assessments, findings_map)

    for c in capabilities:
        if c.readiness == Readiness.NOT_APPLICABLE:
            reason = "; ".join(c.reasons) if c.reasons else "Not applicable on this host"
            f_cap = make_profile_not_applicable_finding(c.profile_id, reason=reason)
            findings_map[f_cap.id] = f_cap

    _collect_smoke_findings(smoke_results, findings_map)

    if include_ihp_note:
        f_ihp = make_ihp_ngspice_note_finding()
        findings_map[f_ihp.id] = f_ihp

    sorted_findings = sorted(
        findings_map.values(),
        key=lambda item: (_SEVERITY_ORDER.get(item.severity, 99), item.id),
    )
    return tuple(sorted_findings)


def filter_findings_by_severity(
    findings: Iterable[DiagnosticFinding], severity: Severity
) -> tuple[DiagnosticFinding, ...]:
    """Filter findings matching a specific severity."""
    return tuple(f for f in findings if f.severity == severity)
