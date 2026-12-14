"""Custom painted widgets used by the teach-pendant interface."""

from __future__ import annotations

import math
from typing import Iterable

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


ORANGE = QColor("#F59E0B")
ORANGE_BRIGHT = QColor("#FFB020")
ORANGE_DARK = QColor("#D97706")
GREEN = QColor("#25C29A")
BLUE = QColor("#3A8DDE")
RED = QColor("#E15B64")


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None, object_name: str = "card") -> None:
        super().__init__(parent)
        self.setObjectName(object_name)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)


class PillLabel(QLabel):
    def __init__(self, text: str, tone: str = "neutral", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setProperty("tone", tone)
        self.setObjectName("pill")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)

    def set_tone(self, tone: str) -> None:
        self.setProperty("tone", tone)
        self.style().unpolish(self)
        self.style().polish(self)


class Dot(QWidget):
    def __init__(self, color: str = "#25C29A", size: int = 8, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor(color)
        self.setFixedSize(size, size)

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self._color.lighter(145))
        p.drawEllipse(self.rect())
        p.setBrush(self._color)
        p.drawEllipse(self.rect().adjusted(1, 1, -1, -1))


class BrandMark(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(42, 42)

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0, QColor("#FFB020"))
        grad.setColorAt(1, QColor("#E77A00"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(grad)
        p.drawRoundedRect(rect, 12, 12)

        pen = QPen(QColor("#12202A"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        # Minimal robot glyph: base, lift, beam and two end effectors.
        p.drawLine(QPointF(21, 32), QPointF(21, 14))
        p.drawLine(QPointF(12, 16), QPointF(30, 16))
        p.drawLine(QPointF(12, 16), QPointF(9, 23))
        p.drawLine(QPointF(30, 16), QPointF(33, 23))
        p.drawLine(QPointF(9, 23), QPointF(8, 28))
        p.drawLine(QPointF(33, 23), QPointF(34, 28))
        p.setBrush(QColor("#12202A"))
        p.drawEllipse(QPointF(21, 11), 3.2, 3.2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(15, 33), QPointF(27, 33))


class NavButton(QAbstractButton):
    """Compact icon-and-label navigation control with custom line icons."""

    def __init__(self, label: str, kind: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.label = label
        self.kind = kind
        self._active = False
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(label)
        self.setFixedSize(58, 60)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_active(self, active: bool) -> None:
        self._active = active
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(58, 60)

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(3, 2, self.width() - 6, self.height() - 4)
        if self._active:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(245, 158, 11, 34))
            p.drawRoundedRect(rect, 11, 11)
            p.setPen(QPen(ORANGE, 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(3, 17), QPointF(3, 43))

        color = ORANGE_BRIGHT if self._active else QColor("#8FA1AE")
        if self.underMouse() and not self._active:
            color = QColor("#D8E1E7")
        pen = QPen(color, 1.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)

        cx, cy = self.width() / 2, 21
        if self.kind == "overview":
            for dx, dy in ((-5, -5), (5, -5), (-5, 5), (5, 5)):
                p.drawRoundedRect(QRectF(cx + dx - 3, cy + dy - 3, 6, 6), 1.2, 1.2)
        elif self.kind == "manual":
            p.drawEllipse(QPointF(cx, cy - 6), 2.7, 2.7)
            p.drawLine(QPointF(cx, cy - 3), QPointF(cx, cy + 2))
            p.drawLine(QPointF(cx - 7, cy - 2), QPointF(cx + 7, cy - 2))
            p.drawLine(QPointF(cx - 6, cy + 8), QPointF(cx + 6, cy + 8))
            p.drawLine(QPointF(cx - 3, cy + 5), QPointF(cx - 6, cy + 8))
            p.drawLine(QPointF(cx + 3, cy + 5), QPointF(cx + 6, cy + 8))
        elif self.kind == "teach":
            for i, width in enumerate((3, 7, 5)):
                y = cy - 6 + i * 6
                p.drawEllipse(QPointF(cx - 8, y), 1.2, 1.2)
                p.drawLine(QPointF(cx - 4, y), QPointF(cx - 4 + width, y))
        elif self.kind == "program":
            p.drawPolygon(QPolygonF([QPointF(cx - 4, cy - 8), QPointF(cx + 7, cy), QPointF(cx - 4, cy + 8)]))
        elif self.kind == "settings":
            p.drawEllipse(QPointF(cx, cy), 3, 3)
            p.drawEllipse(QPointF(cx, cy), 8, 8)
            for angle in range(0, 360, 45):
                a = math.radians(angle)
                p.drawLine(
                    QPointF(cx + 8 * math.cos(a), cy + 8 * math.sin(a)),
                    QPointF(cx + 10.5 * math.cos(a), cy + 10.5 * math.sin(a)),
                )

        p.setPen(QColor("#F8FAFB") if self._active else QColor("#91A2AF"))
        p.setFont(QFont("PingFang SC", 8))
        p.drawText(QRectF(0, 39, self.width(), 15), Qt.AlignmentFlag.AlignCenter, self.label)


class RobotView(QWidget):
    """A lightweight, animated schematic preview of the composite robot.

    This is intentionally not a 3D-engine or kinematics implementation.  It is
    a UI preview that consumes the same joint state as the future backend.
    """

    joint_selected = Signal(str)

    AXIS_INDEX = {"J1": "1", "J2": "2", "J3": "3", "J4": "4", "J5": "5", "J6": "6"}

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("robotView")
        self.setMinimumSize(520, 310)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.joints = {"J1": 0.0, "J2": 170.0, "J3": 0.0, "J4": 0.0, "J5": 35.0, "J6": 35.0}
        self.selected_axis = "J1"
        self.view_mode = "透视"
        self.zoom = 1.0
        self._hit_areas: list[tuple[QRectF, str]] = []
        self._pulse = 0.0
        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(50)
        self._pulse_timer.timeout.connect(self._animate)
        self._pulse_timer.start()

    def set_joints(self, joints: dict[str, float]) -> None:
        self.joints = dict(joints)
        self.update()

    def set_selected_axis(self, axis: str) -> None:
        self.selected_axis = axis
        self.update()

    def set_view_mode(self, mode: str) -> None:
        self.view_mode = mode
        self.update()

    def set_zoom(self, zoom: float) -> None:
        self.zoom = max(0.78, min(1.26, zoom))
        self.update()

    def _animate(self) -> None:
        self._pulse = (self._pulse + 0.045) % (math.pi * 2)
        if self.selected_axis:
            self.update()

    def mousePressEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        pos = event.position()
        for rect, axis in reversed(self._hit_areas):
            if rect.adjusted(-4, -4, 4, 4).contains(pos):
                self.set_selected_axis(axis)
                self.joint_selected.emit(axis)
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        over = any(rect.adjusted(-4, -4, 4, 4).contains(event.position()) for rect, _ in self._hit_areas)
        self.setCursor(Qt.CursorShape.PointingHandCursor if over else Qt.CursorShape.CrossCursor)
        super().mouseMoveEvent(event)

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        self._hit_areas.clear()

        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), 0, 0)
        p.setClipPath(clip)

        bg = QLinearGradient(0, 0, 0, self.height())
        bg.setColorAt(0, QColor("#172A35"))
        bg.setColorAt(0.55, QColor("#0E202A"))
        bg.setColorAt(1, QColor("#09151D"))
        p.fillRect(self.rect(), bg)

        # Soft orange light source and vignette-like corners.
        glow = QRadialGradient(self.width() * 0.72, self.height() * 0.32, self.width() * 0.55)
        glow.setColorAt(0, QColor(245, 158, 11, 25))
        glow.setColorAt(1, QColor(245, 158, 11, 0))
        p.fillRect(self.rect(), glow)

        self._draw_floor(p)
        self._draw_targets(p)
        self._draw_robot(p)
        self._draw_hud(p)

    def _draw_floor(self, p: QPainter) -> None:
        w, h = self.width(), self.height()
        horizon = h * 0.51
        floor_top = h * 0.58

        floor = QPainterPath()
        floor.moveTo(w * 0.1, h)
        floor.lineTo(w * 0.9, h)
        floor.lineTo(w * 0.62, floor_top)
        floor.lineTo(w * 0.38, floor_top)
        floor.closeSubpath()
        floor_grad = QLinearGradient(0, floor_top, 0, h)
        floor_grad.setColorAt(0, QColor("#10242D"))
        floor_grad.setColorAt(1, QColor("#0A171E"))
        p.fillPath(floor, floor_grad)

        p.save()
        p.setClipPath(floor)
        p.setPen(QPen(QColor(77, 105, 118, 45), 1))
        vanish = QPointF(w * 0.5, horizon)
        for i in range(-12, 13):
            x = w * 0.5 + i * w * 0.045
            p.drawLine(vanish, QPointF(x * 1.2 - w * 0.1, h))
        for ratio in (0.60, 0.645, 0.70, 0.765, 0.84, 0.93):
            y = h * ratio
            inset = w * (ratio - 0.54) * 0.42
            p.drawLine(QPointF(w * 0.5 - inset, y), QPointF(w * 0.5 + inset, y))
        p.restore()

        # Safety work-zone ellipse.
        p.setPen(QPen(QColor(245, 158, 11, 55), 1.2, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(w * 0.19, h * 0.76, w * 0.62, h * 0.16))
        p.setPen(QPen(QColor(245, 158, 11, 38), 1))
        p.drawEllipse(QRectF(w * 0.23, h * 0.785, w * 0.54, h * 0.11))

    def _draw_targets(self, p: QPainter) -> None:
        w, h = self.width(), self.height()
        # Left feed tray.
        p.save()
        p.translate(w * 0.17, h * 0.83)
        p.rotate(-2)
        p.setPen(QPen(QColor("#314852"), 1))
        p.setBrush(QColor("#142832"))
        p.drawRoundedRect(QRectF(-70, -12, 140, 34), 8, 8)
        p.setPen(QPen(QColor("#F59E0B"), 2))
        p.drawLine(QPointF(-57, -8), QPointF(-26, -8))
        p.setPen(QPen(QColor("#6C818C"), 0.8))
        for x in range(-52, 55, 26):
            p.drawLine(QPointF(x, -6), QPointF(x - 8, 13))
        p.restore()

        # Right placement tray and material blocks.
        p.save()
        p.translate(w * 0.80, h * 0.80)
        p.setPen(QPen(QColor("#314852"), 1))
        p.setBrush(QColor("#142832"))
        p.drawRoundedRect(QRectF(-80, -14, 160, 38), 8, 8)
        p.setPen(QPen(QColor("#F59E0B"), 1.5))
        p.drawLine(QPointF(49, -10), QPointF(70, -10))
        for i, (x, y, color) in enumerate(((-44, -20, "#445D68"), (-17, -20, "#F1A62B"), (11, -20, "#445D68"), (39, -20, "#445D68"))):
            p.setPen(QPen(QColor("#78909C"), 0.8))
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(x, y, 21, 22), 2, 2)
            p.setPen(QPen(QColor(255, 255, 255, 30), 1))
            p.drawLine(QPointF(x + 4, y + 5), QPointF(x + 17, y + 5))
        p.restore()

    def _draw_robot(self, p: QPainter) -> None:
        """Draw the corrected composite mechanism.

        Topology: large central turntable -> electric pushrod -> rigid aluminium
        crossbeam -> independent left/right small turntables -> two-finger grippers.
        There are no articulated arm links.
        """
        w, h = self.width(), self.height()
        scale = min(w / 930.0, h / 470.0) * 1.03 * self.zoom
        if self.view_mode == "正视":
            x_shift, y_shift = 0, h * 0.02
        elif self.view_mode == "侧视":
            x_shift, y_shift = -w * 0.045, h * 0.012
        else:
            x_shift, y_shift = w * 0.005, 0

        p.save()
        p.translate(w * 0.50 + x_shift, h * 0.86 + y_shift)
        p.scale(scale, scale)

        angle = math.radians(self.joints["J1"])
        radius = 350.0
        lift = 66.0 + self.joints["J2"] * 0.52
        top_y = -lift

        # The aluminium crossbeam is rigidly fixed to the pushrod and remains
        # horizontal in every J1 pose. Rotation is represented by perspective
        # foreshortening, never by tilting either side.
        span_factor = 0.42 + 0.58 * abs(math.cos(angle))
        if self.view_mode == "正视":
            span_factor = 1.0
        elif self.view_mode == "侧视":
            span_factor = max(0.48, span_factor)
        left_end = QPointF(-radius * span_factor * 0.98, top_y)
        right_end = QPointF(radius * span_factor * 0.98, top_y)

        # Ground shadow, fixed base and large rotary turntable.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 105))
        p.drawEllipse(QRectF(-125, -1, 250, 42))

        base_grad = QLinearGradient(-112, -24, 112, 18)
        base_grad.setColorAt(0, QColor("#263C47"))
        base_grad.setColorAt(0.48, QColor("#728892"))
        base_grad.setColorAt(1, QColor("#1B2D37"))
        p.setBrush(base_grad)
        p.setPen(QPen(QColor("#607985"), 1.2))
        p.drawRoundedRect(QRectF(-116, -18, 232, 31), 13, 13)

        for index, (width, y) in enumerate(((174, -20), (150, -31), (126, -42))):
            disc_grad = QLinearGradient(-width / 2, y - 10, width / 2, y + 10)
            disc_grad.setColorAt(0, QColor("#2C4653"))
            disc_grad.setColorAt(0.52, QColor("#93A7B0"))
            disc_grad.setColorAt(1, QColor("#233B46"))
            p.setBrush(disc_grad)
            p.setPen(QPen(QColor("#A3B3BA"), 0.9))
            p.drawEllipse(QRectF(-width / 2, y - 9, width, 18))
            p.setPen(QPen(QColor("#102029"), 1.0))
            p.drawEllipse(QRectF(-width / 2 + 15, y - 6, width - 30, 12))

        # Rotation direction indicator for J1.
        p.setPen(QPen(QColor(245, 158, 11, 170), 2.0, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(-104, -38, 208, 48), 195 * 16, 145 * 16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(ORANGE)
        p.drawPolygon(QPolygonF([QPointF(102, -18), QPointF(111, -20), QPointF(106, -11)]))

        # Central electric pushrod / lift column.
        column_rect = QRectF(-27, top_y + 18, 54, max(22, -top_y - 10))
        col_grad = QLinearGradient(column_rect.left(), 0, column_rect.right(), 0)
        col_grad.setColorAt(0, QColor("#233A45"))
        col_grad.setColorAt(0.30, QColor("#94A7B0"))
        col_grad.setColorAt(0.55, QColor("#667D88"))
        col_grad.setColorAt(1, QColor("#182C36"))
        p.setBrush(col_grad)
        p.setPen(QPen(QColor("#81959F"), 1.0))
        p.drawRoundedRect(column_rect, 8, 8)
        p.setPen(QPen(QColor(255, 255, 255, 34), 2))
        p.drawLine(QPointF(-11, top_y + 37), QPointF(-11, -32))
        p.setPen(QPen(QColor("#5B7480"), 1.2))
        p.drawLine(QPointF(17, top_y + 42), QPointF(17, -25))

        # Motor housing beside the pushrod.
        p.setBrush(QColor("#213944"))
        p.setPen(QPen(QColor("#708995"), 1.0))
        p.drawRoundedRect(QRectF(35, top_y + 90, 35, max(74, -top_y - 44)), 7, 7)
        for y in range(int(top_y + 108), -18, 20):
            p.setPen(QPen(QColor(127, 153, 164, 80), 1))
            p.drawLine(QPointF(39, y), QPointF(66, y))

        # Lift arrow beside the pushrod.
        p.setPen(QPen(QColor(245, 158, 11, 180), 1.5))
        p.drawLine(QPointF(-46, -48), QPointF(-46, top_y + 56))
        p.setBrush(ORANGE)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([QPointF(-46, top_y + 45), QPointF(-52, top_y + 59), QPointF(-40, top_y + 59)]))

        # Rigid aluminium extrusion crossbeam.
        p.setPen(QPen(QColor("#081218"), 24, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(left_end, right_end)
        p.setPen(QPen(QColor("#AEBEC5"), 18, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(left_end, right_end)
        p.setPen(QPen(QColor("#D5DFE3"), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(left_end + QPointF(0, -4), right_end + QPointF(0, -4))
        p.setPen(QPen(QColor("#314852"), 5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(left_end + QPointF(0, 6), right_end + QPointF(0, 6))

        # Dark rail slots.
        dx = right_end.x() - left_end.x()
        dy = right_end.y() - left_end.y()
        length = max(1.0, math.hypot(dx, dy))
        ux, uy = dx / length, dy / length
        nx, ny = -uy, ux
        slot_pen = QPen(QColor(29, 47, 57, 150), 1)
        p.setPen(slot_pen)
        for distance in range(58, int(length) - 40, 34):
            center = QPointF(left_end.x() + ux * distance, left_end.y() + uy * distance)
            p.drawLine(
                QPointF(center.x() - nx * 6, center.y() - ny * 6),
                QPointF(center.x() + nx * 6, center.y() + ny * 6),
            )

        # Centre clamp connecting beam and pushrod.
        p.setBrush(QColor("#526C78"))
        p.setPen(QPen(QColor("#CBD6DB"), 1.2))
        p.drawRoundedRect(QRectF(-45, top_y - 19, 90, 32), 7, 7)
        p.setPen(QPen(QColor("#F59E0B"), 2.2))
        p.drawLine(QPointF(-28, top_y + 8), QPointF(28, top_y + 8))

        # Both end effectors are mounted on the same rigid horizontal beam and
        # therefore rise/fall together; draw left first, then right.
        self._draw_end_effector(p, -1, left_end)
        self._draw_end_effector(p, 1, right_end)

        # Shared-axis badges.
        self._draw_axis_badge(p, QPointF(0, -8), "J1", "1")
        self._draw_axis_badge(p, QPointF(44, top_y + 72), "J2", "2")

        p.restore()

    def _draw_end_effector(self, p: QPainter, side: int, beam_point: QPointF) -> None:
        axis_rot = "J3" if side == -1 else "J4"
        axis_grip = "J5" if side == -1 else "J6"
        grip = self.joints[axis_grip]
        yaw = self.joints[axis_rot]
        selected_rot = self.selected_axis == axis_rot
        selected_grip = self.selected_axis == axis_grip

        # Hanging small rotary table under the aluminium beam.
        p.save()
        p.translate(beam_point)
        p.setPen(QPen(QColor("#0B171D"), 1.0))
        p.setBrush(QColor("#E1E8EB"))
        p.drawRoundedRect(QRectF(-30, 8, 60, 20), 5, 5)
        p.setBrush(QColor("#9DABB2"))
        p.drawEllipse(QRectF(-27, 23, 54, 15))
        p.setBrush(QColor("#526B77"))
        p.setPen(QPen(QColor("#ABBAC1"), 0.9))
        p.drawEllipse(QRectF(-25, 28, 50, 14))

        # Yaw marker makes J3/J4 visible in the front preview.
        marker_angle = math.radians(yaw)
        p.setPen(QPen(QColor("#FFB020") if selected_rot else QColor("#E8A21A"), 2.0))
        p.drawLine(QPointF(0, 35), QPointF(21 * math.cos(marker_angle), 35 + 7 * math.sin(marker_angle)))
        p.setBrush(QColor("#152A34"))
        p.setPen(QPen(QColor("#8398A2"), 0.8))
        p.drawEllipse(QRectF(-7, 30, 14, 10))

        # Actual small turntable rotating body and vertical gripper mount.
        p.setBrush(QColor("#43606C"))
        p.setPen(QPen(QColor("#9FB0B8"), 0.9))
        p.drawRoundedRect(QRectF(-22, 43, 44, 22), 5, 5)
        p.setBrush(QColor("#1D333E"))
        p.drawRoundedRect(QRectF(-16, 64, 32, 16), 4, 4)

        if selected_rot:
            pulse = 0.55 + 0.35 * math.sin(self._pulse)
            p.setPen(QPen(QColor(255, 176, 32, int(190 * pulse)), 4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(-31, 20, 62, 26))

        opening = 5.0 + grip * 0.14
        jaw_color = QColor("#FFB020") if selected_grip else QColor("#C2CFD5")
        p.setPen(QPen(QColor("#0A161C"), 5.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        left_jaw = QPolygonF(
            [
                QPointF(-opening, 78),
                QPointF(-opening, 91),
                QPointF(-opening + 7, 96),
                QPointF(-opening + 12, 96),
            ]
        )
        right_jaw = QPolygonF(
            [
                QPointF(opening, 78),
                QPointF(opening, 91),
                QPointF(opening - 7, 96),
                QPointF(opening - 12, 96),
            ]
        )
        p.drawPolyline(left_jaw)
        p.drawPolyline(right_jaw)
        p.setPen(QPen(jaw_color, 2.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPolyline(left_jaw)
        p.drawPolyline(right_jaw)
        p.setPen(QPen(jaw_color, 1.1))
        p.drawLine(QPointF(-13, 83), QPointF(13, 83))

        self._draw_axis_badge(p, QPointF(-32, 31), axis_rot, self.AXIS_INDEX[axis_rot])
        self._draw_axis_badge(p, QPointF(31, 89), axis_grip, self.AXIS_INDEX[axis_grip])
        p.restore()

    def _draw_link(self, p: QPainter, start: QPointF, end: QPointF, width_a: float, width_b: float, selected: bool) -> None:
        dx, dy = end.x() - start.x(), end.y() - start.y()
        length = max(1.0, math.hypot(dx, dy))
        nx, ny = -dy / length, dx / length
        poly = QPolygonF(
            [
                QPointF(start.x() + nx * width_a / 2, start.y() + ny * width_a / 2),
                QPointF(end.x() + nx * width_b / 2, end.y() + ny * width_b / 2),
                QPointF(end.x() - nx * width_b / 2, end.y() - ny * width_b / 2),
                QPointF(start.x() - nx * width_a / 2, start.y() - ny * width_a / 2),
            ]
        )
        p.setPen(QPen(QColor("#0A161C"), 1.2))
        p.setBrush(QColor("#3B5561") if not selected else QColor("#70552B"))
        p.drawPolygon(poly)
        p.setPen(QPen(QColor(188, 204, 212, 150) if not selected else QColor(255, 176, 32, 220), 1))
        p.drawLine(start, end)
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.drawLine(
            QPointF(start.x() + nx * width_a * 0.22, start.y() + ny * width_a * 0.22),
            QPointF(end.x() + nx * width_b * 0.22, end.y() + ny * width_b * 0.22),
        )

    def _draw_joint(self, p: QPainter, center: QPointF, selected: bool = False, small: bool = False) -> None:
        radius = 8.2 if small else 10.5
        if selected:
            pulse = 0.55 + 0.35 * math.sin(self._pulse)
            p.setPen(QPen(QColor(255, 176, 32, int(150 * pulse)), 5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(center, radius + 5, radius + 5)
        p.setPen(QPen(QColor("#101D24"), 2))
        p.setBrush(QColor("#F59E0B") if selected else QColor("#617A86"))
        p.drawEllipse(center, radius, radius)
        p.setPen(QPen(QColor(255, 255, 255, 90), 1))
        p.drawEllipse(center, radius * 0.45, radius * 0.45)

    def _draw_axis_badge(self, p: QPainter, center: QPointF, axis: str, index: str) -> None:
        rect = QRectF(center.x() - 9, center.y() - 9, 18, 18)
        selected = self.selected_axis == axis
        p.setPen(QPen(ORANGE if selected else QColor("#4F6874"), 1))
        p.setBrush(QColor(245, 158, 11) if selected else QColor(9, 24, 31, 220))
        p.drawEllipse(rect)
        p.setPen(QColor("#13212A") if selected else QColor("#C7D4DA"))
        p.setFont(QFont("PingFang SC", 7, QFont.Weight.DemiBold))
        p.drawText(rect, Qt.AlignmentFlag.AlignCenter, index)

    def _draw_hud(self, p: QPainter) -> None:
        w, h = self.width(), self.height()
        p.save()
        # View label.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(6, 17, 23, 185))
        p.drawRoundedRect(QRectF(18, 16, 151, 28), 8, 8)
        p.setBrush(GREEN)
        p.drawEllipse(QPointF(31, 30), 3.2, 3.2)
        p.setPen(QColor("#DDE7EC"))
        p.setFont(QFont("PingFang SC", 8, QFont.Weight.DemiBold))
        p.drawText(QRectF(40, 20, 120, 20), Qt.AlignmentFlag.AlignVCenter, "SIMULATION LIVE")

        # Selected axis annotation.
        axis_rect = QRectF(w - 145, 16, 127, 28)
        p.setPen(QPen(QColor(255, 255, 255, 20), 1))
        p.setBrush(QColor(6, 17, 23, 185))
        p.drawRoundedRect(axis_rect, 8, 8)
        p.setPen(ORANGE_BRIGHT)
        p.setFont(QFont("PingFang SC", 8, QFont.Weight.DemiBold))
        p.drawText(axis_rect.adjusted(12, 0, -8, 0), Qt.AlignmentFlag.AlignVCenter, f"FOCUS  {self.selected_axis}")

        # Subtle corner ticks.
        p.setPen(QPen(QColor(173, 195, 205, 60), 1))
        margin = 17
        length = 9
        for x, sx in ((margin, 1), (w - margin, -1)):
            for y, sy in ((margin, 1), (h - margin, -1)):
                p.drawLine(QPointF(x, y), QPointF(x + sx * length, y))
                p.drawLine(QPointF(x, y), QPointF(x, y + sy * length))

        # Axis triad.
        ox, oy = 31, h - 29
        p.setPen(QPen(QColor("#E15B64"), 1.7))
        p.drawLine(QPointF(ox, oy), QPointF(ox + 25, oy + 7))
        p.setPen(QPen(QColor("#25C29A"), 1.7))
        p.drawLine(QPointF(ox, oy), QPointF(ox, oy - 25))
        p.setPen(QPen(QColor("#3A8DDE"), 1.7))
        p.drawLine(QPointF(ox, oy), QPointF(ox - 18, oy + 12))
        p.setFont(QFont("PingFang SC", 7, QFont.Weight.DemiBold))
        p.setPen(QColor("#E15B64"))
        p.drawText(QRectF(ox + 25, oy - 1, 12, 14), "X")
        p.setPen(QColor("#25C29A"))
        p.drawText(QRectF(ox - 2, oy - 41, 12, 14), "Z")
        p.setPen(QColor("#3A8DDE"))
        p.drawText(QRectF(ox - 30, oy + 13, 12, 14), "Y")

        # Hint.
        hint = "铝型材横梁保持水平 · 左右夹爪同步升降 · 点击轴号定位"
        p.setFont(QFont("PingFang SC", 8))
        fm = QFontMetrics(p.font())
        tw = fm.horizontalAdvance(hint) + 28
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(6, 17, 23, 150))
        p.drawRoundedRect(QRectF((w - tw) / 2, h - 39, tw, 24), 7, 7)
        p.setPen(QColor("#A6B7C0"))
        p.drawText(QRectF((w - tw) / 2, h - 39, tw, 24), Qt.AlignmentFlag.AlignCenter, hint)
        p.restore()


class Toast(QLabel):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("toast")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setVisible(False)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, text: str, tone: str = "info", duration_ms: int = 2600) -> None:
        self.setText(text)
        self.setProperty("tone", tone)
        self.style().unpolish(self)
        self.style().polish(self)
        self.adjustSize()
        self.resize(max(220, self.width() + 44), max(38, self.height() + 14))
        self._reposition()
        self.raise_()
        self.setVisible(True)
        self._timer.start(duration_ms)

    def _reposition(self) -> None:
        if self.parentWidget():
            parent = self.parentWidget()
            self.move((parent.width() - self.width()) // 2, parent.height() - self.height() - 22)

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self._reposition()
        super().resizeEvent(event)


def hline() -> QFrame:
    line = QFrame()
    line.setObjectName("hline")
    line.setFrameShape(QFrame.Shape.HLine)
    line.setFrameShadow(QFrame.Shadow.Plain)
    line.setFixedHeight(1)
    return line


def clear_layout(layout) -> None:  # type: ignore[no-untyped-def]
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().deleteLater()
        elif item.layout():
            clear_layout(item.layout())
