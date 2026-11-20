"""Stable diagnostic finding factory and definitions."""

from __future__ import annotations

from esim_envdoctor.domain.enums import Severity
from esim_envdoctor.domain.models import DiagnosticFinding


def make_tool_missing_finding(
    tool_id: str,
    tier: str = "critical",
    auto_repair_available: bool = True,
) -> DiagnosticFinding:
    """Create a stable TOOL_MISSING finding."""
    sev = Severity.CRITICAL if tier in ("critical", "important") else Severity.WARNING
    return DiagnosticFinding(
        id=f"TOOL_MISSING:{tool_id}",
        severity=sev,
        title=f"Tool '{tool_id}' is not installed",
        description=(
            f"The executable for '{tool_id}' was not found in PATH or any configured "
            "search directory."
        ),
        tool_id=tool_id,
        evidence=(),
        probable_cause="Tool is not installed or executable is missing from system PATH.",
        recommended_action=(
            f"Run 'envdoctor install {tool_id}' on supported Ubuntu, "
            "or install via system package manager."
        ),
        auto_repair_available=auto_repair_available,
        verification_method=f"envdoctor scan will probe for '{tool_id}' executable.",
    )


def make_tool_broken_finding(
    tool_id: str,
    error: str | None = None,
) -> DiagnosticFinding:
    """Create a stable TOOL_BROKEN finding."""
    return DiagnosticFinding(
        id=f"TOOL_BROKEN:{tool_id}",
        severity=Severity.CRITICAL,
        title=f"Tool '{tool_id}' executable failed to run",
        description=(
            f"Executable for '{tool_id}' exists but failed with execution error or non-zero exit."
        ),
        tool_id=tool_id,
        evidence=(error,) if error else (),
        probable_cause=error or "Process execution timed out, crashed, or returned non-zero.",
        recommended_action=(
            f"Verify permissions and dependencies for '{tool_id}', or reinstall."
        ),
        auto_repair_available=False,
        verification_method="envdoctor scan will verify executable runs successfully.",
    )


def make_version_unparseable_finding(
    tool_id: str,
    raw_output: str | None = None,
) -> DiagnosticFinding:
    """Create a stable VERSION_UNPARSEABLE finding."""
    evidence = (raw_output.strip(),) if raw_output else ()
    return DiagnosticFinding(
        id=f"VERSION_UNPARSEABLE:{tool_id}",
        severity=Severity.WARNING,
        title=f"Could not parse version for '{tool_id}'",
        description=(
            f"The tool '{tool_id}' ran successfully, but its version output did not match "
            "the declared catalog regular expression."
        ),
        tool_id=tool_id,
        evidence=evidence,
        probable_cause="Tool banner format may have changed or custom build was installed.",
        recommended_action="Inspect tool output and update catalog regex if necessary.",
        auto_repair_available=False,
        verification_method="envdoctor scan parses tool banner.",
    )


def make_compat_unverified_finding(
    tool_id: str,
    reason: str = "",
) -> DiagnosticFinding:
    """Create a stable COMPAT_UNVERIFIED finding (Severity.INFO)."""
    return DiagnosticFinding(
        id=f"COMPAT_UNVERIFIED:{tool_id}",
        severity=Severity.INFO,
        title=f"Tool '{tool_id}' version compatibility is unverified",
        description=reason or (
            f"No verified compatibility bounds exist for '{tool_id}' in configuration. "
            "Reported as unverified by default."
        ),
        tool_id=tool_id,
        evidence=(),
        probable_cause="No official version bounds verified for this tool in eSim 2.6.",
        recommended_action=(
            "Verify tool works with your schematics using 'envdoctor smoke'."
        ),
        auto_repair_available=False,
        verification_method="Run functional smoke test.",
    )


