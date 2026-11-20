"""Background QThread workers ensuring the UI never freezes during diagnostics."""

from __future__ import annotations

from typing import Any

from PyQt6.QtCore import QThread, pyqtSignal

from esim_envdoctor.domain.models import InstallPlan, OperationResult, ToolDetection
from esim_envdoctor.services.doctor_service import DoctorService
from esim_envdoctor.services.install_service import InstallService
from esim_envdoctor.services.scan_service import ScanService


class ScanWorker(QThread):
    """Executes toolchain scan asynchronously off the main Qt UI thread."""

    scan_completed = pyqtSignal(list)
    scan_failed = pyqtSignal(str)

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._service = ScanService()

    def run(self) -> None:
        """Run tool discovery on worker thread."""
        try:
            detections: list[ToolDetection] = self._service.scan_all()
            self.scan_completed.emit(detections)
        except Exception as exc:
            self.scan_failed.emit(str(exc))


class DoctorWorker(QThread):
    """Executes doctor verification, smoke tests, and rules evaluation."""

    doctor_completed = pyqtSignal(object, int)
    doctor_failed = pyqtSignal(str)

    def __init__(self, profile_id: str | None = None, parent: Any = None) -> None:
        super().__init__(parent)
        self._profile_id = profile_id
        self._service = DoctorService()

    def run(self) -> None:
        """Run complete doctor diagnostics on worker thread."""
        try:
            snapshot, exit_code = self._service.run_doctor(
                profile_id=self._profile_id, run_smoke=True, save_to_disk=True
            )
            self.doctor_completed.emit(snapshot, exit_code)
        except Exception as exc:
            self.doctor_failed.emit(str(exc))


class InstallWorker(QThread):
    """Executes package install plans while streaming live stdout/stderr lines."""

    output_line = pyqtSignal(str)
    install_completed = pyqtSignal(object)
    install_failed = pyqtSignal(str)

    def __init__(self, plan: InstallPlan, parent: Any = None) -> None:
        super().__init__(parent)
        self._plan = plan
        self._service = InstallService()

    def run(self) -> None:
        """Execute mutation plan streaming output lines to the log pane."""
        try:
            result: OperationResult = self._service.execute_plan(
                self._plan, on_output_line=self.output_line.emit
            )
            self.install_completed.emit(result)
        except Exception as exc:
            self.install_failed.emit(str(exc))
