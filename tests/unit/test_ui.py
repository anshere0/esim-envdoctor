"""GUI unit tests verifying PyQt6 window, pages, and workers offscreen with pytest-qt."""

from __future__ import annotations

import importlib.util

import pytest

HAS_PYQT6 = importlib.util.find_spec("PyQt6") is not None

if HAS_PYQT6:
    from esim_envdoctor.domain.enums import Presence, Readiness, Severity
    from esim_envdoctor.domain.models import (
        CapabilityAssessment,
        DiagnosticFinding,
        EnvironmentSnapshot,
        ToolDetection,
    )
    from esim_envdoctor.ui.app import MainWindow
    from esim_envdoctor.ui.pages.diagnostics import DiagnosticsPage
    from esim_envdoctor.ui.pages.overview import OverviewPage
    from esim_envdoctor.ui.pages.toolchain import ToolchainPage
    from esim_envdoctor.ui.worker import DoctorWorker, ScanWorker


pytestmark = [
    pytest.mark.gui,
    pytest.mark.skipif(not HAS_PYQT6, reason="PyQt6 not installed in current environment"),
]


def _make_dummy_snapshot() -> EnvironmentSnapshot:
    return EnvironmentSnapshot(
        snapshot_version=1,
        generated_at="2026-11-20T10:00:00Z",
        tool_version="envdoctor 0.1.0",
        host={"os": "linux", "os_release": "24.04", "arch": "x86_64", "install_source": "native"},
        esim_target_release="2.6",
        detections=(
            ToolDetection(
                tool_id="ngspice",
                presence=Presence.FOUND,
                executable_path="/usr/bin/ngspice",
                candidates=("/usr/bin/ngspice",),
                parsed_version="42",
                source="path",
            ),
        ),
        assessments=(),
        smoke_results=(),
        capabilities=(
            CapabilityAssessment(
                profile_id="spice_engine",
                readiness=Readiness.READY,
                satisfied=("ngspice",),
                reasons=("All checks passed",),
            ),
        ),
        findings=(
            DiagnosticFinding(
                id="TEST_FINDING",
                severity=Severity.INFO,
                title="Test finding title",
                description="Test description",
                recommended_action="No action needed",
            ),
        ),
    )


def test_main_window_tabs_and_controls(qtbot):
    """Verify MainWindow initializes with three pages and controls."""
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.windowTitle() == "eSim EnvDoctor — Toolchain Diagnostic Manager"
    assert window._tabs.count() == 3
    assert window._tabs.tabText(0) == "Overview"
    assert window._tabs.tabText(1) == "Toolchain"
    assert window._tabs.tabText(2) == "Diagnostics & Logs"
    assert window._status.currentMessage() == "Ready"


def test_overview_page_populates(qtbot):
    """Verify OverviewPage displays host info and capability status."""
    page = OverviewPage()
    qtbot.addWidget(page)

    snap = _make_dummy_snapshot()
    page.update_snapshot(snap)

    assert "linux 24.04" in page._host_label.text()
    assert page._table.rowCount() == 1
    assert page._table.item(0, 0).text() == "spice_engine"
    assert page._table.item(0, 1).text() == "READY"
    assert page._table.item(0, 2).text() == "ngspice"


def test_toolchain_page_populates(qtbot):
    """Verify ToolchainPage displays tool detection records."""
    page = ToolchainPage()
    qtbot.addWidget(page)

    detections = [
        ToolDetection(
            tool_id="ghdl",
            presence=Presence.FOUND,
            executable_path="/usr/bin/ghdl",
            parsed_version="4.1.0",
            source="path",
        ),
        ToolDetection(
            tool_id="kicad",
            presence=Presence.MISSING,
            source="path",
        ),
    ]
    page.update_detections(detections)

    assert page._table.rowCount() == 2
    assert page._table.item(0, 0).text() == "ghdl"
    assert page._table.item(0, 1).text() == "FOUND"
    assert page._table.item(0, 2).text() == "4.1.0"
    assert page._table.item(1, 0).text() == "kicad"
    assert page._table.item(1, 1).text() == "MISSING"


def test_diagnostics_page_populates(qtbot):
    """Verify DiagnosticsPage displays findings and appends logs."""
    page = DiagnosticsPage()
    qtbot.addWidget(page)

    snap = _make_dummy_snapshot()
    page.update_snapshot(snap)

    assert page._findings_table.rowCount() == 1
    assert page._findings_table.item(0, 0).text() == "INFO"
    assert page._findings_table.item(0, 1).text() == "TEST_FINDING"

    page.append_log("Starting installation...")
    assert "Starting installation..." in page._log_edit.toPlainText()

    page.clear_log()
    assert page._log_edit.toPlainText() == ""


def test_main_window_scan_dispatch(qtbot, monkeypatch):
    """Verify MainWindow triggers scan worker and updates toolchain page."""
    window = MainWindow()
    qtbot.addWidget(window)

    dummy_dets = [
        ToolDetection(
            tool_id="ngspice",
            presence=Presence.FOUND,
            executable_path="/usr/bin/ngspice",
            parsed_version="42",
        )
    ]

    class FakeScanWorker(ScanWorker):
        def start(self, priority=None):
            self.scan_completed.emit(dummy_dets)

    monkeypatch.setattr("esim_envdoctor.ui.app.ScanWorker", FakeScanWorker)

    window.start_scan()
    assert window.toolchain_page._table.rowCount() == 1
    assert window.toolchain_page._table.item(0, 0).text() == "ngspice"
    assert "Scan complete" in window._status.currentMessage()


def test_main_window_doctor_dispatch(qtbot, monkeypatch):
    """Verify MainWindow triggers doctor worker and updates all pages."""
    window = MainWindow()
    qtbot.addWidget(window)

    snap = _make_dummy_snapshot()

    class FakeDoctorWorker(DoctorWorker):
        def start(self, priority=None):
            self.doctor_completed.emit(snap, 0)

    monkeypatch.setattr("esim_envdoctor.ui.app.DoctorWorker", FakeDoctorWorker)

    window.start_doctor()
    assert window.overview_page._table.rowCount() == 1
    assert window.toolchain_page._table.rowCount() == 1
    assert window.diagnostics_page._findings_table.rowCount() == 1
    assert "All systems operational" in window._status.currentMessage()
