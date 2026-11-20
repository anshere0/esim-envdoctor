"""Domain data structures and frozen models for eSim EnvDoctor."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from esim_envdoctor.domain.enums import (
    Compat,
    EvidenceLevel,
    OpState,
    Presence,
    Readiness,
    Severity,
    Tier,
)


@dataclass(frozen=True)
class ToolSpec:
    """Tool specification declared in catalog."""

    id: str
    name: str
    tier: Tier
    role: str
    executables: dict[str, list[str]]
    version_args: list[str]
    version_regex: str
    apt_package: str | None = None
    auto_install_allowed: bool = True
    smoke_test: str | None = None
    capabilities: tuple[str, ...] = field(default_factory=tuple)
    docs_url: str = ""
    role_evidence: str = ""
    version_regex_status: str = ""
    apt_package_status: str = ""
    windows_search_globs: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class CommandResult:
    """Result of an executed external process."""

    argv: list[str]
    returncode: int | None
    stdout: str
    stderr: str
    duration_s: float
    timed_out: bool = False
    error: str | None = None


@dataclass(frozen=True)
class ToolDetection:
    """Tool detection record capturing presence and version on host."""

    tool_id: str
    presence: Presence
    executable_path: str | None = None
    candidates: tuple[str, ...] = field(default_factory=tuple)
    raw_version_output: str | None = None
    parsed_version: str | None = None
    source: str = "path"
    error: str | None = None
    checked_at: str = ""


@dataclass(frozen=True)
class VersionAssessment:
    """Assessment of tool version compatibility against rules."""

    tool_id: str
    compat: Compat
    evidence_level: EvidenceLevel
    rule_id: str | None = None
    reason: str = ""
    source_url: str | None = None


@dataclass(frozen=True)
class SmokeResult:
    """Result of running a tool smoke test."""

    tool_id: str
    test_id: str
    passed: bool
    measured: float | str | None = None
    expected: float | str | None = None
    tolerance: float | None = None
    duration_s: float = 0.0
    evidence: tuple[str, ...] = field(default_factory=tuple)
    error: str | None = None


@dataclass(frozen=True)
class CapabilityProfile:
    """Declared capability workflow profile."""

    id: str
    name: str
    required: tuple[str, ...] = field(default_factory=tuple)
    optional: tuple[str, ...] = field(default_factory=tuple)
    applicable_install_sources: tuple[str, ...] = field(default_factory=tuple)
    evidence: str = ""
    not_applicable_reason: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class CapabilityAssessment:
    """Evaluation result of a workflow capability profile."""

    profile_id: str
    readiness: Readiness
    satisfied: tuple[str, ...] = field(default_factory=tuple)
    missing: tuple[str, ...] = field(default_factory=tuple)
    failed_checks: tuple[str, ...] = field(default_factory=tuple)
    reasons: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class DiagnosticFinding:
    """Stable actionable diagnostic finding."""

    id: str
    severity: Severity
    title: str
    description: str
    tool_id: str | None = None
    profile_id: str | None = None
    evidence: tuple[str, ...] = field(default_factory=tuple)
    probable_cause: str = ""
    recommended_action: str = ""
    auto_repair_available: bool = False
    verification_method: str = ""


@dataclass(frozen=True)
class InstallPlan:
    """Two-phase mutation plan for installing or upgrading a tool."""

    plan_id: str
    action: str
    tool_id: str
    backend: str = "apt"
    package: str = ""
    current_version: str | None = None
    candidate_version: str | None = None
    commands: tuple[tuple[str, ...], ...] = field(default_factory=tuple)
    requires_elevation: bool = False
    warnings: tuple[str, ...] = field(default_factory=tuple)
    expected_changes: tuple[str, ...] = field(default_factory=tuple)
    status: str = "READY"
    refusal_reason: str | None = None


@dataclass(frozen=True)
class OperationResult:
    """Lifecycle record of an executed installation/upgrade operation."""

    plan_id: str
    final_state: OpState
    transitions: tuple[dict[str, str], ...] = field(default_factory=tuple)
    command_results: tuple[CommandResult, ...] = field(default_factory=tuple)
    verification: dict[str, Any] = field(default_factory=dict)
    summary: str = ""
    finished_at: str = ""


@dataclass(frozen=True)
class EnvironmentSnapshot:
    """Complete captured state of the toolchain environment."""

    snapshot_version: int = 1
    generated_at: str = ""
    tool_version: str = "envdoctor 0.1.0"
    host: dict[str, Any] = field(default_factory=dict)
    esim_target_release: str = "2.6"
    detections: tuple[ToolDetection, ...] = field(default_factory=tuple)
    assessments: tuple[VersionAssessment, ...] = field(default_factory=tuple)
    smoke_results: tuple[SmokeResult, ...] = field(default_factory=tuple)
    capabilities: tuple[CapabilityAssessment, ...] = field(default_factory=tuple)
    findings: tuple[DiagnosticFinding, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ConfigFile:
    """Persistent user configuration."""

    schema_version: int = 1
    esim: dict[str, str] = field(
        default_factory=lambda: {"target_release": "2.6", "install_source": "unknown"}
    )
    tools: dict[str, dict[str, Any]] = field(default_factory=dict)
    preferences: dict[str, bool] = field(
        default_factory=lambda: {
            "require_confirmation": True,
            "verify_after_install": True,
            "redact_exports": True,
        }
    )