def make_compat_unsupported_finding(
    tool_id: str,
    reason: str = "",
) -> DiagnosticFinding:
    """Create a stable COMPAT_UNSUPPORTED finding."""
    return DiagnosticFinding(
        id=f"COMPAT_UNSUPPORTED:{tool_id}",
        severity=Severity.WARNING,
        title=f"Tool '{tool_id}' version is unsupported",
        description=reason or f"Tool '{tool_id}' version violates compatibility rules.",
        tool_id=tool_id,
        evidence=(),
        probable_cause="Installed tool version is outside supported version range.",
        recommended_action=f"Upgrade or switch '{tool_id}' to a supported version.",
        auto_repair_available=True,
        verification_method="envdoctor doctor will re-evaluate compatibility.",
    )


def make_smoke_failed_finding(
    tool_id: str,
    test_id: str,
    error: str | None = None,
    evidence: tuple[str, ...] = (),
) -> DiagnosticFinding:
    """Create a stable SMOKE_FAILED finding."""
    return DiagnosticFinding(
        id=f"SMOKE_FAILED:{tool_id}",
        severity=Severity.CRITICAL,
        title=f"Smoke test '{test_id}' failed for '{tool_id}'",
        description=(
            f"Functional simulation verification failed for '{tool_id}' ({test_id})."
        ),
        tool_id=tool_id,
        evidence=evidence,
        probable_cause=error or "Simulation output did not match expected physical result.",
        recommended_action=(
            f"Check simulator models, libraries, and runtime environment for '{tool_id}'."
        ),
        auto_repair_available=False,
        verification_method=f"envdoctor smoke --tool {tool_id}",
    )


def make_host_unsupported_finding(
    host_os: str,
    os_release: str,
    reason: str = "",
) -> DiagnosticFinding:
    """Create a stable HOST_UNSUPPORTED finding."""
    return DiagnosticFinding(
        id="HOST_UNSUPPORTED",
        severity=Severity.WARNING,
        title="Host operating system is not officially supported",
        description=reason or (
            f"Host platform '{host_os} {os_release}' has no documented support rule in eSim 2.6."
        ),
        tool_id=None,
        evidence=(),
        probable_cause="Operating system release is unverified or unsupported by eSim installers.",
        recommended_action=(
            "Run eSim on a supported Linux distribution (e.g. Ubuntu 24.04 LTS) or Windows 10/11."
        ),
        auto_repair_available=False,
        verification_method="envdoctor doctor inspects host platform.",
    )


def make_profile_not_applicable_finding(
    profile_id: str,
    reason: str,
) -> DiagnosticFinding:
    """Create a stable PROFILE_NOT_APPLICABLE finding."""
    return DiagnosticFinding(
        id=f"PROFILE_NOT_APPLICABLE:{profile_id}",
        severity=Severity.INFO,
        title=f"Workflow profile '{profile_id}' is not applicable",
        description=reason,
        profile_id=profile_id,
        evidence=(),
        probable_cause="Current install source does not package or support this workflow.",
        recommended_action="Use native installation if this workflow is required.",
        auto_repair_available=False,
        verification_method="Check install source configuration.",
    )


def make_ihp_ngspice_note_finding(
    evidence_note: str = "",
) -> DiagnosticFinding:
    """Create stable IHP_NGSPICE_NOTE informational finding."""
    return DiagnosticFinding(
        id="IHP_NGSPICE_NOTE",
        severity=Severity.INFO,
        title="IHP Open Source PDK ngspice recommendation",
        description=(
            "IHP PDK users require the latest ngspice built with OSDI support. "
            "Standard distribution packages may not support all IHP compact models."
        ),
        tool_id="ngspice",
        evidence=(evidence_note,) if evidence_note else (),
        probable_cause="OSDI and modern compact model requirements for IHP SG13G2 PDK.",
        recommended_action=(
            "If using IHP PDK, install latest ngspice via ihp/install-ngspice-latest.sh."
        ),
        auto_repair_available=False,
        verification_method="Check ngspice OSDI capability.",
    )
