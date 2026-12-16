"""Classic Bluetooth SPP connection dialog with a reserved BLE option."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .widgets import PillLabel


class BluetoothDialog(QDialog):
    def __init__(self, config_path: Path, parent: QWidget | None = None, controller=None) -> None:
        super().__init__(parent)
        self.config_path = config_path
        self.controller = controller
        self._transport = None
        self.setWindowTitle("有线 / 蓝牙连接")
        self.setModal(True)
        self.setMinimumWidth(500)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(14)

        header = QHBoxLayout()
        title = QLabel("真实机器人连接")
        title.setObjectName("cardTitle")
        header.addWidget(title)
        header.addStretch(1)
        self.status = PillLabel("未连接", "neutral")
        header.addWidget(self.status)
        root.addLayout(header)

        self.form = QFormLayout()
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.form.setHorizontalSpacing(16)
        self.form.setVerticalSpacing(11)

        self.transport = QComboBox()
        self.transport.addItem("有线 USB-TTL 串口", "serial")
        self.transport.addItem("经典蓝牙 SPP · 9600", "spp")
        self.transport.addItem("BLE 低功耗蓝牙（预留）", "ble")
        self.form.addRow("连接方式", self.transport)

        self.device_name = QLineEdit("Robot-Controller")
        self.form.addRow("蓝牙模块", self.device_name)

        self.port_container = QWidget()
        port_layout = QHBoxLayout(self.port_container)
        port_layout.setContentsMargins(0, 0, 0, 0)
        port_layout.setSpacing(6)
        self.port = QComboBox()
        self.port.setEditable(True)
        self.port.setToolTip("已配对 SPP 模块对应的串口，例如 COM5 或 /dev/cu.HC-05")
        port_layout.addWidget(self.port, 1)
        self.refresh_btn = QToolButton()
        self.refresh_btn.setText("刷新")
        self.refresh_btn.setObjectName("segmentButton")
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(self._discover_serial_ports)
        port_layout.addWidget(self.refresh_btn)
        self.form.addRow("串口端口", self.port_container)

        self.baudrate = QSpinBox()
        self.baudrate.setRange(300, 2000000)
        self.baudrate.setValue(9600)
        self.baudrate.setReadOnly(False)
        self.baudrate.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.form.addRow("波特率", self.baudrate)

        self.address = QLineEdit()
        self.address.setPlaceholderText("BLE 地址，例如 XX:XX:XX:XX:XX:XX")
        self.form.addRow("蓝牙地址", self.address)

        self.service_uuid = QLineEdit()
        self.service_uuid.setPlaceholderText("BLE 服务 UUID")
        self.form.addRow("服务 UUID", self.service_uuid)

        self.write_uuid = QLineEdit()
        self.write_uuid.setPlaceholderText("BLE 写入特征 UUID")
        self.form.addRow("写入 UUID", self.write_uuid)
        root.addLayout(self.form)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addStretch(1)
        cancel_btn = QPushButton("关闭")
        cancel_btn.setObjectName("subtleButton")
        cancel_btn.clicked.connect(self.reject)
        actions.addWidget(cancel_btn)
        self.save_btn = QPushButton("保存配置")
        self.save_btn.setObjectName("secondaryButton")
        self.save_btn.clicked.connect(self._save)
        actions.addWidget(self.save_btn)
        self.connect_btn = QPushButton("连接设备")
        self.connect_btn.setObjectName("primaryButton")
        self.connect_btn.clicked.connect(self._connect)
        actions.addWidget(self.connect_btn)
        root.addLayout(actions)

        self.transport.currentIndexChanged.connect(self._sync_fields)
        self.transport.currentIndexChanged.connect(self._discover_serial_ports)
        self._load()
        self._discover_serial_ports()
        self._sync_fields()
        self._status_timer = QTimer(self)
        self._status_timer.setInterval(150)
        self._status_timer.timeout.connect(self._sync_connection_status)
        self._status_timer.start()

    def _sync_connection_status(self):
        if self.controller is None or not getattr(self.controller,'device_link',False):return
        state=self.controller.backend.get_state()
        if state.connected:
            self._set_status('串口已打开（尚未验证板子应答）','success')
            self.connect_btn.setText('断开连接')
        elif state.motion_status.value=='error':
            self._set_status('连接失败：端口占用、已拔出或驱动异常','warning')
            self.connect_btn.setText('连接设备')
        elif self.connect_btn.text()=='断开连接':
            self._set_status('未连接','neutral');self.connect_btn.setText('连接设备')

    def _discover_serial_ports(self) -> None:
        current = self.port.currentText().strip()
        candidates: list[tuple[str, str]] = []
        try:
            from serial.tools import list_ports
            for item in list_ports.comports():
                wired = item.vid is not None
                if self.transport.currentData()=="serial" and not wired:continue
                if self.transport.currentData()=="spp" and wired:continue
                label = f"{item.device}  ·  {item.description}" if item.description else item.device
                candidates.append((label, item.device))
        except Exception:
            candidates = []
        self.port.blockSignals(True)
        self.port.clear()
        for label, device in candidates:
            self.port.addItem(label, device)
        if current and any(device==current.split("  ·  ")[0] for _,device in candidates):
            self.port.setEditText(current)
        self.port.blockSignals(False)

    def _load(self) -> None:
        if not self.config_path.is_file():
            return
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        index = self.transport.findData(data.get("transport", "spp"))
        if index >= 0:
            self.transport.setCurrentIndex(index)
        self.device_name.setText(str(data.get("device_name", "Robot-Controller")))
        port = data.get("port") or (data.get("address", "") if data.get("transport", "spp") == "spp" else "")
        if port:
            self.port.setEditText(str(port))
        self.address.setText(str(data.get("address", "")))
        self.service_uuid.setText(str(data.get("service_uuid", "")))
        self.write_uuid.setText(str(data.get("write_uuid", "")))
        self.baudrate.setValue(9600)

    def _sync_fields(self) -> None:
        spp = self.transport.currentData() in ("spp", "serial")
        self.form.setRowVisible(self.port_container, spp)
        self.form.setRowVisible(self.baudrate, spp)
        self.form.setRowVisible(self.address, not spp)
        self.form.setRowVisible(self.service_uuid, not spp)
        self.form.setRowVisible(self.write_uuid, not spp)

    def _port_value(self) -> str:
        text = self.port.currentText().strip()
        if text and "  ·  " in text:
            return text.split("  ·  ", 1)[0].strip()
        return text

    def _payload(self) -> dict:
        return {
            "transport": self.transport.currentData(),
            "device_name": self.device_name.text().strip(),
            "port": self._port_value(),
            "address": self.address.text().strip(),
            "service_uuid": self.service_uuid.text().strip(),
            "write_uuid": self.write_uuid.text().strip(),
            "notify_uuid": "",
            "baudrate": self.baudrate.value(),
        }

    def _save(self) -> bool:
        payload = self._payload()
        if payload["transport"] in ("spp", "serial") and not payload["port"]:
            QMessageBox.warning(self, "蓝牙连接", "请选择或填写与 SPP 模块配对后的串口。")
            return False
        if payload["transport"] == "ble" and (
            not payload["address"] or not payload["service_uuid"] or not payload["write_uuid"]
        ):
            QMessageBox.warning(self, "蓝牙连接", "BLE 模式需要填写地址、服务 UUID 和写入 UUID。")
            return False
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            self.config_path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            QMessageBox.critical(self, "保存失败", str(exc))
            return False
        self._set_status("配置已保存", "success")
        return True

    def _set_status(self, text: str, tone: str) -> None:
        self.status.setText(text)
        self.status.set_tone(tone)
        self.status.adjustSize()
        self.status.updateGeometry()

    def _connect(self) -> None:
        if self.controller is None or not hasattr(self.controller,'connect_device'):
            QMessageBox.information(self,'连接设备','请用 --mode mujoco 或 --mode fake 启动后连接设备。')
            return
        if self.controller.backend.is_connected() and getattr(self.controller,'device_link',False):
            self.controller.disconnect_device()
            self._set_status('断开请求已发送','neutral')
            return
        if not self._save():return
        payload=self._payload()
        if payload['transport']=='ble':
            QMessageBox.information(self,'BLE预留','请选择有线串口或经典蓝牙 SPP。');return
        try:
            self.controller.connect_device(payload)
        except Exception as exc:
            QMessageBox.warning(self,'连接失败',str(exc));return
        self._set_status('正在连接，结果见顶部状态栏','warning')
        self.connect_btn.setText('断开连接')

    def closeEvent(self,event) -> None:
        # Device link belongs to the controller and remains alive after dialog closes.
        super().closeEvent(event)
