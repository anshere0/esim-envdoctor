"""Tests for compatibility rules, profiles, engine, and diagnostic findings."""

from __future__ import annotations

from esim_envdoctor.compatibility.engine import (
    assess_all_capabilities,
    assess_platform,
    assess_tools,
    evaluate_capability,
)
from esim_envdoctor.compatibility.profiles import (
    get_profile_by_id,
    load_capability_profiles,
    load_informational_checks,
)
from esim_envdoctor.compatibility.rules import load_compatibility_rules
from esim_envdoctor.diagnostics.engine import generate_findings
from esim_envdoctor.domain.enums import (
    Compat,
    EvidenceLevel,
    Presence,
    Readiness,
    Severity,
)
from esim_envdoctor.domain.models import (
    CapabilityProfile,
    SmokeResult,
    ToolDetection,
    VersionAssessment,
)


def test_load_compatibility_rules():
    """Verify loading real declarative compatibility rules from config."""
    rules = load_compatibility_rules()
    assert rules.schema_version == 1
    assert rules.target_esim_release == "2.6"
    assert len(rules.platform_rules) >= 3
    # Intentionally empty: no official bounds verified
    assert len(rules.tool_version_rules) == 0

    ubuntu_rule = next(r for r in rules.platform_rules if r.id == "plat-ubuntu-lts")
    assert "24.04" in ubuntu_rule.releases
    assert ubuntu_rule.verdict == Compat.SUPPORTED
    assert ubuntu_rule.evidence_level == EvidenceLevel.DOCUMENTED


def test_load_capability_profiles():
    """Verify loading capability profiles from config."""
    profiles = load_capability_profiles()
    assert len(profiles) >= 6
    profile_ids = [p.id for p in profiles]
    assert "core" in profile_ids
    assert "analog" in profile_ids
    assert "mixed_signal" in profile_ids

    mixed = get_profile_by_id(profiles, "mixed_signal")
    assert mixed is not None
    assert "ngspice" in mixed.required
    assert "ghdl" in mixed.required
    assert "verilator" in mixed.optional
    assert "flatpak" in mixed.not_applicable_reason

    checks = load_informational_checks()
    assert any(c.id == "ihp_pdk_ngspice" for c in checks)


def test_assess_platform_supported_and_unsupported():
    """Verify platform assessment against declarative rules."""
    rules = load_compatibility_rules()

    # Ubuntu 24.04 LTS native -> SUPPORTED
    res_ubuntu = assess_platform("ubuntu", "24.04.1 LTS", "native", rules)
    assert res_ubuntu.compat == Compat.SUPPORTED
    assert res_ubuntu.evidence_level == EvidenceLevel.DOCUMENTED
    assert res_ubuntu.rule_id == "plat-ubuntu-lts"

    # Windows 11 native -> SUPPORTED
    res_win = assess_platform("windows", "11", "native", rules)
    assert res_win.compat == Compat.SUPPORTED
    assert res_win.rule_id == "plat-windows"

    # Flatpak on any Linux -> SUPPORTED
    res_flatpak = assess_platform("fedora", "40", "flatpak", rules)
    assert res_flatpak.compat == Compat.SUPPORTED
    assert res_flatpak.rule_id == "plat-flatpak-any-linux"

    # Unknown OS -> UNSUPPORTED
    res_unknown = assess_platform("freebsd", "14.1", "native", rules)
    assert res_unknown.compat == Compat.UNSUPPORTED
    assert res_unknown.evidence_level == EvidenceLevel.NONE


def test_assess_tools_unverified_by_default():
    """Verify every tool version is UNVERIFIED when no tool_version_rules exist."""
    rules = load_compatibility_rules()
    assert len(rules.tool_version_rules) == 0

    det_ngspice = ToolDetection(
        tool_id="ngspice", presence=Presence.FOUND, parsed_version="42"
    )
    det_ghdl = ToolDetection(
        tool_id="ghdl", presence=Presence.FOUND, parsed_version="4.1.0"
    )

    assessments = assess_tools([det_ngspice, det_ghdl], rules)
    assert len(assessments) == 2
    for a in assessments:
        assert a.compat == Compat.UNVERIFIED
        assert a.evidence_level == EvidenceLevel.NONE
        assert a.rule_id is None
        assert "No verified version compatibility rules" in a.reason


