"""Toolchain page displaying discovered tools, statuses, versions, and paths."""

from __future__ import annotations

from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from esim_envdoctor.domain.enums import Presence
from esim_envdoctor.domain.models import EnvironmentSnapshot, ToolDetection


class ToolchainPage(QWidget):
    """View rendering discovered toolchain executables, statuses, and versions."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)

        self._table = QTableWidget(0, 5, self)
        self._table.setHorizontalHeaderLabels(["Tool", "Status", "Version", "Path", "Source"])
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self._table)

    def update_detections(self, detections: list[ToolDetection]) -> None:
        """Populate table from a list of ToolDetection objects."""
        self._table.setRowCount(0)
        for row_idx, det in enumerate(detections):
            self._table.insertRow(row_idx)

            t_item = QTableWidgetItem(det.tool_id)
            s_item = QTableWidgetItem(det.presence.value)
            v_item = QTableWidgetItem(det.parsed_version or "-")
            p_item = QTableWidgetItem(det.executable_path or "-")
            src_item = QTableWidgetItem(det.source)

            if det.presence == Presence.FOUND:
                s_item.setForeground(Qt.GlobalColor.darkGreen)
            elif det.presence == Presence.MISSING:
                s_item.setForeground(Qt.GlobalColor.red)
            else:
                s_item.setForeground(Qt.GlobalColor.darkYellow)

            self._table.setItem(row_idx, 0, t_item)
            self._table.setItem(row_idx, 1, s_item)
            self._table.setItem(row_idx, 2, v_item)
            self._table.setItem(row_idx, 3, p_item)
            self._table.setItem(row_idx, 4, src_item)

    def update_snapshot(self, snapshot: EnvironmentSnapshot) -> None:
        """Populate table from an EnvironmentSnapshot."""
        self.update_detections(list(snapshot.detections))
