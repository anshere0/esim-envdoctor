"""Unit tests for snapshot drift diff engine, formatting, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from esim_envdoctor.cli import main
from esim_envdoctor.domain.enums import Presence, Readiness, Severity
from esim_envdoctor.domain.models import (
    CapabilityAssessment,
    DiagnosticFinding,
    EnvironmentSnapshot,
    ToolDetection,
)
from esim_envdoctor.persistence.snapshots import compute_snapshot_diff, save_snapshot
from esim_envdoctor.services.report_service import ReportService


def _make_dummy_snapshot(
    detections: list[ToolDetection] | None = None,
    capabilities: list[CapabilityAssessment] | None = None,
    findings: list[DiagnosticFinding] | None = None,
) -> EnvironmentSnapshot:
    return EnvironmentSnapshot(
        snapshot_version=1,
        generated_at="2026-11-20T10:00:00Z",
        tool_version="envdoctor 0.1.0",
        host={"os": "linux", "os_release": "24.04", "arch": "x86_64", "install_source": "native"},
        esim_target_release="2.6",
        detections=tuple(detections or []),
        assessments=(),
        smoke_results=(),
        capabilities=tuple(capabilities or []),
        findings=tuple(findings or []),
    )


def test_diff_no_changes():
    """Verify comparing identical snapshots detects zero drift."""
    snap1 = _make_dummy_snapshot([
        ToolDetection(
            tool_id="ngspice",
            presence=Presence.FOUND,
            executable_path="/usr/bin/ngspice",
            candidates=("/usr/bin/ngspice",),
            parsed_version="42",
        )
    ])
    snap2 = _make_dummy_snapshot([
        ToolDetection(
            tool_id="ngspice",
            presence=Presence.FOUND,
            executable_path="/usr/bin/ngspice",
            candidates=("/usr/bin/ngspice",),
            parsed_version="42",
        )
    ])

    diff = compute_snapshot_diff(snap1, snap2)
    assert diff["has_changes"] is False
    assert diff["newly_installed"] == []
    assert diff["newly_missing"] == []
    assert diff["changed_versions"] == []
    assert diff["changed_paths"] == []
    assert diff["readiness_changes"] == []

    text = ReportService.format_diff(diff)
    assert "No environment drift detected" in text


def test_diff_tool_install_and_missing():
    """Verify detection of newly installed and newly missing tools."""
    snap_before = _make_dummy_snapshot([
        ToolDetection(tool_id="ghdl", presence=Presence.FOUND, parsed_version="4.1.0"),
        ToolDetection(tool_id="ngspice", presence=Presence.MISSING),
    ])
    snap_after = _make_dummy_snapshot([
        ToolDetection(tool_id="ghdl", presence=Presence.MISSING),
        ToolDetection(
            tool_id="ngspice",
            presence=Presence.FOUND,
            parsed_version="42",
            executable_path="/usr/bin/ngspice",
        ),
    ])

    diff = compute_snapshot_diff(snap_before, snap_after)
    assert diff["has_changes"] is True
    assert "ghdl" in diff["newly_missing"]
    assert any(
        item["tool_id"] == "ngspice" and item["version"] == "42"
        for item in diff["newly_installed"]
    )

    text = ReportService.format_diff(diff)
    assert "NEWLY INSTALLED TOOLS" in text
    assert "NEWLY MISSING TOOLS" in text


def test_diff_version_path_and_readiness_changes():
    """Verify version change, path change, and capability readiness drift."""
    snap_a = _make_dummy_snapshot(
        detections=[
            ToolDetection(
                tool_id="ngspice",
                presence=Presence.FOUND,
                executable_path="/usr/local/bin/ngspice",
                parsed_version="42",
            )
        ],
        capabilities=[
            CapabilityAssessment(
                profile_id="spice_engine",
                readiness=Readiness.BLOCKED,
                missing=("ngspice",),
            )
        ],
        findings=[
            DiagnosticFinding(
                id="TOOL_MISSING:ngspice",
                severity=Severity.CRITICAL,
                title="Ngspice missing",
                description="Ngspice missing",
            )
        ],
    )
    snap_b = _make_dummy_snapshot(
        detections=[
            ToolDetection(
                tool_id="ngspice",
                presence=Presence.FOUND,
                executable_path="/opt/bin/ngspice",
                parsed_version="43",
            )
        ],
        capabilities=[
            CapabilityAssessment(
                profile_id="spice_engine",
                readiness=Readiness.READY,
                satisfied=("ngspice",),
            )
        ],
        findings=[],
    )

    diff = compute_snapshot_diff(snap_a, snap_b)
    assert diff["has_changes"] is True

    # Versions
    assert diff["changed_versions"] == [{"tool_id": "ngspice", "old": "42", "new": "43"}]
    # Paths
    assert diff["changed_paths"] == [
        {"tool_id": "ngspice", "old": "/usr/local/bin/ngspice", "new": "/opt/bin/ngspice"}
    ]
    # Readiness
    assert diff["readiness_changes"] == [
        {"profile_id": "spice_engine", "old": "BLOCKED", "new": "READY"}
    ]
    # Findings
    assert "TOOL_MISSING:ngspice" in diff["findings_diff"]["resolved"]

    formatted = ReportService.format_diff(diff)
    assert "CHANGED TOOL VERSIONS" in formatted
    assert "42 -> 43" in formatted
    assert "CAPABILITY READINESS CHANGES" in formatted
    assert "BLOCKED -> READY" in formatted


def test_cli_diff_subcommand(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """Test CLI diff with explicit files and default fallback."""
    snap1 = _make_dummy_snapshot([ToolDetection(tool_id="ngspice", presence=Presence.MISSING)])
    snap2 = _make_dummy_snapshot([
        ToolDetection(
            tool_id="ngspice",
            presence=Presence.FOUND,
            executable_path="/usr/bin/ngspice",
            parsed_version="42",
        )
    ])

    file1 = save_snapshot(snap1, snapshots_dir=tmp_path)
    file2 = save_snapshot(snap2, snapshots_dir=tmp_path)

    # 1. Explicit --a and --b with JSON output
    rc = main(["diff", "--a", str(file1), "--b", str(file2), "--json"])
    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert data["has_changes"] is True
    assert any(item["tool_id"] == "ngspice" for item in data["newly_installed"])

    # 2. Explicit --a and --b with terminal table
    rc = main(["diff", "--a", str(file1), "--b", str(file2)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "NEWLY INSTALLED TOOLS" in out
    assert "ngspice" in out


def test_cli_diff_error_on_missing_snapshots(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
):
    """Test CLI diff gracefully handles missing files or insufficient snapshots."""
    monkeypatch.setenv("ENVDOCTOR_HOME", str(tmp_path))

    # Zero snapshots available
    rc = main(["diff"])
    assert rc == 1
    err = capsys.readouterr().err
    assert "Need at least 2 saved snapshots" in err

    # Nonexistent specified file
    rc = main(["diff", "--a", str(tmp_path / "nope1.json"), "--b", str(tmp_path / "nope2.json")])
    assert rc == 1
    assert "not found" in capsys.readouterr().err