def test_capability_required_missing_blocks():
    """Verify required tool missing causes BLOCKED verdict."""
    profile = CapabilityProfile(
        id="analog",
        name="Analog simulation",
        required=("ngspice", "kicad"),
        optional=(),
        applicable_install_sources=("native", "flatpak", "docker", "unknown"),
    )
    detections = {
        "ngspice": ToolDetection(tool_id="ngspice", presence=Presence.MISSING),
        "kicad": ToolDetection(tool_id="kicad", presence=Presence.FOUND, parsed_version="8.0"),
    }

    result = evaluate_capability(profile, detections)
    assert result.readiness == Readiness.BLOCKED
    assert "ngspice" in result.missing
    assert "TOOL_MISSING:ngspice" in result.failed_checks


def test_capability_required_broken_blocks():
    """Verify required tool broken causes BLOCKED verdict."""
    profile = CapabilityProfile(
        id="spice_engine",
        name="Spice engine",
        required=("ngspice",),
        optional=(),
        applicable_install_sources=("native", "docker", "unknown"),
    )
    detections = {
        "ngspice": ToolDetection(
            tool_id="ngspice",
            presence=Presence.BROKEN,
            error="Process timed out after 10s",
        ),
    }

    result = evaluate_capability(profile, detections)
    assert result.readiness == Readiness.BLOCKED
    assert "TOOL_BROKEN:ngspice" in result.failed_checks


def test_capability_smoke_failed_blocks():
    """Verify failed smoke verification causes BLOCKED verdict."""
    profile = CapabilityProfile(
        id="analog",
        name="Analog simulation",
        required=("ngspice",),
        optional=(),
        applicable_install_sources=("native", "docker", "unknown"),
    )
    detections = {
        "ngspice": ToolDetection(tool_id="ngspice", presence=Presence.FOUND, parsed_version="42"),
    }
    smoke_results = {
        "ngspice": SmokeResult(
            tool_id="ngspice",
            test_id="voltage_divider",
            passed=False,
            error="Simulation output did not match 5.0V",
        )
    }

    result = evaluate_capability(
        profile, detections, smoke_results=smoke_results
    )
    assert result.readiness == Readiness.BLOCKED
    assert "SMOKE_FAILED:ngspice" in result.failed_checks


def test_capability_optional_missing_degrades():
    """Verify missing optional tool causes DEGRADED verdict."""
    profile = CapabilityProfile(
        id="mixed_signal",
        name="Mixed-signal (NGHDL)",
        required=("ngspice", "ghdl"),
        optional=("verilator",),
        applicable_install_sources=("native", "docker", "unknown"),
    )
    detections = {
        "ngspice": ToolDetection(tool_id="ngspice", presence=Presence.FOUND, parsed_version="42"),
        "ghdl": ToolDetection(tool_id="ghdl", presence=Presence.FOUND, parsed_version="4.1.0"),
        "verilator": ToolDetection(tool_id="verilator", presence=Presence.MISSING),
    }

    result = evaluate_capability(profile, detections)
    assert result.readiness == Readiness.DEGRADED
    assert "verilator" in result.missing
    assert "OPTIONAL_TOOL_MISSING:verilator" in result.failed_checks
    assert "ngspice" in result.satisfied
    assert "ghdl" in result.satisfied


def test_capability_unverified_does_not_degrade():
    """Verify UNVERIFIED version compatibility does NOT degrade readiness."""
    profile = CapabilityProfile(
        id="analog",
        name="Analog simulation",
        required=("ngspice", "kicad"),
        optional=(),
        applicable_install_sources=("native", "docker", "unknown"),
    )
    detections = {
        "ngspice": ToolDetection(tool_id="ngspice", presence=Presence.FOUND, parsed_version="42"),
        "kicad": ToolDetection(tool_id="kicad", presence=Presence.FOUND, parsed_version="8.0.4"),
    }
    assessments = {
        "ngspice": VersionAssessment(
            tool_id="ngspice",
            compat=Compat.UNVERIFIED,
            evidence_level=EvidenceLevel.NONE,
            reason="Unverified default",
        ),
        "kicad": VersionAssessment(
            tool_id="kicad",
            compat=Compat.UNVERIFIED,
            evidence_level=EvidenceLevel.NONE,
            reason="Unverified default",
        ),
    }

    result = evaluate_capability(profile, detections, assessments=assessments)
    assert result.readiness == Readiness.READY
    assert len(result.failed_checks) == 0
    assert "ngspice" in result.satisfied
    assert "kicad" in result.satisfied


