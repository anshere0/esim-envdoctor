"""PyQt6 main application window and entrypoint for eSim EnvDoctor."""

from __future__ import annotations

import sys
from typing import Any

from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QStatusBar,
    QTabWidget,
    QToolBar,
)

from esim_envdoctor.domain.models import EnvironmentSnapshot, ToolDetection
from esim_envdoctor.ui.pages.diagnostics import DiagnosticsPage
from esim_envdoctor.ui.pages.overview import OverviewPage
from esim_envdoctor.ui.pages.toolchain import ToolchainPage
from esim_envdoctor.ui.worker import DoctorWorker, ScanWorker


class MainWindow(QMainWindow):
    """Main desktop interface for eSim EnvDoctor."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("eSim EnvDoctor — Toolchain Diagnostic Manager")
        self.resize(950, 680)

        self._tabs = QTabWidget(self)
        self.setCentralWidget(self._tabs)

        self.overview_page = OverviewPage(self)
        self.toolchain_page = ToolchainPage(self)
        self.diagnostics_page = DiagnosticsPage(self)

        self._tabs.addTab(self.overview_page, "Overview")
        self._tabs.addTab(self.toolchain_page, "Toolchain")
        self._tabs.addTab(self.diagnostics_page, "Diagnostics & Logs")

        self._status = QStatusBar(self)
        self.setStatusBar(self._status)
        self._status.showMessage("Ready")

        self._worker: ScanWorker | DoctorWorker | None = None
        self._setup_toolbar()

    def _setup_toolbar(self) -> None:
        """Create toolbar with action buttons."""
        toolbar = QToolBar("Main Controls", self)
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        self._act_scan = toolbar.addAction("Quick Scan")
        self._act_scan.triggered.connect(self.start_scan)

        self._act_doctor = toolbar.addAction("Run Doctor")
        self._act_doctor.triggered.connect(self.start_doctor)

        toolbar.addSeparator()
        self._act_clear = toolbar.addAction("Clear Logs")
        self._act_clear.triggered.connect(self.diagnostics_page.clear_log)

    def start_scan(self) -> None:
        """Execute asynchronous scan via QThread worker."""
        self._set_controls_enabled(False)
        self._status.showMessage("Scanning toolchain executables...")
        self.diagnostics_page.append_log("[INFO] Starting asynchronous toolchain scan...")

        worker = ScanWorker(self)
        worker.scan_completed.connect(self._on_scan_completed)
        worker.scan_failed.connect(self._on_scan_failed)
        self._worker = worker
        worker.start()

    def _on_scan_completed(self, detections: list[ToolDetection]) -> None:
        """Handle successful scan completion."""
        self.toolchain_page.update_detections(detections)
        msg = f"[SUCCESS] Toolchain scan completed ({len(detections)} tools evaluated)"
        self.diagnostics_page.append_log(msg)
        self._status.showMessage(f"Scan complete — {len(detections)} tools evaluated.")
        self._set_controls_enabled(True)

    def _on_scan_failed(self, error: str) -> None:
        """Handle scan failure."""
        self.diagnostics_page.append_log(f"[ERROR] Scan failed: {error}")
        self._status.showMessage("Scan failed.")
        self._set_controls_enabled(True)

    def start_doctor(self) -> None:
        """Execute asynchronous doctor verification via QThread worker."""
        self._set_controls_enabled(False)
        self._status.showMessage("Running doctor diagnostics & functional smoke tests...")
        self.diagnostics_page.append_log(
            "[INFO] Running complete doctor diagnostics and smoke tests..."
        )

        worker = DoctorWorker(parent=self)
        worker.doctor_completed.connect(self._on_doctor_completed)
        worker.doctor_failed.connect(self._on_doctor_failed)
        self._worker = worker
        worker.start()

    def _on_doctor_completed(self, snapshot: EnvironmentSnapshot, exit_code: int) -> None:
        """Handle doctor completion updating all 3 pages."""
        self.overview_page.update_snapshot(snapshot)
        self.toolchain_page.update_snapshot(snapshot)
        self.diagnostics_page.update_snapshot(snapshot)
        status_text = (
            "All systems operational"
            if exit_code == 0
            else f"Diagnostics finished (exit code {exit_code})"
        )
        self.diagnostics_page.append_log(f"[DONE] Doctor completed: {status_text}")
        self._status.showMessage(status_text)
        self._set_controls_enabled(True)

    def _on_doctor_failed(self, error: str) -> None:
        """Handle doctor failure."""
        self.diagnostics_page.append_log(f"[ERROR] Doctor failed: {error}")
        self._status.showMessage("Doctor run failed.")
        self._set_controls_enabled(True)

    def _set_controls_enabled(self, enabled: bool) -> None:
        """Toggle action buttons during asynchronous execution."""
        self._act_scan.setEnabled(enabled)
        self._act_doctor.setEnabled(enabled)


def main(argv: list[str] | None = None) -> int:
    """Entry point for envdoctor-gui."""
    app = QApplication(argv or sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
