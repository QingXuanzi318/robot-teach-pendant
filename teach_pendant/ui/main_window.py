"""Main window for the teach-pendant UI prototype."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QCloseEvent, QDesktopServices, QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .connection_dialog import BluetoothDialog
from .joint_panel import JointPanel
from .mock_controller import MockController
from .tcp_panel import TCPPanel
from .teach_panel import TeachPanel
from .widgets import BrandMark, Card, Dot, NavButton, PillLabel, RobotView, Toast
from .workspace_view import WorkspacePanel


APP_STYLE = r"""
* {
    font-family: "PingFang SC";
    outline: none;
}
QMainWindow, QWidget#appRoot {
    background: #EDF2F5;
    color: #1B2B35;
}
QMenuBar {
    background: #101C24;
    color: #AEBEC7;
    padding: 2px 8px;
    border: none;
    font-size: 12px;
}
QMenuBar::item { padding: 5px 10px; border-radius: 5px; background: transparent; }
QMenuBar::item:selected { background: #243640; color: #FFFFFF; }
QMenu {
    background: #FFFFFF;
    color: #21323C;
    border: 1px solid #D8E1E6;
    border-radius: 8px;
    padding: 6px;
}
QMenu::item { padding: 7px 28px 7px 22px; border-radius: 5px; }
QMenu::item:selected { background: #FFF3D8; color: #A65E00; }
QMenu::separator { height: 1px; background: #E7EDF1; margin: 5px 8px; }

QFrame#topBar {
    background: #10202A;
    border: none;
}
QLabel#appTitle {
    color: #F7FAFB;
    font-size: 18px;
    font-weight: 700;
}
QLabel#appSubtitle {
    color: #7F96A4;
    font-size: 11px;
}
QLabel#headerEyebrow {
    color: #91A5B1;
    font-size: 11px;
    font-weight: 500;
}
QLabel#timeLabel {
    color: #CFDDE4;
    font-family: "Menlo";
    font-size: 11px;
}
QFrame#topDivider { background: #263C48; min-width: 1px; max-width: 1px; }
QFrame#modeSwitch {
    background: #192D37;
    border: 1px solid #304854;
    border-radius: 9px;
}
QToolButton#modeSwitchButton {
    min-height: 28px;
    padding: 0 13px;
    border: none;
    border-radius: 7px;
    background: transparent;
    color: #A8BAC3;
    font-size: 10px;
    font-weight: 700;
}
QToolButton#modeSwitchButton:hover { background: #243B47; color: #FFFFFF; }
QToolButton#modeSwitchButton:checked { background: #F59E0B; color: #17262E; }
QToolButton#connectionButton {
    min-height: 28px;
    padding: 0 11px;
    border: 1px solid #365360;
    border-radius: 7px;
    background: #172C36;
    color: #D7E4E9;
    font-size: 10px;
    font-weight: 700;
}
QToolButton#connectionButton:hover { background: #213E4B; border-color: #52717E; color: #FFFFFF; }
QLineEdit, QComboBox, QSpinBox {
    min-height: 30px;
    border: 1px solid #D8E2E7;
    border-radius: 7px;
    background: #FFFFFF;
    color: #263943;
    padding: 0 8px;
    font-size: 11px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus { border-color: #E59A17; }
QFrame#sideBar {
    background: #14242E;
    border: none;
}
QFrame#sideBottom {
    background: #102029;
    border: none;
    border-top: 1px solid #21343E;
}
QLabel#sideMode {
    color: #748B98;
    font-size: 9px;
}
QWidget#workspace { background: #EDF2F5; }

QFrame#card {
    background: #FFFFFF;
    border: 1px solid #DCE5EA;
    border-radius: 13px;
}
QFrame#viewHeader {
    background: #FFFFFF;
    border: none;
    border-bottom: 1px solid #E8EDF1;
    border-top-left-radius: 13px;
    border-top-right-radius: 13px;
}
QFrame#viewControls {
    background: #F8FAFB;
    border: none;
    border-bottom: 1px solid #E5EBEF;
}
QLabel#controlLabel {
    color: #8A9AA3;
    font-size: 9px;
    font-weight: 700;
}
QToolButton#viewTabButton {
    min-height: 30px;
    min-width: 68px;
    padding: 0 13px;
    border: 1px solid #DCE5EA;
    border-radius: 8px;
    background: #F4F7F9;
    color: #6C7F89;
    font-size: 11px;
    font-weight: 700;
}
QToolButton#viewTabButton:hover { background: #FFFFFF; color: #263C47; border-color: #BFCED5; }
QToolButton#viewTabButton:checked {
    background: #172A34;
    color: #FFFFFF;
    border-color: #172A34;
}
QToolButton#svgButton {
    min-height: 27px;
    padding: 0 11px;
    border: 1px solid #E9C888;
    border-radius: 7px;
    background: #FFF7E7;
    color: #A55E00;
    font-size: 10px;
    font-weight: 700;
}
QToolButton#svgButton:hover { background: #FFF0D4; border-color: #E0AE4E; color: #7E4700; }
QLabel#cardTitle {
    color: #172832;
    font-size: 16px;
    font-weight: 700;
}
QLabel#cardTitleSmall {
    color: #172832;
    font-size: 13px;
    font-weight: 700;
}
QLabel#cardSubtitle {
    color: #82919A;
    font-size: 10px;
}
QLabel#viewTitle {
    color: #172832;
    font-size: 14px;
    font-weight: 700;
}
QLabel#viewSubtitle {
    color: #82919A;
    font-size: 10px;
}
QFrame#hline { background: #E8EEF2; border: none; }

