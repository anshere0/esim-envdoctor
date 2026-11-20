"""Diagnostics page displaying findings and live action execution logs."""

from __future__ import annotations

from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHeaderView,
    QLabel,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from esim_envdoctor.domain.enums import Severity
from esim_envdoctor.domain.models import EnvironmentSnapshot


class DiagnosticsPage(QWidget):
    """View rendering diagnostic findings and live operation logs."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)

        splitter = QSplitter(Qt.Orientation.Vertical, self)
        layout.addWidget(splitter)

        # Upper pane: Findings table
        findings_widget = QWidget(self)
        f_layout = QVBoxLayout(findings_widget)
        f_layout.setContentsMargins(0, 0, 0, 0)
        f_label = QLabel("Diagnostic Findings:", findings_widget)
        f_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        f_layout.addWidget(f_label)

        self._findings_table = QTableWidget(0, 4, findings_widget)
        self._findings_table.setHorizontalHeaderLabels(
            ["Severity", "Finding ID", "Title", "Recommended Action"]
        )
        f_header = self._findings_table.horizontalHeader()
        f_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        f_header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        f_header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        f_header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        f_layout.addWidget(self._findings_table)
        splitter.addWidget(findings_widget)

        # Lower pane: Action / output log
        log_widget = QWidget(self)
        l_layout = QVBoxLayout(log_widget)
        l_layout.setContentsMargins(0, 0, 0, 0)
        l_label = QLabel("Execution Log & Action History:", log_widget)
        l_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        l_layout.addWidget(l_label)

        self._log_edit = QTextEdit(log_widget)
        self._log_edit.setReadOnly(True)
        self._log_edit.setStyleSheet(
            "background-color: #1e1e1e; color: #d4d4d4; font-family: monospace; font-size: 12px;"
        )
        l_layout.addWidget(self._log_edit)
        splitter.addWidget(log_widget)

    def update_snapshot(self, snapshot: EnvironmentSnapshot) -> None:
        """Populate findings table from an EnvironmentSnapshot."""
        self._findings_table.setRowCount(0)
        for row_idx, f in enumerate(snapshot.findings):
            self._findings_table.insertRow(row_idx)

            sev_item = QTableWidgetItem(f.severity.value)
            id_item = QTableWidgetItem(f.id)
            title_item = QTableWidgetItem(f.title)
            action_item = QTableWidgetItem(f.recommended_action)

            if f.severity == Severity.CRITICAL:
                sev_item.setForeground(Qt.GlobalColor.red)
            elif f.severity == Severity.WARNING:
                sev_item.setForeground(Qt.GlobalColor.darkYellow)
            else:
                sev_item.setForeground(Qt.GlobalColor.blue)

            self._findings_table.setItem(row_idx, 0, sev_item)
            self._findings_table.setItem(row_idx, 1, id_item)
            self._findings_table.setItem(row_idx, 2, title_item)
            self._findings_table.setItem(row_idx, 3, action_item)

    def append_log(self, text: str) -> None:
        """Append line to execution log."""
        self._log_edit.append(text)

    def clear_log(self) -> None:
        """Clear execution log."""
        self._log_edit.clear()
