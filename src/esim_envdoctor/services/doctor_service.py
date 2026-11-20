"""Doctor service coordinating scan, compatibility, smoke verification, and snapshotting."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from esim_envdoctor.compatibility.engine import (
    assess_all_capabilities,
    assess_platform,
    assess_tools,
    evaluate_capability,
)
from esim_envdoctor.compatibility.profiles import get_profile_by_id, load_capability_profiles
from esim_envdoctor.compatibility.rules import load_compatibility_rules
from esim_envdoctor.diagnostics.engine import generate_findings
from esim_envdoctor.diagnostics.smoke_tests import SmokeTestRunner
from esim_envdoctor.discovery.catalog import load_catalog
from esim_envdoctor.domain.enums import Presence, Readiness
from esim_envdoctor.domain.models import (
    CapabilityAssessment,
    DiagnosticFinding,
    EnvironmentSnapshot,
    SmokeResult,
    ToolDetection,
    ToolSpec,
    VersionAssessment,
)
from esim_envdoctor.persistence.snapshots import save_snapshot
from esim_envdoctor.platform.host import HostInfo
from esim_envdoctor.services.scan_service import ScanService


def _calculate_exit_code(snapshot: EnvironmentSnapshot) -> int:
    """Calculate CLI exit code from capability profile readiness (0/10/20)."""
    has_blocked = any(c.readiness == Readiness.BLOCKED for c in snapshot.capabilities)
    if has_blocked:
        return 20
    has_degraded = any(c.readiness == Readiness.DEGRADED for c in snapshot.capabilities)
    if has_degraded:
        return 10
    return 0


class DoctorService:
    """Coordinates environment inspection, verification, and diagnostics."""

    def __init__(
        self,
        scan_service: ScanService | None = None,
        smoke_runner: SmokeTestRunner | None = None,
        catalog_path: Path | str | None = None,
        rules_path: Path | str | None = None,
        profiles_path: Path | str | None = None,
    ) -> None:
        self._scan_service = scan_service or ScanService(catalog_path=catalog_path)
        self._smoke_runner = smoke_runner or SmokeTestRunner()
        self._rules = load_compatibility_rules(rules_path)
        self._profiles = load_capability_profiles(profiles_path)
        tools = load_catalog(catalog_path)
        self._tool_specs: dict[str, ToolSpec] = {t.id: t for t in tools}

    def run_doctor(
        self,
        profile_id: str | None = None,
        install_source_override: str | None = None,
        run_smoke: bool = True,
        save_to_disk: bool = True,
    ) -> tuple[EnvironmentSnapshot, int]:
        """Execute full health check across toolchain and return snapshot with exit code."""
        detections = self._scan_service.scan_all()
        host_info = self._scan_service.host
        install_source = install_source_override or host_info.install_source

        platform_ass = assess_platform(
            host_os=host_info.os,
            os_release=host_info.os_release,
            install_source=install_source,
            rules=self._rules,
        )

        assessments = assess_tools(detections, self._rules)
        smoke_results = self._run_smoke_tests(detections) if run_smoke else []

        capabilities = self._evaluate_capabilities(
            profile_id=profile_id,
            det_map={d.tool_id: d for d in detections},
            ass_map={a.tool_id: a for a in assessments},
            smoke_map={s.tool_id: s for s in smoke_results},
            install_source=install_source,
        )

        findings = generate_findings(
            detections=detections,
            assessments=assessments,
            capabilities=capabilities,
            platform_assessment=platform_ass,
            smoke_results=smoke_results,
            tool_specs=self._tool_specs,
            include_ihp_note=True,
        )

        snapshot = self._build_snapshot(
            host_info, detections, assessments, smoke_results, capabilities, findings
        )
        if save_to_disk:
            save_snapshot(snapshot)

        return snapshot, _calculate_exit_code(snapshot)

    def _build_snapshot(
        self,
        host_info: HostInfo,
        detections: list[ToolDetection],
        assessments: tuple[VersionAssessment, ...],
        smoke_results: list[SmokeResult],
        capabilities: tuple[CapabilityAssessment, ...],
        findings: tuple[DiagnosticFinding, ...],
    ) -> EnvironmentSnapshot:
        """Assemble complete environment snapshot instance."""
        return EnvironmentSnapshot(
            snapshot_version=1,
            generated_at=datetime.now(timezone.utc).isoformat(),
            tool_version="envdoctor 0.1.0",
            host=host_info.to_dict(),
            esim_target_release=self._rules.target_esim_release,
            detections=tuple(detections),
            assessments=assessments,
            smoke_results=tuple(smoke_results),
            capabilities=capabilities,
            findings=findings,
        )

    def _run_smoke_tests(self, detections: list[ToolDetection]) -> list[SmokeResult]:
        """Run smoke tests for found tools that define a smoke test."""
        results: list[SmokeResult] = []
        for d in detections:
            spec = self._tool_specs.get(d.tool_id)
            if not spec or not spec.smoke_test:
                continue
            if d.presence != Presence.FOUND or not d.executable_path:
                continue
            res = self._smoke_runner.run_smoke_test(
                tool_id=d.tool_id,
                executable_path=d.executable_path,
                test_id=spec.smoke_test,
            )
            results.append(res)
        return results

    def _evaluate_capabilities(
        self,
        profile_id: str | None,
        det_map: dict[str, ToolDetection],
        ass_map: dict[str, Any],
        smoke_map: dict[str, SmokeResult],
        install_source: str,
    ) -> tuple[CapabilityAssessment, ...]:
        """Evaluate either a single requested profile or all declared profiles."""
        if profile_id:
            target = get_profile_by_id(self._profiles, profile_id)
            if not target:
                return ()
            assessment = evaluate_capability(
                profile=target,
                detections=det_map,
                assessments=ass_map,
                smoke_results=smoke_map,
                install_source=install_source,
            )
            return (assessment,)

        return assess_all_capabilities(
            profiles=self._profiles,
            detections=det_map,
            assessments=ass_map,
            smoke_results=smoke_map,
            install_source=install_source,
        )
