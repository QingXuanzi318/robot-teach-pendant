"""J1-J6 joint controls."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QDoubleSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .mock_controller import JOINT_SPECS, MockController
from .widgets import Card, hline


class JointRow(QFrame):
    focused = Signal(str)

    def __init__(self, spec: dict, controller: MockController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.spec = spec
        self.controller = controller
        self.axis = spec["name"]
        self._syncing = False
        self.setObjectName("jointRow")
        self.setProperty("focused", False)
        self.setFixedHeight(50)

        root = QVBoxLayout(self)
        root.setContentsMargins(3, 2, 3, 2)
        root.setSpacing(2)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(6)
        self.axis_label = QLabel(f'{self.axis}  {spec["label"]}')
        self.axis_label.setObjectName("axisName")
        self.axis_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.axis_label.mousePressEvent = self._focus_from_label  # type: ignore[method-assign]
        top.addWidget(self.axis_label)
        top.addStretch(1)
        root.addLayout(top)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(0, 0, 0, 0)
        bottom.setSpacing(6)
        self.discrete = self.axis in {'J2', 'J5', 'J6'}
        if self.discrete:
            labels = ('下降', '上升') if self.axis == 'J2' else ('闭合', '张开')
            self.action_buttons = []
            for label, value in zip(labels, (spec['min'], spec['max'])):
                button = QPushButton(label)
                button.setObjectName('secondaryButton')
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.setToolTip(f'{self.axis} {label}')
                button.clicked.connect(lambda checked=False, target=value: self._send_endpoint(target))
                bottom.addWidget(button, 1)
                self.action_buttons.append(button)
            root.addLayout(bottom)
            return
        self.minus = QToolButton()
        self.minus.setText("−")
        self.minus.setObjectName("stepper")
        self.minus.setToolTip(f'{self.axis} 点动 -{spec["step"]:g}{spec["unit"]}')
        self.minus.setCursor(Qt.CursorShape.PointingHandCursor)
        bottom.addWidget(self.minus)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setObjectName("jointSlider")
        self.slider.setRange(int(spec["min"] * 10), int(spec["max"] * 10))
        self.slider.setSingleStep(int(spec["step"] * 10))
        self.slider.setPageStep(int(spec["step"] * 50))
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        bottom.addWidget(self.slider, 1)

        self.spin = QDoubleSpinBox()
        self.spin.setObjectName("jointSpin")
        self.spin.setRange(spec["min"], spec["max"])
        self.spin.setSingleStep(spec["step"])
        self.spin.setDecimals(1)
        self.spin.setSuffix(f' {spec["unit"]}')
        self.spin.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.spin.setKeyboardTracking(False)
        self.spin.setFixedWidth(91)
        bottom.addWidget(self.spin)

        self.plus = QToolButton()
        self.plus.setText("+")
        self.plus.setObjectName("stepper")
        self.plus.setToolTip(f'{self.axis} 点动 +{spec["step"]:g}{spec["unit"]}')
        self.plus.setCursor(Qt.CursorShape.PointingHandCursor)
        bottom.addWidget(self.plus)
        root.addLayout(bottom)

        self.slider.sliderPressed.connect(lambda: self._focus())
        self.slider.valueChanged.connect(self._slider_changed)
        self.spin.valueChanged.connect(self._spin_changed)
        self.minus.clicked.connect(lambda: self._nudge(-1))
        self.plus.clicked.connect(lambda: self._nudge(1))

    def _send_endpoint(self, value: float) -> None:
        self._focus()
        self.controller.set_joint(self.axis, value)

    def _focus_from_label(self, event) -> None:  # type: ignore[no-untyped-def]
        self._focus()
        event.accept()

    def _focus(self) -> None:
        self.controller.select_axis(self.axis)
        self.focused.emit(self.axis)

    def _slider_changed(self, value: int) -> None:
        if self._syncing:
            return
        self._focus()
        self.controller.set_joint(self.axis, value / 10.0)

    def _spin_changed(self, value: float) -> None:
        if self._syncing:
            return
        self._focus()
        self.controller.set_joint(self.axis, value)

    def _nudge(self, direction: int) -> None:
        self._focus()
        self.controller.nudge_joint(self.axis, direction)

    def set_focused(self, focused: bool) -> None:
        self.setProperty("focused", focused)
        self.style().unpolish(self)
        self.style().polish(self)

    def update_value(self, value: float) -> None:
        if self.discrete:
            return
        self._syncing = True
        self.slider.setValue(round(value * 10))
        # Preserve uncommitted keyboard text during periodic backend refresh.
        if not self.spin.hasFocus() and not self.spin.lineEdit().hasFocus():
            self.spin.setValue(value)
        self._syncing = False


class JointPanel(Card):
    axis_focused = Signal(str)

    def __init__(self, controller: MockController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.setObjectName("card")
        self.rows: dict[str, JointRow] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 13)
        root.setSpacing(0)

        header = QHBoxLayout()
        header.setSpacing(8)
        title = QLabel("六轴控制")
        title.setObjectName("cardTitle")
        header.addWidget(title)
        header.addStretch(1)
        root.addLayout(header)
        root.addSpacing(8)

        for spec in getattr(controller, "joint_specs", JOINT_SPECS):
            row = JointRow(spec, controller)
            row.focused.connect(self._row_focused)
            self.rows[spec["name"]] = row
            root.addWidget(row)
        root.addStretch(1)
        root.addSpacing(6)
        root.addWidget(hline())
        root.addSpacing(7)

        speed_row = QHBoxLayout()
        speed_row.setSpacing(8)
        speed_label = QLabel("速度倍率")
        speed_label.setObjectName("fieldLabel")
        speed_row.addWidget(speed_label)
        self.speed_slider = QSlider(Qt.Orientation.Horizontal)
        self.speed_slider.setObjectName("speedSlider")
        self.speed_slider.setRange(0 if getattr(controller, "backend_mode", False) else 5, 100)
        self.speed_slider.setCursor(Qt.CursorShape.PointingHandCursor)
        speed_row.addWidget(self.speed_slider, 1)
        self.speed_value = QLabel("55%")
        self.speed_value.setObjectName("speedValue")
        self.speed_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.speed_value.setFixedWidth(44)
        speed_row.addWidget(self.speed_value)
        root.addLayout(speed_row)
        root.addSpacing(8)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addStretch(1)
        self.home_btn = QPushButton("回零")
        self.home_btn.setObjectName("secondaryButton")
        self.home_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        actions.addWidget(self.home_btn)
        self.estop_btn = QPushButton("急停")
        self.estop_btn.setObjectName("dangerButton")
        self.estop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        actions.addWidget(self.estop_btn)
        root.addLayout(actions)

        self.speed_slider.valueChanged.connect(self._speed_changed)
        self.home_btn.clicked.connect(controller.home_all)
        self.estop_btn.clicked.connect(controller.emergency_stop)
        controller.state_changed.connect(self.update_state)
        controller.speed_changed.connect(self._sync_speed)
        self._sync_speed(controller.speed)
        self.update_state(controller.state_snapshot())

    def _row_focused(self, axis: str) -> None:
        self.set_focus(axis, emit=False)
        self.axis_focused.emit(axis)

    def _speed_changed(self, value: int) -> None:
        self.speed_value.setText(f"{value}%")
        self.controller.set_speed(value)

    def _sync_speed(self, value: float) -> None:
        if self.speed_slider.value() != value:
            self.speed_slider.blockSignals(True)
            self.speed_slider.setValue(round(value))
            self.speed_slider.blockSignals(False)
        self.speed_value.setText(f"{value}%")

    def update_state(self, state: dict) -> None:
        for axis, row in self.rows.items():
            row.update_value(float(state[axis]))

    def set_focus(self, axis: str, emit: bool = False) -> None:
        for name, row in self.rows.items():
            row.set_focused(name == axis)
        if emit:
            self.axis_focused.emit(axis)