def test_capability_flatpak_mixed_signal_not_applicable():
    """Verify Flatpak install source makes mixed_signal NOT_APPLICABLE with documented reason."""
    profiles = load_capability_profiles()
    mixed = get_profile_by_id(profiles, "mixed_signal")
    assert mixed is not None

    detections = {
        "ngspice": ToolDetection(tool_id="ngspice", presence=Presence.FOUND, parsed_version="42"),
        "ghdl": ToolDetection(tool_id="ghdl", presence=Presence.FOUND, parsed_version="4.1.0"),
    }

    result = evaluate_capability(
        profile=mixed,
        detections=detections,
        install_source="flatpak",
    )
    assert result.readiness == Readiness.NOT_APPLICABLE
    assert "PROFILE_NOT_APPLICABLE:mixed_signal" in result.failed_checks
    assert len(result.reasons) > 0
    assert "Flatpak" in result.reasons[0]


def test_diagnostic_findings_stable_catalogue_ids():
    """Verify diagnostic finding IDs are deterministic and match DATA_MODELS catalogue."""
    detections = [
        ToolDetection(tool_id="ngspice", presence=Presence.MISSING),
        ToolDetection(
            tool_id="ghdl",
            presence=Presence.BROKEN,
            error="Exit code 127",
        ),
        ToolDetection(
            tool_id="verilator",
            presence=Presence.UNPARSEABLE,
            raw_version_output="Unrecognized banner",
        ),
        ToolDetection(
            tool_id="python",
            presence=Presence.FOUND,
            parsed_version="3.14.5",
        ),
    ]

    rules = load_compatibility_rules()
    assessments = assess_tools(detections, rules)
    platform_ass = assess_platform("archlinux", "rolling", "native", rules)

    profiles = load_capability_profiles()
    det_map = {d.tool_id: d for d in detections}
    cap_assessments = assess_all_capabilities(
        profiles,
        det_map,
        install_source="flatpak",
    )

    findings = generate_findings(
        detections=detections,
        assessments=assessments,
        capabilities=cap_assessments,
        platform_assessment=platform_ass,
        include_ihp_note=True,
    )

    finding_ids = [f.id for f in findings]

    # Required catalog IDs present
    assert "TOOL_MISSING:ngspice" in finding_ids
    assert "TOOL_BROKEN:ghdl" in finding_ids
    assert "VERSION_UNPARSEABLE:verilator" in finding_ids
    assert "COMPAT_UNVERIFIED:python" in finding_ids
    assert "HOST_UNSUPPORTED" in finding_ids
    assert "PROFILE_NOT_APPLICABLE:mixed_signal" in finding_ids
    assert "IHP_NGSPICE_NOTE" in finding_ids

    # Check finding fields and severity
    f_missing = next(f for f in findings if f.id == "TOOL_MISSING:ngspice")
    assert f_missing.severity == Severity.CRITICAL

    f_unverified = next(f for f in findings if f.id == "COMPAT_UNVERIFIED:python")
    assert f_unverified.severity == Severity.INFO

    f_not_app = next(f for f in findings if f.id == "PROFILE_NOT_APPLICABLE:mixed_signal")
    assert f_not_app.severity == Severity.INFO


def test_load_defaults_from_other_cwd(tmp_path, monkeypatch):
    """Verify rules and profiles load even when current working directory is elsewhere."""
    monkeypatch.chdir(tmp_path)
    rules = load_compatibility_rules()
    assert rules is not None
    profiles = load_capability_profiles()
    assert len(profiles) > 0
    checks = load_informational_checks()
    assert len(checks) > 0

