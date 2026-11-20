"""Overview page displaying host environment information and capability workflow readiness."""

from __future__ import annotations

from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from esim_envdoctor.domain.models import EnvironmentSnapshot


class OverviewPage(QWidget):
    """View rendering environment overview and capability workflow readiness."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)

        self._host_label = QLabel("Host: Scanning...", self)
        self._host_label.setStyleSheet("font-weight: bold; font-size: 13px; margin-bottom: 6px;")
        layout.addWidget(self._host_label)

        self._table = QTableWidget(0, 4, self)
        self._table.setHorizontalHeaderLabels(
            ["Workflow Profile", "Readiness", "Satisfied", "Details"]
        )
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self._table)

    def update_snapshot(self, snapshot: EnvironmentSnapshot) -> None:
        """Populate capability profiles and host details from snapshot."""
        host = snapshot.host
        self._host_label.setText(
            f"Host: {host.get('os', 'unknown')} {host.get('os_release', '')} "
            f"({host.get('arch', '')}) · Install Source: {host.get('install_source', 'unknown')} "
            f"· Target eSim: {snapshot.esim_target_release}"
        )

        self._table.setRowCount(0)
        for row_idx, cap in enumerate(snapshot.capabilities):
            self._table.insertRow(row_idx)

            p_item = QTableWidgetItem(cap.profile_id)
            s_item = QTableWidgetItem(cap.readiness.value)
            sat_item = QTableWidgetItem(", ".join(cap.satisfied) if cap.satisfied else "-")
            details = "; ".join(cap.reasons) if cap.reasons else "All checks satisfied."
            d_item = QTableWidgetItem(details)

            if cap.readiness.value == "READY":
                s_item.setForeground(Qt.GlobalColor.darkGreen)
            elif cap.readiness.value in ("BLOCKED", "DEGRADED"):
                s_item.setForeground(Qt.GlobalColor.red)

            self._table.setItem(row_idx, 0, p_item)
            self._table.setItem(row_idx, 1, s_item)
            self._table.setItem(row_idx, 2, sat_item)
            self._table.setItem(row_idx, 3, d_item)
