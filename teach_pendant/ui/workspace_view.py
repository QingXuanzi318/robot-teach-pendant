"""Top-down 400 x 700 mm material-transfer workspace view."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from .mock_controller import WORKSPACE_SPEC, MockController
from .widgets import ORANGE, PillLabel


class WorkspaceMap(QWidget):
    """Scaled top view of the dual-gripper pick-and-place workspace."""

    def __init__(self, controller: MockController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.joints = dict(controller.joints)
        self.materials = list(controller.materials)
        self.active_material_id = ""
        self.active_material_ids: list[str] = []
        self.setMinimumSize(520, 300)
        self.setMouseTracking(True)

    def update_state(self, state: dict) -> None:
        self.joints = {f"J{i}": float(state[f"J{i}"]) for i in range(1, 7)}
        self.active_material_id = str(state.get("active_material_id", ""))
        self.active_material_ids = list(state.get("active_material_ids", []))
        self.update()

    def set_materials(self, materials: list[dict]) -> None:
        self.materials = list(materials)
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        bg = QLinearGradient(0, 0, 0, self.height())
        bg.setColorAt(0, QColor("#172A35"))
        bg.setColorAt(0.58, QColor("#0E202A"))
        bg.setColorAt(1, QColor("#09151D"))
        p.fillRect(self.rect(), bg)
        glow = QRadialGradient(self.width() * 0.52, self.height() * 0.46, self.width() * 0.52)
        glow.setColorAt(0, QColor(245, 158, 11, 19))
        glow.setColorAt(1, QColor(245, 158, 11, 0))
        p.fillRect(self.rect(), glow)

        available_w = self.width() - 110
        available_h = self.height() - 62
        map_w = min(available_w, available_h * 1.75)
        map_h = map_w / 1.75
        rect = QRectF((self.width() - map_w) / 2, 28, map_w, map_h)
        self._draw_plane(p, rect)
        self._draw_beam(p, rect)
        self._draw_materials(p, rect)
        self._draw_hud(p, rect)

    def _to_screen(self, rect: QRectF, x: float, y: float) -> QPointF:
        sx = rect.center().x() + (x / WORKSPACE_SPEC["length_x_mm"]) * rect.width()
        sy = rect.center().y() + (y / WORKSPACE_SPEC["width_y_mm"]) * rect.height()
        return QPointF(sx, sy)

    def _scale(self, rect: QRectF, value_mm: float) -> float:
        return value_mm / WORKSPACE_SPEC["length_x_mm"] * rect.width()

    def _draw_plane(self, p: QPainter, rect: QRectF) -> None:
        p.setPen(QPen(QColor(132, 156, 168, 180), 1.2))
        p.setBrush(QColor(20, 42, 52, 190))
        p.drawRoundedRect(rect, 9, 9)

        p.save()
        clip = QPainterPath()
        clip.addRoundedRect(rect, 9, 9)
        p.setClipPath(clip)
        p.setPen(QPen(QColor(116, 143, 155, 34), 1))
        for value in range(-350, 351, 50):
            x = self._to_screen(rect, value, 0).x()
            p.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
        for value in range(-200, 201, 50):
            y = self._to_screen(rect, 0, value).y()
            p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
        p.setPen(QPen(QColor(245, 158, 11, 60), 1, Qt.PenStyle.DashLine))
        p.drawLine(self._to_screen(rect, 0, -200), self._to_screen(rect, 0, 200))
        p.restore()

        # Central large turntable footprint.
        center = self._to_screen(rect, 0, 0)
        base_radius = self._scale(rect, 54.0)
        p.setPen(QPen(QColor("#7F949E"), 1.2))
        p.setBrush(QColor(43, 66, 77, 215))
        p.drawEllipse(center, base_radius, base_radius)
        p.setPen(QPen(QColor(245, 158, 11, 170), 1.5, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(center, base_radius * 0.70, base_radius * 0.70)
        p.setPen(QPen(QColor("#EAB24D"), 1.2))
        p.drawLine(QPointF(center.x() - 15, center.y()), QPointF(center.x() + 15, center.y()))
        p.drawLine(QPointF(center.x(), center.y() - 15), QPointF(center.x(), center.y() + 15))

        # Dimension lines.
        p.setPen(QPen(QColor(165, 185, 195, 130), 1))
        top_y = rect.top() - 8
        p.drawLine(QPointF(rect.left(), top_y), QPointF(rect.right(), top_y))
        p.drawLine(QPointF(rect.left(), top_y - 4), QPointF(rect.left(), rect.top()))
        p.drawLine(QPointF(rect.right(), top_y - 4), QPointF(rect.right(), rect.top()))
        p.setFont(QFont("PingFang SC", 8))
        p.setPen(QColor("#9EB0B9"))
        p.drawText(QRectF(rect.center().x() - 55, top_y - 18, 110, 16), Qt.AlignmentFlag.AlignCenter, "700 mm")

        left_x = rect.left() - 11
        p.setPen(QPen(QColor(165, 185, 195, 130), 1))
        p.drawLine(QPointF(left_x, rect.top()), QPointF(left_x, rect.bottom()))
        p.save()
        p.translate(left_x - 8, rect.center().y())
        p.rotate(-90)
        p.drawText(QRectF(-32, -8, 64, 16), Qt.AlignmentFlag.AlignCenter, "400 mm")
        p.restore()

        # Pick and place row labels.
        p.setFont(QFont("PingFang SC", 9, QFont.Weight.DemiBold))
        p.setPen(QColor("#F0A51B"))
        p.drawText(QRectF(rect.left() + 1, rect.top() - 24, 100, 18), Qt.AlignmentFlag.AlignLeft, "A · 左侧取料")
        p.setPen(QColor("#49C8A7"))
        p.drawText(QRectF(rect.right() - 101, rect.top() - 24, 100, 18), Qt.AlignmentFlag.AlignRight, "B · 右侧放料")

    def _draw_beam(self, p: QPainter, rect: QRectF) -> None:
        angle = math.radians(self.joints["J1"])
        radius = WORKSPACE_SPEC["beam_radius_mm"]
        left = self._to_screen(rect, -radius * math.cos(angle), -radius * math.sin(angle))
        right = self._to_screen(rect, radius * math.cos(angle), radius * math.sin(angle))

        p.setPen(QPen(QColor(245, 158, 11, 48), 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(left, right)
        p.setPen(QPen(QColor("#B6C3C9"), 3.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(left, right)
        p.setPen(QPen(QColor("#506974"), 1.0, Qt.PenStyle.DashLine))
        p.drawLine(left, right)

        center = self._to_screen(rect, 0, 0)
        p.setPen(QPen(QColor(245, 158, 11, 120), 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        arc_radius = 44
        p.drawArc(QRectF(center.x() - arc_radius, center.y() - arc_radius, arc_radius * 2, arc_radius * 2), 40 * 16, 230 * 16)

        for side, point, axis in ((-1, left, "J3"), (1, right, "J4")):
            active = bool(self.active_material_ids) and (
                (side == -1 and self.joints["J5"] <= 52.0)
                or (side == 1 and self.joints["J6"] <= 52.0)
            )
            p.setPen(QPen(QColor("#FFB020") if active else QColor("#5E7782"), 2))
            p.setBrush(QColor(20, 38, 48, 230))
            p.drawEllipse(point, 12, 12)
            p.setPen(QPen(QColor("#FFB020") if active else QColor("#BFCED4"), 1.6))
            p.drawLine(QPointF(point.x() - 8, point.y()), QPointF(point.x() - 8, point.y() + 8))
            p.drawLine(QPointF(point.x() + 8, point.y()), QPointF(point.x() + 8, point.y() + 8))
            p.setFont(QFont("PingFang SC", 7, QFont.Weight.DemiBold))
            p.setPen(QColor("#F4F8FA"))
            p.drawText(QRectF(point.x() - 18, point.y() - 25, 36, 14), Qt.AlignmentFlag.AlignCenter, axis)

    def _draw_materials(self, p: QPainter, rect: QRectF) -> None:
        radius = self._scale(rect, WORKSPACE_SPEC["cylinder_diameter_mm"] / 2)
        for material in self.materials:
            index = int(material["index"])
            pick = material["pick"]
            place = material["place"]
            pick_point = self._to_screen(rect, float(pick["x"]), float(pick["y"]))
            place_point = self._to_screen(rect, float(place["x"]), float(place["y"]))
            state = material.get("state", "pending")
            active = material["id"] in self.active_material_ids

            # Faint transfer relationship: right target is axisymmetric across the longitudinal centerline.
            p.setPen(QPen(QColor(151, 171, 181, 38), 1, Qt.PenStyle.DotLine))
            p.drawLine(pick_point, place_point)

            # Left source cylinder remains visible until pick completes.
            if state == "pending":
                self._draw_cylinder(p, pick_point, radius, QColor("#EAA21B"), active)
            else:
                p.setPen(QPen(QColor(120, 142, 152, 70), 1, Qt.PenStyle.DashLine))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(pick_point, radius, radius)

            # Right target/placed cylinder.
            if state == "placed":
                self._draw_cylinder(p, place_point, radius, QColor("#28B78F"), active)
            else:
                p.setPen(QPen(QColor(94, 121, 133, 155), 1.1, Qt.PenStyle.DashLine))
                p.setBrush(QColor(29, 51, 61, 110))
                p.drawEllipse(place_point, radius, radius)
                p.setPen(QPen(QColor(148, 169, 178, 75), 1))
                p.drawLine(QPointF(place_point.x() - 5, place_point.y()), QPointF(place_point.x() + 5, place_point.y()))
                p.drawLine(QPointF(place_point.x(), place_point.y() - 5), QPointF(place_point.x(), place_point.y() + 5))

            p.setFont(QFont("PingFang SC", 7, QFont.Weight.DemiBold))
            p.setPen(QColor("#DCE7EB") if state != "placed" else QColor("#8DE0C9"))
            pick_label_y = (
                pick_point.y() + radius + 2
                if pick_point.y() <= rect.center().y()
                else pick_point.y() - radius - 16
            )
            p.drawText(QRectF(pick_point.x() - 18, pick_label_y, 36, 14), Qt.AlignmentFlag.AlignCenter, f"A{index + 1}")
            p.setPen(QColor("#8DE0C9") if state == "placed" else QColor("#91A5AF"))
            place_label_y = (
                place_point.y() + radius + 2
                if place_point.y() <= rect.center().y()
                else place_point.y() - radius - 16
            )
            p.drawText(QRectF(place_point.x() - 18, place_label_y, 36, 14), Qt.AlignmentFlag.AlignCenter, f"B{index + 1}")

            if state == "carrying":
                p.setPen(QPen(QColor("#FFB020"), 1.5))
                p.setBrush(QColor(245, 158, 11, 220))
                p.drawEllipse(pick_point, radius * 0.55, radius * 0.55)

    def _draw_cylinder(self, p: QPainter, point: QPointF, radius: float, color: QColor, active: bool) -> None:
        if active:
            glow = QRadialGradient(point, radius * 2.2)
            glow.setColorAt(0, QColor(255, 176, 32, 75))
            glow.setColorAt(1, QColor(255, 176, 32, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow)
            p.drawEllipse(point, radius * 2.2, radius * 2.2)
        p.setPen(QPen(color.lighter(150), 1.2))
        p.setBrush(color)
        p.drawEllipse(point, radius, radius)
        p.setPen(QPen(QColor(255, 255, 255, 100), 1.0))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(point.x() - radius * 0.2, point.y() - radius * 0.2), radius * 0.52, radius * 0.52)

    def _draw_hud(self, p: QPainter, rect: QRectF) -> None:
        # Legend.
        box = QRectF(rect.right() + 18, rect.top() + 1, 84, 86)
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        p.setBrush(QColor(7, 19, 26, 170))
        p.drawRoundedRect(box, 8, 8)
        p.setFont(QFont("PingFang SC", 7))
        entries = (
            (QColor("#EAA21B"), "待取物料"),
            (QColor("#28B78F"), "已放物料"),
            (QColor("#617E8B"), "目标空位"),
        )
        for index, (color, label) in enumerate(entries):
            y = box.top() + 17 + index * 23
            p.setPen(QPen(color, 1))
            p.setBrush(color)
            p.drawEllipse(QPointF(box.left() + 13, y), 4, 4)
            p.setPen(QColor("#B9C8CF"))
            p.drawText(QRectF(box.left() + 23, y - 7, 57, 14), Qt.AlignmentFlag.AlignVCenter, label)


class WorkspacePanel(QWidget):
    back_to_3d_requested = Signal()

    def __init__(self, controller: MockController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.map = WorkspaceMap(controller)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self.map, 1)

        footer = QFrame()
        footer.setObjectName("workspaceFooter")
        footer.setFixedHeight(88)
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(14, 6, 14, 7)
        footer_layout.setSpacing(5)

        self.step_labels: list[QLabel] = []
        step_row = QHBoxLayout()
        step_row.setSpacing(5)
        step_row.setContentsMargins(0, 0, 0, 0)
        for index, text in enumerate(("复位", "夹 A1–A2", "放 B1–B2", "夹 A3–A4", "放 B3–B4", "夹 A5", "放 B5")):
            label = QLabel(f"{index + 1}  {text}")
            label.setObjectName("taskStep")
            label.setProperty("state", "idle")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            step_row.addWidget(label, 1)
            self.step_labels.append(label)
        self.back3d_btn = QPushButton("← 返回 3D")
        self.back3d_btn.setObjectName("workspaceBackButton")
        self.back3d_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back3d_btn.setToolTip("返回 MuJoCo 3D 机构视图")
        step_row.addSpacing(4)
        step_row.addWidget(self.back3d_btn)
        footer_layout.addLayout(step_row)

        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(10)
        footer_layout.addLayout(bottom_row)
        self.status_label = QLabel("待搬运 5 件 · 左取右放")
        self.status_label.setObjectName("workspaceStatus")
        bottom_row.addWidget(self.status_label)
        bottom_row.addWidget(PillLabel("Ø50×H80 · PITCH 100 mm", "neutral"))
        bottom_row.addStretch(1)

        self.progress = QProgressBar()
        self.progress.setObjectName("taskProgress")
        self.progress.setRange(0, 5)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedSize(112, 6)
        bottom_row.addWidget(self.progress)
        self.progress_label = QLabel("0 / 5")
        self.progress_label.setObjectName("workspaceProgressText")
        self.progress_label.setFixedWidth(38)
        self.progress_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        bottom_row.addWidget(self.progress_label)

        self.reset_btn = QPushButton("复位物料")
        self.reset_btn.setObjectName("workspaceGhostButton")
        self.reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        bottom_row.addWidget(self.reset_btn)
        self.start_btn = QPushButton("▶  开始 5 件搬运")
        self.start_btn.setObjectName("workspaceButton")
        self.start_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        bottom_row.addWidget(self.start_btn)
        root.addWidget(footer)

        self.start_btn.clicked.connect(lambda: controller.start_material_task())
        self.reset_btn.clicked.connect(lambda: controller.reset_material_task())
        self.back3d_btn.clicked.connect(self.back_to_3d_requested.emit)
        controller.state_changed.connect(self.map.update_state)
        controller.materials_changed.connect(self._materials_changed)
        controller.material_task_state_changed.connect(self._task_state_changed)
        controller.material_task_progress_changed.connect(self._progress_changed)
        controller.material_task_step_changed.connect(self._step_changed)
        self.map.update_state(controller.state_snapshot())
        self._materials_changed(list(controller.materials))
        self._step_changed(0, "复位")

    def _materials_changed(self, materials: list[dict]) -> None:
        self.map.set_materials(materials)
        completed = sum(1 for material in materials if material["state"] == "placed")
        self.progress.setRange(0, len(materials))
        self.progress.setValue(completed)
        self.progress_label.setText(f"{completed} / {len(materials)}")
        pending = sum(1 for material in materials if material["state"] == "pending")
        if self.controller.material_task_state != "running":
            self.status_label.setText(f"待搬运 {pending} 件 · 左取右放 · 轴对称")

    def _task_state_changed(self, state: str, active_material_ids: list) -> None:
        if state == "running":
            active_names = [
                f"A{int(material['index']) + 1}"
                for material in self.controller.materials
                if material["id"] in active_material_ids
            ]
            name = "+".join(active_names) if active_names else "--"
            self.status_label.setText(f"自动搬运中 · 当前组 {name}")
            self.start_btn.setText("搬运进行中…")
            self.start_btn.setEnabled(False)
            self.reset_btn.setEnabled(True)
        else:
            completed = sum(1 for material in self.controller.materials if material["state"] == "placed")
            if completed == len(self.controller.materials):
                self.status_label.setText("5 件物料搬运完成 · 对称放料到位")
                self.start_btn.setText("再次搬运")
            else:
                pending = sum(1 for material in self.controller.materials if material["state"] == "pending")
                self.status_label.setText(f"待搬运 {pending} 件 · 左取右放 · 轴对称")
                self.start_btn.setText("▶  开始 5 件搬运")
            self.start_btn.setEnabled(True)
            self.reset_btn.setEnabled(True)

    def _progress_changed(self, completed: int, total: int) -> None:
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(completed)
        self.progress_label.setText(f"{completed} / {total}")

    def _step_changed(self, index: int, text: str) -> None:
        for position, label in enumerate(self.step_labels):
            state = "done" if position < index else ("active" if position == index else "idle")
            label.setProperty("state", state)
            label.style().unpolish(label)
            label.style().polish(label)
