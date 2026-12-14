"""TCP pose display and backend-ready input area."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .mock_controller import MockController
from .widgets import Card, PillLabel


class TCPPanel(Card):
    apply_requested = Signal(dict)

    FIELDS = (
        ("X", "mm", 2),
        ("Y", "mm", 2),
        ("Z", "mm", 2),
        ("RX", "°", 2),
        ("RY", "°", 2),
        ("RZ", "°", 2),
    )

    def __init__(self, controller: MockController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self._syncing = False
        self.inputs: dict[str, QDoubleSpinBox] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 11, 16, 11)
        root.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(8)
        title = QLabel("双末端 TCP 位姿")
        title.setObjectName("cardTitleSmall")
        header.addWidget(title)
        hint = QLabel("左 / 右夹爪工具中心点")
        hint.setObjectName("cardSubtitle")
        header.addWidget(hint)
        header.addStretch(1)

        self.side_group = QButtonGroup(self)
        self.side_group.setExclusive(True)
        self.side_buttons: dict[str, QToolButton] = {}
        for side, label in (("left", "左爪 TCP"), ("right", "右爪 TCP")):
            button = QToolButton()
            button.setText(label)
            button.setObjectName("segmentButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda checked=False, value=side: controller.set_active_tcp_side(value))
            self.side_group.addButton(button)
            self.side_buttons[side] = button
            header.addWidget(button)
        self.side_buttons["left"].setChecked(True)
        header.addWidget(PillLabel("IK 接口待接入", "warning"))
        self.apply_btn = QPushButton("应用位姿")
        self.apply_btn.setObjectName("subtleButton")
        self.apply_btn.setToolTip("坐标运动需要后端提供逆运动学接口；模拟模式下仅提交请求。")
        self.apply_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        header.addWidget(self.apply_btn)
        root.addLayout(header)

        fields = QHBoxLayout()
        fields.setSpacing(10)
        for name, unit, decimals in self.FIELDS:
            box = QVBoxLayout()
            box.setSpacing(2)
            label = QLabel(name)
            label.setObjectName("tcpAxisLabel")
            box.addWidget(label)
            spin = QDoubleSpinBox()
            spin.setObjectName("tcpSpin")
            spin.setRange(-99999.0, 99999.0)
            spin.setDecimals(decimals)
            spin.setSingleStep(1.0 if unit == "mm" else 0.1)
            spin.setSuffix(f" {unit}")
            spin.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            spin.setKeyboardTracking(False)
            spin.setMinimumWidth(105)
            self.inputs[name] = spin
            box.addWidget(spin)
            fields.addLayout(box, 1)
        root.addLayout(fields)
        root.setStretch(1, 1)

        self.apply_btn.clicked.connect(self._emit_pose)
        controller.tcp_changed.connect(self.update_tcp)
        controller.state_changed.connect(self._sync_side)
        self.update_tcp(controller.tcp)

    def _emit_pose(self) -> None:
        self.apply_requested.emit({name: spin.value() for name, spin in self.inputs.items()})

    def _sync_side(self, state: dict) -> None:
        side = state.get("active_tcp_side", "left")
        button = self.side_buttons.get(side)
        if button and not button.isChecked():
            button.setChecked(True)

    def update_tcp(self, pose: dict[str, float]) -> None:
        self._syncing = True
        available = pose.get("available", True)
        self.apply_btn.setEnabled(available and not getattr(self.controller, "backend_mode", False))
        for name, spin in self.inputs.items():
            spin.setEnabled(available)
            if not available:
                spin.lineEdit().setText("N/A · 未配置")
                spin.setToolTip(str(pose.get("reason", "unavailable")))
                continue
            # Preserve a value being edited until the user leaves the field.
            if not spin.hasFocus():
                spin.setValue(float(pose.get(name, 0.0)))
        self._syncing = False