QLabel#pill {
    min-height: 22px;
    padding: 1px 9px;
    border-radius: 11px;
    font-size: 10px;
    font-weight: 700;
}
QLabel#pill[tone="neutral"] { background: #F1F5F7; color: #6E7F89; border: 1px solid #E1E8EC; }
QLabel#pill[tone="accent"] { background: #FFF3DB; color: #B36500; border: 1px solid #F7D99E; }
QLabel#pill[tone="success"] { background: #E8F8F2; color: #168167; border: 1px solid #BFEBDD; }
QLabel#pill[tone="warning"] { background: #FFF5E7; color: #B76B00; border: 1px solid #F5D59D; }
QLabel#pill[tone="danger"] { background: #FCECEE; color: #B8434D; border: 1px solid #F2C8CD; }
QLabel#pill[tone="blue"] { background: #EAF3FD; color: #2A6DA9; border: 1px solid #C8DFF2; }

QPushButton {
    min-height: 30px;
    padding: 0 13px;
    border-radius: 7px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#primaryButton {
    background: #F59E0B;
    color: #18242B;
    border: 1px solid #E68B00;
}
QPushButton#primaryButton:hover { background: #FFAD24; }
QPushButton#primaryButton:pressed { background: #DA8200; }
QPushButton#playButton {
    background: #182B36;
    color: #F6FAFB;
    border: 1px solid #263E4A;
}
QPushButton#playButton:hover { background: #243D4A; }
QPushButton#playButton:pressed { background: #0F2029; }
QPushButton#secondaryButton {
    background: #F8FAFB;
    color: #40535D;
    border: 1px solid #D7E1E6;
}
QPushButton#secondaryButton:hover { background: #FFFFFF; border-color: #B8C8D1; color: #172A34; }
QPushButton#secondaryButton:pressed { background: #EDF3F6; }
QPushButton#subtleButton {
    background: transparent;
    color: #5C707B;
    border: 1px solid #D7E1E6;
}
QPushButton#subtleButton:hover { background: #F4F8FA; color: #223842; }
QPushButton#dangerButton {
    background: #FFF1F2;
    color: #B8434D;
    border: 1px solid #EFC5CA;
}
QPushButton#dangerButton:hover { background: #E15B64; color: white; border-color: #D64B55; }
QPushButton#tableDangerButton {
    background: #FFF7F8;
    color: #AB4F58;
    border: 1px solid #EEDBDD;
}
QPushButton#tableDangerButton:hover { background: #FCECEE; border-color: #E4BEC2; }
QPushButton:disabled {
    background: #F3F6F8;
    color: #AAB7BE;
    border-color: #E7ECEF;
}

QToolButton#segmentButton {
    min-height: 27px;
    min-width: 46px;
    padding: 0 9px;
    border: 1px solid #DCE5EA;
    border-radius: 7px;
    background: #F8FAFB;
    color: #667A85;
    font-size: 10px;
    font-weight: 600;
}
QToolButton#segmentButton:hover { background: #FFFFFF; color: #344952; }
QToolButton#segmentButton:checked {
    background: #FFF2D8;
    color: #A75F00;
    border-color: #F1CD89;
}
QToolButton#miniIcon {
    min-width: 27px;
    max-width: 27px;
    min-height: 27px;
    max-height: 27px;
    border: 1px solid #DCE5EA;
    border-radius: 6px;
    background: #F8FAFB;
    color: #536872;
    font-size: 14px;
    font-weight: 600;
}
QToolButton#miniIcon:hover { background: #FFFFFF; border-color: #BFCED5; }

QLabel#fieldLabel { color: #526872; font-size: 11px; font-weight: 600; }
QLabel#axisName { color: #22343E; font-size: 11px; font-weight: 700; }
QFrame#jointRow {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
}
QFrame#jointRow:hover { background: #F9FBFC; }
QFrame#jointRow[focused="true"] {
    background: #FFF9EE;
    border: 1px solid #F3D49A;
}
QToolButton#stepper {
    min-width: 26px;
    max-width: 26px;
    min-height: 25px;
    max-height: 25px;
    border: 1px solid #D9E3E8;
    border-radius: 6px;
    background: #F8FAFB;
    color: #40555F;
    font-size: 15px;
    font-weight: 500;
}
QToolButton#stepper:hover { background: #FFF2D8; color: #AF6400; border-color: #EECC8A; }
QToolButton#stepper:pressed { background: #F3C973; color: #26323A; }

