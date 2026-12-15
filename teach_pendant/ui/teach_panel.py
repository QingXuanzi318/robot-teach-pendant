"""Teach-point list, trajectory playback and program persistence UI."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .mock_controller import JOINT_NAMES, MockController
from .widgets import Card, PillLabel


class TeachPanel(Card):
    def __init__(self, controller: MockController, programs_dir: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.programs_dir = programs_dir
        self._points: list[dict] = []
        self.setMinimumHeight(226)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 10, 16, 10)
        root.setSpacing(7)

        header = QHBoxLayout()
        header.setSpacing(8)
        title = QLabel("示教点与轨迹")
        title.setObjectName("cardTitle")
        header.addWidget(title)
        subtitle = QLabel("记录当前六轴位姿，按顺序播放或保存为 JSON 程序")
        subtitle.setObjectName("cardSubtitle")
        header.addWidget(subtitle)
        header.addStretch(1)
        self.count_pill = PillLabel("0 POINTS", "accent")
        header.addWidget(self.count_pill)
        self.data_source = PillLabel("MOCK DATA", "neutral")
        header.addWidget(self.data_source)
        root.addLayout(header)

        toolbar = QFrame()
        toolbar.setObjectName("teachToolbar")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(9, 5, 9, 5)
        toolbar_layout.setSpacing(6)

        teach_label = QLabel("示教点")
        teach_label.setObjectName("toolbarGroupLabel")
        toolbar_layout.addWidget(teach_label)

        self.record_btn = QPushButton("＋ 记录")
        self.record_btn.setObjectName("primaryButton")
        self.record_btn.setToolTip("记录当前六个关节位置（Ctrl+R）")
        self.record_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        toolbar_layout.addWidget(self.record_btn)

        self.rename_btn = QPushButton("重命名")
        self.rename_btn.setObjectName("secondaryButton")
        self.rename_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        toolbar_layout.addWidget(self.rename_btn)

        self.delete_btn = QPushButton("删除")
        self.delete_btn.setObjectName("tableDangerButton")
        self.delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        toolbar_layout.addWidget(self.delete_btn)

        self.clear_btn = QPushButton("清空")
        self.clear_btn.setObjectName("tableDangerButton")
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        toolbar_layout.addWidget(self.clear_btn)

        sep = QFrame()
        sep.setObjectName("toolbarSeparator")
        sep.setFixedSize(1, 20)
        toolbar_layout.addSpacing(2)
        toolbar_layout.addWidget(sep)
        toolbar_layout.addSpacing(2)

        play_label = QLabel("轨迹")
        play_label.setObjectName("toolbarGroupLabel")
        toolbar_layout.addWidget(play_label)

        self.play_btn = QPushButton("▶  播放")
        self.play_btn.setObjectName("playButton")
        self.play_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        toolbar_layout.addWidget(self.play_btn)
        self.pause_btn = QPushButton("暂停")
        self.pause_btn.setObjectName("secondaryButton")
        self.pause_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        toolbar_layout.addWidget(self.pause_btn)
        self.stop_btn = QPushButton("停止")
        self.stop_btn.setObjectName("secondaryButton")
        self.stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        toolbar_layout.addWidget(self.stop_btn)

        toolbar_layout.addStretch(1)
        self.save_btn = QPushButton("保存程序")
        self.save_btn.setObjectName("subtleButton")
        self.save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        toolbar_layout.addWidget(self.save_btn)
        self.load_btn = QPushButton("加载程序")
        self.load_btn.setObjectName("subtleButton")
        self.load_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        toolbar_layout.addWidget(self.load_btn)
        root.addWidget(toolbar)

        self.table = QTableWidget(0, 5)
        self.table.setObjectName("teachTable")
        self.table.setHorizontalHeaderLabels(["序号", "示教点名称", "六轴快照", "记录时间", "状态"])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.table.setWordWrap(False)
        self.table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        header_view = self.table.horizontalHeader()
        header_view.setHighlightSections(False)
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header_view.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(0, 48)
        self.table.setColumnWidth(4, 74)
        self.table.verticalHeader().setDefaultSectionSize(31)
        root.addWidget(self.table, 1)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.progress = QProgressBar()
        self.progress.setObjectName("teachProgress")
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        footer.addWidget(self.progress, 1)
        self.playback_label = QLabel("待机")
        self.playback_label.setObjectName("playbackLabel")
        self.playback_label.setFixedWidth(64)
        self.playback_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        footer.addWidget(self.playback_label)
        root.addLayout(footer)

        self.record_btn.clicked.connect(self._record_point)
        self.rename_btn.clicked.connect(self._rename_point)
        self.delete_btn.clicked.connect(self._delete_point)
        self.clear_btn.clicked.connect(self._clear_points)
        self.play_btn.clicked.connect(self._play)
        self.pause_btn.clicked.connect(controller.pause_playback)
        self.stop_btn.clicked.connect(lambda: controller.stop_playback())
        self.save_btn.clicked.connect(self._save_program)
        self.load_btn.clicked.connect(self._load_program)
        self.table.itemDoubleClicked.connect(lambda _: self._rename_point())

        controller.points_changed.connect(self.set_points)
        controller.playback_state_changed.connect(self._playback_state_changed)
        controller.playback_progress_changed.connect(self._progress_changed)
        controller.state_changed.connect(self._sync_active_point)
        self.set_points(list(controller.points))
        self._update_controls("idle")

    def _selected_index(self) -> int:
        selected = self.table.selectionModel().selectedRows()
        return selected[0].row() if selected else -1

    def _record_point(self) -> None:
        default = f"示教点 {len(self._points) + 1:02d}"
        name, ok = QInputDialog.getText(self, "记录示教点", "示教点名称：", text=default)
        if ok:
            self.controller.record_point(name)
            self.table.scrollToBottom()
            self.table.selectRow(len(self._points) - 1)

    def _rename_point(self) -> None:
        index = self._selected_index()
        if index < 0 or index >= len(self._points):
            QMessageBox.information(self, "重命名示教点", "请先在列表中选择一个示教点。")
            return
        point = self._points[index]
        name, ok = QInputDialog.getText(self, "重命名示教点", "新的名称：", text=point["name"])
        if ok:
            self.controller.rename_point(point["id"], name)

    def _delete_point(self) -> None:
        index = self._selected_index()
        if index < 0 or index >= len(self._points):
            QMessageBox.information(self, "删除示教点", "请先在列表中选择一个示教点。")
            return
        point = self._points[index]
        answer = QMessageBox.question(
            self,
            "删除示教点",
            f"确定删除「{point['name']}」吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.controller.delete_point(point["id"])

    def _clear_points(self) -> None:
        if not self._points:
            return
        answer = QMessageBox.question(
            self,
            "清空示教点",
            f"确定清空全部 {len(self._points)} 个示教点吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.controller.clear_points()

    def _play(self) -> None:
        self.controller.start_playback()

    def _save_program(self) -> None:
        if not self._points:
            QMessageBox.information(self, "保存程序", "当前没有可保存的示教点。")
            return
        self.programs_dir.mkdir(parents=True, exist_ok=True)
        default_path = self.programs_dir / "demo_program.json"
        path, _ = QFileDialog.getSaveFileName(self, "保存示教程序", str(default_path), "JSON 程序 (*.json)")
        if not path:
            return
        try:
            self.controller.save_program(path)
        except OSError as exc:
            QMessageBox.critical(self, "保存失败", str(exc))

    def _load_program(self) -> None:
        self.programs_dir.mkdir(parents=True, exist_ok=True)
        path, _ = QFileDialog.getOpenFileName(self, "加载示教程序", str(self.programs_dir), "JSON 程序 (*.json)")
        if not path:
            return
        try:
            self.controller.load_program(path)
        except (OSError, ValueError, KeyError) as exc:
            QMessageBox.critical(self, "加载失败", f"程序文件格式无效：\n{exc}")

    def set_points(self, points: list[dict]) -> None:
        self._points = list(points)
        self.table.setRowCount(len(points))
        available_fonts = set(QFontDatabase.families())
        mono_family = next(
            (name for name in ("Menlo", "Cascadia Mono", "Consolas", "Courier New") if name in available_fonts),
            "Courier New",
        )
        mono = QFont(mono_family, 8)
        for row, point in enumerate(points):
            joints = point["joints"]
            snap = "  ".join(f"{axis} {joints[axis]:g}" for axis in JOINT_NAMES)
            values = (
                f"{row + 1:02d}",
                point["name"],
                snap,
                point.get("created_at", ""),
                point.get("status", "已示教"),
            )
            for col, text in enumerate(values):
                item = QTableWidgetItem(str(text))
                if col == 0:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    item.setForeground(QColor("#F59E0B"))
                    item.setFont(QFont("PingFang SC", 9, QFont.Weight.DemiBold))
                elif col == 2:
                    item.setFont(mono)
                    item.setForeground(QColor("#63747E"))
                elif col == 4:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    item.setForeground(QColor("#1F9E80"))
                else:
                    item.setForeground(QColor("#263640"))
                self.table.setItem(row, col, item)
            self.table.setRowHeight(row, 31)
        self.count_pill.setText(f"{len(points)} POINTS")
        self.progress.setRange(0, max(1, len(points)))
        self.progress.setValue(0)
        self._update_controls(self.controller.playback_state)

    def _playback_state_changed(self, state: str) -> None:
        self._update_controls(state)
        if state == "idle" and self.controller.playback_state == "idle":
            self.playback_label.setText("待机")
        elif state == "playing":
            self.playback_label.setText("播放中")
        elif state == "paused":
            self.playback_label.setText("已暂停")

    def _update_controls(self, state: str) -> None:
        has_points = bool(self._points)
        self.play_btn.setEnabled(has_points and state != "playing")
        self.pause_btn.setEnabled(state == "playing")
        self.stop_btn.setEnabled(state in {"playing", "paused"})
        self.play_btn.setText("继续播放" if state == "paused" else "▶  播放")
        self.record_btn.setEnabled(state != "playing")
        self.rename_btn.setEnabled(has_points)
        self.delete_btn.setEnabled(has_points)
        self.clear_btn.setEnabled(has_points)
        self.save_btn.setEnabled(has_points)

    def _progress_changed(self, current: int, total: int) -> None:
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(current)
        if total and current >= total:
            self.playback_label.setText("已完成")
        elif self.controller.playback_state == "paused":
            self.playback_label.setText("已暂停")
        elif self.controller.playback_state == "playing":
            self.playback_label.setText(f"{min(current + 1, total)}/{total}")

    def _sync_active_point(self, state: dict) -> None:
        active = state.get("active_point_id")
        if not active:
            return
        for row, point in enumerate(self._points):
            if point["id"] == active:
                if self.table.currentRow() != row:
                    self.table.selectRow(row)
                break
