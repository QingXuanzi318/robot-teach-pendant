"""Bluetooth connection dialog with a reserved real-robot interface."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .widgets import PillLabel


class BluetoothDialog(QDialog):
    def __init__(self, config_path: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.config_path = config_path
        self.setWindowTitle("蓝牙连接")
        self.setModal(True)
        self.setMinimumWidth(480)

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

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(11)

        self.transport = QComboBox()
        self.transport.addItem("BLE 低功耗蓝牙", "ble")
        self.transport.addItem("经典蓝牙 SPP", "spp")
        form.addRow("连接方式", self.transport)

        self.device_name = QLineEdit("Robot-Controller")
        form.addRow("设备名称", self.device_name)

        self.address = QLineEdit()
        self.address.setPlaceholderText("例如：XX:XX:XX:XX:XX:XX")
        form.addRow("蓝牙地址", self.address)

        self.service_uuid = QLineEdit()
        self.service_uuid.setPlaceholderText("BLE 服务 UUID")
        form.addRow("服务 UUID", self.service_uuid)

        self.write_uuid = QLineEdit()
        self.write_uuid.setPlaceholderText("BLE 写入特征 UUID")
        form.addRow("写入 UUID", self.write_uuid)

        self.baudrate = QSpinBox()
        self.baudrate.setRange(1200, 921600)
        self.baudrate.setSingleStep(1200)
        self.baudrate.setValue(115200)
        form.addRow("波特率", self.baudrate)
        root.addLayout(form)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        actions.addStretch(1)
        cancel_btn = QPushButton("取消")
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
        self._load()
        self._sync_fields()

    def _load(self) -> None:
        if not self.config_path.is_file():
            return
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        index = self.transport.findData(data.get("transport", "ble"))
        if index >= 0:
            self.transport.setCurrentIndex(index)
        self.device_name.setText(str(data.get("device_name", "Robot-Controller")))
        self.address.setText(str(data.get("address", "")))
        self.service_uuid.setText(str(data.get("service_uuid", "")))
        self.write_uuid.setText(str(data.get("write_uuid", "")))
        self.baudrate.setValue(int(data.get("baudrate", 115200)))

    def _sync_fields(self) -> None:
        ble = self.transport.currentData() == "ble"
        self.service_uuid.setEnabled(ble)
        self.write_uuid.setEnabled(ble)
        self.baudrate.setEnabled(not ble)

    def _payload(self) -> dict:
        return {
            "transport": self.transport.currentData(),
            "device_name": self.device_name.text().strip(),
            "address": self.address.text().strip(),
            "service_uuid": self.service_uuid.text().strip(),
            "write_uuid": self.write_uuid.text().strip(),
            "notify_uuid": "",
            "baudrate": int(self.baudrate.value()),
        }

    def _save(self) -> bool:
        payload = self._payload()
        if not payload["address"]:
            QMessageBox.warning(self, "蓝牙连接", "请填写蓝牙地址。")
            return False
        if payload["transport"] == "ble" and (
            not payload["service_uuid"] or not payload["write_uuid"]
        ):
            QMessageBox.warning(self, "蓝牙连接", "BLE 连接需要填写服务 UUID 和写入 UUID。")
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
        self.status.setText("配置已保存")
        self.status.set_tone("success")
        return True

    def _connect(self) -> None:
        if not self._save():
            return
        QMessageBox.information(
            self,
            "真实机器人连接",
            "蓝牙配置已保存。\n\n"
            "当前版本已预留 BluetoothAdapter / BluetoothTransport 接口，"
            "接入实际蓝牙设备实现后即可从这里连接真实机器人。",
        )
        self.status.setText("接口已预留")
        self.status.set_tone("warning")