QSlider#jointSlider::groove:horizontal, QSlider#speedSlider::groove:horizontal {
    height: 4px;
    background: #E6EDF0;
    border-radius: 2px;
}
QSlider#jointSlider::sub-page:horizontal,
QSlider#speedSlider::sub-page:horizontal {
    background: #F59E0B;
    border-radius: 2px;
}
QSlider#jointSlider::handle:horizontal,
QSlider#speedSlider::handle:horizontal {
    background: #FFFFFF;
    border: 2px solid #E99308;
    width: 12px;
    height: 12px;
    margin: -5px 0;
    border-radius: 7px;
}
QSlider#jointSlider::handle:horizontal:hover,
QSlider#speedSlider::handle:horizontal:hover { background: #FFF4DE; }
QSlider#speedSlider::groove:horizontal { height: 5px; background: #E4EBEF; }
QSlider#speedSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #25C29A, stop:1 #F59E0B);
}
QDoubleSpinBox#jointSpin, QDoubleSpinBox#tcpSpin {
    min-height: 24px;
    border: 1px solid #D9E3E8;
    border-radius: 6px;
    background: #FBFCFD;
    color: #263A44;
    padding: 0 5px;
    font-family: "Menlo";
    font-size: 9px;
    font-weight: 600;
}
QDoubleSpinBox#jointSpin:focus, QDoubleSpinBox#tcpSpin:focus {
    border-color: #E99A19;
    background: #FFFFFF;
}
QDoubleSpinBox#jointSpin::up-button, QDoubleSpinBox#jointSpin::down-button,
QDoubleSpinBox#tcpSpin::up-button, QDoubleSpinBox#tcpSpin::down-button { width: 0; border: none; }
QLabel#speedValue {
    color: #A75F00;
    font-family: "Menlo";
    font-size: 11px;
    font-weight: 700;
}

QFrame#workspaceFooter {
    background: #0B1820;
    border: none;
    border-top: 1px solid #263D48;
    border-bottom-left-radius: 13px;
    border-bottom-right-radius: 13px;
}
QLabel#workspaceStatus {
    color: #D7E2E7;
    font-size: 11px;
    font-weight: 600;
}
QLabel#workspaceStep {
    color: #FFB020;
    font-size: 11px;
    font-weight: 700;
}
QLabel#workspaceProgressText {
    color: #F0A51B;
    font-family: "Menlo";
    font-size: 10px;
    font-weight: 700;
}
QProgressBar#taskProgress {
    background: #223640;
    border: none;
    border-radius: 3px;
}
QProgressBar#taskProgress::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #F59E0B, stop:1 #25C29A);
    border-radius: 3px;
}
QPushButton#workspaceButton {
    min-height: 29px;
    padding: 0 14px;
    background: #F59E0B;
    color: #17262E;
    border: 1px solid #E68B00;
    border-radius: 7px;
    font-size: 10px;
    font-weight: 700;
}
QPushButton#workspaceButton:hover { background: #FFAD24; }
QPushButton#workspaceButton:disabled { background: #5B4C2D; color: #BDAE90; border-color: #6A5934; }
QPushButton#workspaceGhostButton {
    min-height: 29px;
    padding: 0 12px;
    background: transparent;
    color: #AFC0C8;
    border: 1px solid #38505C;
    border-radius: 7px;
    font-size: 10px;
    font-weight: 600;
}
QPushButton#workspaceGhostButton:hover { background: #152A34; color: #FFFFFF; border-color: #58717D; }

QLabel#tcpAxisLabel {
    color: #F0A51B;
    font-family: "Menlo";
    font-size: 9px;
    font-weight: 700;
    padding-left: 3px;
}
QFrame#teachToolbar {
    background: #F6F8FA;
    border: 1px solid #E4EBEF;
    border-radius: 9px;
}
QFrame#toolbarSeparator { background: #D7E1E6; border: none; }
QPushButton#workspaceBackButton {
    min-height: 21px;
    max-height: 21px;
    padding: 0 9px;
    border: 1px solid #38525E;
    border-radius: 5px;
    background: #16303A;
    color: #CFDDE3;
    font-size: 8px;
    font-weight: 700;
}
QPushButton#workspaceBackButton:hover { background: #F59E0B; color: #17262E; border-color: #F59E0B; }
QPushButton#workspaceBackButton:pressed { background: #D78200; }
QTableWidget#teachTable QScrollBar:horizontal { height: 0px; background: transparent; }
QTableWidget#teachTable QScrollBar::handle:horizontal { background: transparent; }

QTableWidget#teachTable {
    background: #FFFFFF;
    alternate-background-color: #F8FAFB;
    border: 1px solid #E2E9ED;
    border-radius: 8px;
    color: #334852;
    font-size: 11px;
    selection-background-color: #FFF1D5;
    selection-color: #263740;
}
QTableWidget#teachTable::item {
    border: none;
    border-bottom: 1px solid #EDF2F4;
    padding: 0 7px;
}
QTableWidget#teachTable::item:selected {
    background: #FFF2D8;
    color: #263740;
}
QHeaderView::section {
    background: #F5F8FA;
    color: #7A8C96;
    border: none;
    border-bottom: 1px solid #DFE7EB;
    padding: 0 7px;
    min-height: 28px;
    font-size: 10px;
    font-weight: 700;
}
QProgressBar#teachProgress {
    background: #E8EEF1;
    border: none;
    border-radius: 3px;
}
QProgressBar#teachProgress::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #F59E0B, stop:1 #F8C35B);
    border-radius: 3px;
}
QLabel#playbackLabel { color: #778A94; font-size: 9px; font-weight: 600; }
QLabel#toast {
    background: #172832;
    color: #F7FAFB;
    border: 1px solid #304754;
    border-radius: 10px;
    padding: 6px 16px;
    font-size: 11px;
    font-weight: 600;
}
QLabel#toast[tone="success"] { background: #123D35; border-color: #2E7666; color: #DDFBF3; }
QLabel#toast[tone="warning"] { background: #493315; border-color: #976B2D; color: #FFEBC7; }
QLabel#toast[tone="danger"] { background: #4B2024; border-color: #9A4951; color: #FFE1E4; }
QToolTip {
    background: #182A34;
    color: #EFF6F8;
    border: 1px solid #354C58;
    padding: 5px 7px;
    border-radius: 5px;
    font-size: 10px;
}
QMessageBox, QInputDialog, QFileDialog { background: #F3F6F8; color: #23343E; }
QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: #CCD8DE; min-height: 24px; border-radius: 4px; }
QScrollBar::handle:vertical:hover { background: #AEBDC5; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""


class MainWindow(QMainWindow):
    def __init__(self, mock_controller: MockController | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = mock_controller or MockController(self)
        self.project_root = Path(__file__).resolve().parents[2]
        self.programs_dir = self.project_root / "teach_pendant" / "programs"
        self._toast = Toast(self)
        self._nav_buttons: dict[str, NavButton] = {}
        self._run_mode = "manual"
        self._build_ui()
        self._build_menu()
        self._bind_controller()
        if getattr(self.controller, "backend_mode", False):
            self.teach_panel.data_source.setText("待接入后端")
            self.teach_panel.setEnabled(False)
            self.teach_panel.setToolTip("待接入后端：Phase 3 示教及轨迹")
            self.workspace_panel.start_btn.setEnabled(False)
            self.workspace_panel.start_btn.setText("待接入后端")
            self.workspace_panel.reset_btn.setEnabled(False)
            self.workspace_panel.status_label.setText("DEMO_ONLY 静态地图 · 自动搬运待接入后端")
            self.tcp_panel.apply_btn.setEnabled(False)
        self._install_shortcuts()

        self.setWindowTitle("示教再现机器人 · 上位机示教器")
        self.resize(1510, 940)
        self.setMinimumSize(1240, 840)
        self.setStyleSheet(APP_STYLE)
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._update_clock)
        self._clock_timer.start(1000)
        self._update_clock()

    # ------------------------------------------------------------------- UI
    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("appRoot")
        self.setCentralWidget(root)
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        root_layout.addWidget(self._build_top_bar())

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_sidebar())

        workspace = QWidget()
        workspace.setObjectName("workspace")
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(18, 15, 18, 16)
        workspace_layout.setSpacing(13)

        top_row = QHBoxLayout()
        top_row.setSpacing(14)

        left_column = QVBoxLayout()
        left_column.setSpacing(13)
        left_column.addWidget(self._build_view_card(), 1)
        self.tcp_panel = TCPPanel(self.controller)
        self.tcp_panel.setFixedHeight(116)
        left_column.addWidget(self.tcp_panel)
        top_row.addLayout(left_column, 1)

        self.joint_panel = JointPanel(self.controller)
        self.joint_panel.setMinimumWidth(430)
        self.joint_panel.setMaximumWidth(470)
        top_row.addWidget(self.joint_panel, 0)
        workspace_layout.addLayout(top_row, 1)

        self.teach_panel = TeachPanel(self.controller, self.programs_dir)
        self.teach_panel.setFixedHeight(274)
        workspace_layout.addWidget(self.teach_panel, 0)
        body.addWidget(workspace, 1)
        root_layout.addLayout(body, 1)

        self.tcp_panel.apply_requested.connect(self._on_apply_pose)
        self.robot_view.joint_selected.connect(self._focus_joint)
        self.joint_panel.axis_focused.connect(self._focus_joint)
        self._set_run_mode("manual", show_toast=False)

    def _build_top_bar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("topBar")
        bar.setFixedHeight(68)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(22, 9, 22, 9)
        layout.setSpacing(12)

        layout.addWidget(BrandMark())
        title_box = QVBoxLayout()
        title_box.setSpacing(0)
        title = QLabel("示教再现机器人")
        title.setObjectName("appTitle")
        subtitle = QLabel("MuJoCo 上位机")
        subtitle.setObjectName("appSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        layout.addLayout(title_box)
        layout.addStretch(1)

        switch = QFrame()
        switch.setObjectName("modeSwitch")
        switch_layout = QHBoxLayout(switch)
        switch_layout.setContentsMargins(2, 2, 2, 2)
        switch_layout.setSpacing(2)
        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.mode_buttons: dict[str, QToolButton] = {}
        for key, label in (("manual", "手动运行"), ("program", "程序自动")):
            button = QToolButton()
            button.setText(label)
            button.setObjectName("modeSwitchButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda checked=False, mode=key: self._set_run_mode(mode))
            self.mode_group.addButton(button)
            self.mode_buttons[key] = button
            switch_layout.addWidget(button)
        layout.addWidget(switch)
        layout.addWidget(PillLabel("MuJoCo", "blue"))

        source = QWidget()
        source_layout = QHBoxLayout(source)
        source_layout.setContentsMargins(6, 0, 2, 0)
        source_layout.setSpacing(6)
        source_layout.addWidget(Dot("#25C29A", 8))
        initial_source = (
            getattr(self.controller, "source_name", "MuJoCo · 内嵌3D仿真")
            if getattr(self.controller, "backend_mode", False)
            else "模拟器在线"
        )
        self.source_label = source_label = QLabel(initial_source)
        source_label.setObjectName("timeLabel")
        source_layout.addWidget(source_label)
        layout.addWidget(source)

        self.bluetooth_btn = QToolButton()
        self.bluetooth_btn.setText("有线 / 蓝牙连接")
        self.bluetooth_btn.setObjectName("connectionButton")
        self.bluetooth_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bluetooth_btn.setToolTip("选择 USB-TTL 有线串口或经典蓝牙")
        self.bluetooth_btn.clicked.connect(self._show_bluetooth_dialog)
        layout.addWidget(self.bluetooth_btn)

        self.time_label = QLabel("")
        self.time_label.setObjectName("timeLabel")
        self.time_label.setMinimumWidth(94)
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(self.time_label)
        return bar

    def _build_sidebar(self) -> QWidget:
        side = QFrame()
        side.setObjectName("sideBar")
        side.setFixedWidth(78)
        layout = QVBoxLayout(side)
        layout.setContentsMargins(10, 14, 10, 12)
        layout.setSpacing(4)
        items = (
            ("overview", "总览", "overview"),
            ("manual", "手动", "manual"),
            ("program", "程序", "program"),
            ("settings", "设置", "settings"),
        )
        for key, label, kind in items:
            btn = NavButton(label, kind)
            btn.clicked.connect(lambda checked=False, name=key: self._nav_clicked(name))
            layout.addWidget(btn)
            self._nav_buttons[key] = btn
        self._nav_buttons["overview"].set_active(True)
        layout.addStretch(1)

        status = QFrame()
        status.setObjectName("sideBottom")
        status_layout = QVBoxLayout(status)
        status_layout.setContentsMargins(0, 9, 0, 0)
        status_layout.setSpacing(3)
        dot_row = QHBoxLayout()
        dot_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dot_row.setSpacing(5)
        dot_row.addWidget(Dot("#25C29A", 7))
        mode = QLabel("MOCK")
        mode.setObjectName("sideMode")
        dot_row.addWidget(mode)
        status_layout.addLayout(dot_row)
        layout.addWidget(status)
        return side

    def _is_embedded_mujoco(self) -> bool:
        return hasattr(self.controller, "render_mapping_path")

    def _build_view_card(self) -> QWidget:
        card = Card()
        card.setMinimumHeight(350)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("viewHeader")
        header.setFixedHeight(50)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 6, 13, 6)
        header_layout.setSpacing(9)
        self.view_title = QLabel("3D 视图")
        self.view_title.setObjectName("viewTitle")
        header_layout.addWidget(self.view_title)
        header_layout.addStretch(1)

        self.view_info_pill = PillLabel("3D", "blue")
        header_layout.addWidget(self.view_info_pill)

        self.view_page_group = QButtonGroup(self)
        self.view_page_group.setExclusive(True)
        self.view_page_buttons: list[QToolButton] = []
        for index, label in enumerate(("3D 视图", "作业地图")):
            button = QToolButton()
            button.setText(label)
            button.setObjectName("viewTabButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setChecked(index == 0)
            button.clicked.connect(lambda checked=False, page=index: self._set_view_page(page))
            self.view_page_group.addButton(button)
            self.view_page_buttons.append(button)
            header_layout.addWidget(button)
        layout.addWidget(header)

        self.view_controls = QFrame()
        self.view_controls.setObjectName("viewControls")
        self.view_controls.setFixedHeight(37)
        controls_layout = QHBoxLayout(self.view_controls)
        controls_layout.setContentsMargins(14, 5, 12, 5)
        controls_layout.setSpacing(6)

        self.camera_group = QButtonGroup(self)
        self.camera_group.setExclusive(True)
        for mode in ("透视", "正视", "侧视"):
            button = QToolButton()
            button.setText(mode)
            button.setObjectName("segmentButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setChecked(mode == "透视")
            button.clicked.connect(lambda checked=False, m=mode: self._set_camera(m))
            self.camera_group.addButton(button)
            controls_layout.addWidget(button)

        zoom_out = QToolButton()
        zoom_out.setText("−")
        zoom_out.setObjectName("miniIcon")
        zoom_out.setToolTip("缩小")
        zoom_out.setCursor(Qt.CursorShape.PointingHandCursor)
        zoom_out.clicked.connect(lambda: self._zoom(-0.08))
        controls_layout.addSpacing(2)
        controls_layout.addWidget(zoom_out)
        zoom_in = QToolButton()
        zoom_in.setText("+")
        zoom_in.setObjectName("miniIcon")
        zoom_in.setToolTip("放大")
        zoom_in.setCursor(Qt.CursorShape.PointingHandCursor)
        zoom_in.clicked.connect(lambda: self._zoom(0.08))
        controls_layout.addWidget(zoom_in)
        controls_layout.addStretch(1)

        self.svg_btn = QToolButton()
        self.svg_btn.setText("↗  2D SVG 动画")
        self.svg_btn.setObjectName("svgButton")
        self.svg_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.svg_btn.setToolTip("在浏览器中播放独立的 2D SVG 矢量动画")
        self.svg_btn.clicked.connect(self._open_svg_animation)
        controls_layout.addWidget(self.svg_btn)
        layout.addWidget(self.view_controls)

        self.view_stack = QStackedWidget()
        if hasattr(self.controller, "render_mapping_path"):
            from teach_pendant.integration.mujoco_view import MuJoCoView
            self.robot_view = MuJoCoView(self.controller.render_mapping_path)
        else:
            self.robot_view = RobotView()
        self.workspace_panel = WorkspacePanel(self.controller)
        self.workspace_panel.back_to_3d_requested.connect(lambda: self._set_view_page(0))
        self.view_stack.addWidget(self.robot_view)
        self.view_stack.addWidget(self.workspace_panel)
        layout.addWidget(self.view_stack, 1)
        self._set_view_page(0, show_toast=False)
        return card

    def _build_menu(self) -> None:
        menu_bar = self.menuBar()
        menu_bar.setNativeMenuBar(False)
        file_menu = menu_bar.addMenu("文件")
        self._add_action(file_menu, "记录当前示教点", QKeySequence("Ctrl+R"), self._record_current)
        self._add_action(file_menu, "保存示教程序", QKeySequence("Ctrl+S"), self._save_current)
        self._add_action(file_menu, "加载示教程序", QKeySequence("Ctrl+O"), self._load_current)
        file_menu.addSeparator()
        self._add_action(file_menu, "退出", QKeySequence("Ctrl+Q"), self.close)

        control_menu = menu_bar.addMenu("控制")
        self._add_action(control_menu, "播放 / 继续", QKeySequence("F5"), self.controller.start_playback)
        self._add_action(control_menu, "暂停", QKeySequence("Space"), self.controller.pause_playback)
        self._add_action(control_menu, "停止", QKeySequence("Esc"), lambda: self.controller.stop_playback())
        control_menu.addSeparator()
        self._add_action(control_menu, "六轴回零", None, self.controller.home_all)
        self._add_action(control_menu, "模拟急停", None, self.controller.emergency_stop)
        control_menu.addSeparator()
        self._add_action(control_menu, "手动运行模式", None, lambda checked=False: self._set_run_mode("manual"))
        self._add_action(control_menu, "程序自动模式", None, lambda checked=False: self._set_run_mode("program"))
        self._add_action(control_menu, "有线 / 蓝牙连接…", None, self._show_bluetooth_dialog)

        view_menu = menu_bar.addMenu("视图")
        self._add_action(view_menu, "3D 机构视图", QKeySequence("Ctrl+1"), lambda checked=False: self._set_view_page(0))
        self._add_action(view_menu, "作业地图", QKeySequence("Ctrl+2"), lambda checked=False: self._set_view_page(1))
        self._add_action(view_menu, "打开 2D SVG 动画", QKeySequence("Ctrl+Shift+S"), self._open_svg_animation)
        view_menu.addSeparator()
        for mode in ("透视", "正视", "侧视"):
            self._add_action(view_menu, mode, None, lambda checked=False, m=mode: self._set_camera(m))
        view_menu.addSeparator()
        self._add_action(view_menu, "放大", QKeySequence("Ctrl++"), lambda: self._zoom(0.08))
        self._add_action(view_menu, "缩小", QKeySequence("Ctrl+-"), lambda: self._zoom(-0.08))

        help_menu = menu_bar.addMenu("帮助")
        self._add_action(help_menu, "关于上位机原型", None, self._show_about)
        self._add_action(help_menu, "后端接口说明", None, self._show_interface_help)

    def _add_action(self, menu: QMenu, text: str, shortcut: QKeySequence | None, slot) -> QAction:  # type: ignore[no-untyped-def]
        action = QAction(text, self)
        if shortcut is not None:
            action.setShortcut(shortcut)
        action.triggered.connect(slot)
        menu.addAction(action)
        return action

    def _bind_controller(self) -> None:
        self.controller.state_changed.connect(self._state_changed)
        self.controller.event_raised.connect(self._event_raised)
        self.controller.tcp_changed.connect(self._tcp_changed)
        self.controller.playback_state_changed.connect(self._playback_state_changed)
        self.controller.points_changed.connect(self._points_changed)
        self._state_changed(self.controller.state_snapshot())

    def _install_shortcuts(self) -> None:
        reset_shortcut = QShortcut(QKeySequence("Ctrl+0"), self)
        reset_shortcut.activated.connect(self._reset_view)

    # ----------------------------------------------------------------- events
    def _state_changed(self, state: dict) -> None:
        if getattr(self.controller, "backend_mode", False):
            self.source_label.setText(f"{self.controller.source_name} · {'已连接' if state['connected'] else '未连接'}")
        self.robot_view.set_joints({f"J{i}": state[f"J{i}"] for i in range(1, 7)})

    def _tcp_changed(self, pose: dict) -> None:
        if pose.get("available") is False:
            self.robot_view.setToolTip("TCP N/A · " + str(pose.get("reason")))
            return
        self.robot_view.setToolTip(
            "TCP  " + "  ".join(f"{key} {value:g}" for key, value in pose.items() if key in ("X", "Y", "Z", "RX", "RY", "RZ"))
        )

    def _event_raised(self, message: str, level: str) -> None:
        self._toast.show_message(message, level)

    def _points_changed(self, points: list[dict]) -> None:
        self.teach_panel.count_pill.setText(f"{len(points)} POINTS")

    def _focus_joint(self, axis: str) -> None:
        self.robot_view.set_selected_axis(axis)
        self.joint_panel.set_focus(axis)

    def _set_view_page(self, page: int, show_toast: bool = True) -> None:
        if not hasattr(self, "view_stack"):
            return
        page = 0 if page not in (0, 1) else page
        self.view_stack.setCurrentIndex(page)
        for index, button in enumerate(self.view_page_buttons):
            button.setChecked(index == page)
        self.view_controls.setVisible(page == 0)
        if page == 0:
            if self._is_embedded_mujoco():
                self.view_title.setText("3D 视图")
                self.view_info_pill.setText("MuJoCo 实时")
                self.view_info_pill.set_tone("blue")
            else:
                self.view_title.setText("机构预览")
                self.view_info_pill.setText("2D 预览")
                self.view_info_pill.set_tone("blue")
        else:
            self.view_title.setText("作业地图")
            self.view_info_pill.setText("400 × 700 mm")
            self.view_info_pill.set_tone("accent")
        if show_toast:
            self._toast.show_message("已切换到 3D 视图" if page == 0 else "已切换到作业地图", "info", 1200)

    def _open_svg_animation(self) -> None:
        svg_path = self.project_root / "docs" / "robot_2d_animation.svg"
        if not svg_path.exists():
            self._toast.show_message("未找到 2D SVG 动画文件", "warning")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(svg_path)))
        self._toast.show_message("已在浏览器中打开 2D SVG 动画", "success", 1800)

    def _set_camera(self, mode: str) -> None:
        self._set_view_page(0)
        self.robot_view.set_view_mode(mode)
        self._toast.show_message(f"视图已切换为{mode}", "info", 1500)

    def _reset_view(self) -> None:
        self.robot_view.set_view_mode("透视")
        self.robot_view.set_zoom(1.0)
        for button in self.camera_group.buttons():
            button.setChecked(button.text() == "透视")
        self._toast.show_message("视图已复位", "info", 1500)

    def _zoom(self, delta: float) -> None:
        self.robot_view.set_zoom(self.robot_view.zoom + delta)

    def _set_run_mode(self, mode: str, show_toast: bool = True) -> None:
        mode = "program" if mode == "program" else "manual"
        self._run_mode = mode
        for key, button in self.mode_buttons.items():
            button.setChecked(key == mode)
        self.teach_panel.setVisible(mode == "program")
        if mode == "program":
            self._nav_buttons["program"].set_active(True)
            for key, button in self._nav_buttons.items():
                button.set_active(key == "program")
        else:
            for key, button in self._nav_buttons.items():
                button.set_active(key == "overview")
        if show_toast:
            self._toast.show_message(
                "手动运行模式：直接调节六轴或使用作业地图" if mode == "manual" else "程序自动模式：记录步骤并运行程序",
                "info",
                1600,
            )

    def _nav_clicked(self, key: str) -> None:
        if key == "overview":
            self._set_run_mode("manual", show_toast=False)
            self._nav_buttons["overview"].set_active(True)
            self._toast.show_message("手动运行", "info", 1200)
        elif key == "manual":
            self._set_run_mode("manual", show_toast=False)
            self._nav_buttons["manual"].set_active(True)
            self._focus_joint("J1")
            self._toast.show_message("手动运行模式", "info", 1200)
        elif key == "program":
            self._set_run_mode("program", show_toast=False)
            self._toast.show_message("程序自动模式", "info", 1200)
        elif key == "settings":
            self._show_settings()

    def _playback_state_changed(self, state: str) -> None:
        if state == "playing":
            self._set_run_mode("program", show_toast=False)
        elif state == "idle" and self._run_mode == "manual":
            for key, button in self._nav_buttons.items():
                button.set_active(key == "overview")

    def _on_apply_pose(self, pose: dict) -> None:
        formatted = "  ".join(f"{key} {value:g}" for key, value in pose.items() if key in ("X", "Y", "Z", "RX", "RY", "RZ"))
        self._toast.show_message(
            f"已提交位姿请求：{formatted} · 当前 Mock 不含逆运动学",
            "warning",
            3600,
        )

    def _record_current(self) -> None:
        if getattr(self.controller, "backend_mode", False):
            self.controller.record_point(); return
        self.teach_panel._record_point()

    def _save_current(self) -> None:
        if getattr(self.controller, "backend_mode", False):
            self.controller.save_program(); return
        self.teach_panel._save_program()

    def _load_current(self) -> None:
        if getattr(self.controller, "backend_mode", False):
            self.controller.load_program(); return
        self.teach_panel._load_program()

    def _show_bluetooth_dialog(self) -> None:
        dialog = BluetoothDialog(self.programs_dir / "device_connection.json", self, controller=self.controller)
        dialog.setStyleSheet(APP_STYLE)
        dialog.exec()

    def _show_settings(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("示教器设置")
        dialog.setModal(True)
        dialog.setMinimumWidth(430)
        dialog.setStyleSheet(APP_STYLE)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)
        title = QLabel("接口与单位")
        title.setObjectName("cardTitle")
        layout.addWidget(title)
        text = QLabel(
            f"当前数据源：{getattr(self.controller, 'source_name', 'MockController · UI演示')}\n"
            "3D 仿真：MuJoCo（内嵌渲染或外部 MuJoCo 后端）\n"
            "真实机器人：蓝牙接口已预留（BluetoothAdapter / BluetoothTransport）\n"
            "关节单位：J1 / J3 / J4 = 度（°），J2 = 毫米（mm），J5 / J6 = 毫米（mm）\n"
            "夹爪行程：56–76 mm（56 mm 夹紧，76 mm 张开）\n"
            "速度范围：后端 0–100%；Mock UI 5–100%\n"
            "后端接入点：替换 MockController，保持 state_changed / set_joint / "
            "record_point / start_playback 等接口不变。"
        )
        text.setWordWrap(True)
        text.setObjectName("cardSubtitle")
        layout.addWidget(text)
        ok = QPushButton("知道了")
        ok.setObjectName("primaryButton")
        ok.clicked.connect(dialog.accept)
        layout.addWidget(ok, 0, Qt.AlignmentFlag.AlignRight)
        dialog.exec()

    def _show_about(self) -> None:
        QMessageBox.about(
            self,
            "关于上位机原型",
            "<b>示教再现机器人 · 上位机示教器</b><br><br>"
            "成员 C · PySide6 UI 原型<br>"
            "MuJoCo 3D 仿真同步接口<br>"
            "本地仿真演示版本 · 2026-12-15",
        )

    def _show_interface_help(self) -> None:
        QMessageBox.information(
            self,
            "后端接口说明",
            "UI 不直接调用 MuJoCo SDK；三维视图、六轴状态、TCP、示教与轨迹由后端桥接。\n"
            "真实机器人连接预留 BluetoothAdapter / BluetoothTransport 接口。\n\n"
            "必选接口：set_joint、set_speed、home_all、record_point、delete_point、"
            "rename_point、start_playback、pause_playback、stop_playback、save_program、load_program。\n\n"
            "必选信号：state_changed、tcp_changed、speed_changed、points_changed、"
            "playback_state_changed、playback_progress_changed。\n\n"
            "详细映射见 README_ui.md。",
        )

    def _update_clock(self) -> None:
        self.time_label.setText(datetime.now().strftime("%m-%d  %H:%M"))

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        if hasattr(self, "_toast"):
            self._toast._reposition()

    def closeEvent(self, event: QCloseEvent) -> None:
        if hasattr(self.robot_view, "shutdown"): self.robot_view.shutdown()
        if getattr(self.controller, "backend_mode", False):
            self.controller.close()
        else:
            self.controller.stop_playback(emit_event=False)
            self.controller.stop_material_task(emit_event=False)
        super().closeEvent(event)
