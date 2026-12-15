"""Reserved adapter for a future real robot Bluetooth transport.

The UI and RobotController only depend on ``BaseAdapter``.  Replace the
``BluetoothTransport`` implementation with BLE (for example ``bleak``) or
classic Bluetooth SPP (for example ``pyserial``) without changing UI code.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Protocol

from ..exceptions import ConnectionError, ValidationError
from ..manifest import load_manifest
from ..models import AXES, axes, number
from .fake_adapter import FakeAdapter


@dataclass
class BluetoothConfig:
    transport: str = "ble"
    device_name: str = "Robot-Controller"
    address: str = ""
    service_uuid: str = ""
    write_uuid: str = ""
    notify_uuid: str = ""
    baudrate: int = 115200

    def validate(self) -> None:
        if self.transport not in {"ble", "spp"}:
            raise ValidationError("Bluetooth transport must be 'ble' or 'spp'")
        if not isinstance(self.address, str) or not self.address.strip():
            raise ValidationError("Bluetooth address is required")
        if self.transport == "ble" and (
            not self.service_uuid.strip() or not self.write_uuid.strip()
        ):
            raise ValidationError("BLE requires service_uuid and write_uuid")
        if type(self.baudrate) is not int or self.baudrate <= 0:
            raise ValidationError("Bluetooth baudrate must be a positive integer")

    @classmethod
    def from_json(cls, path: str | Path) -> "BluetoothConfig":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValidationError("Bluetooth config must be a JSON object")
        config = cls(**{key: payload[key] for key in cls.__dataclass_fields__ if key in payload})
        config.validate()
        return config

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class BluetoothTransport(Protocol):
    """Minimal transport contract to be implemented for the real controller."""

    def connect(self, config: BluetoothConfig) -> None: ...

    def disconnect(self) -> None: ...

    def is_connected(self) -> bool: ...

    def send(self, payload: bytes) -> None: ...


class BluetoothAdapter(FakeAdapter):
    """Controller-compatible adapter with a pluggable Bluetooth transport."""

    def __init__(
        self,
        manifest_path: str | Path,
        config: BluetoothConfig | None = None,
        transport: BluetoothTransport | None = None,
    ) -> None:
        super().__init__(load_manifest(manifest_path))
        self.config = config or BluetoothConfig()
        self.transport = transport

    def _require_transport(self) -> BluetoothTransport:
        if self.transport is None:
            raise ConnectionError(
                "真实机器人蓝牙接口已预留：请注入 BluetoothTransport 实现后再连接"
            )
        return self.transport

    def connect(self) -> None:
        if self.is_connected():
            return
        transport = self._require_transport()
        self.config.validate()
        transport.connect(self.config)
        super().connect()

    def disconnect(self) -> None:
        if self.transport is not None and self.transport.is_connected():
            self.transport.disconnect()
        super().disconnect()

    def _send(self, command: str, **payload: Any) -> None:
        message = {"cmd": command, **payload}
        self._require_transport().send(
            json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        )

    def set_axis(self, axis_name: str, value: float) -> None:
        self._require_connection()
        self._validate_axis(axis_name, value)
        self._send("set_axis", axis=axis_name, value=value)
        super().set_axis(axis_name, value)

    def set_all_axes(self, values: dict[str, float]) -> None:
        self._require_connection()
        target = values.copy()
        axes(target)
        for name, value in target.items():
            self._validate_axis(name, value)
        self._send("set_all_axes", values=target)
        super().set_all_axes(target)

    def set_speed(self, percent: float) -> None:
        self._require_connection()
        number(percent)
        if not 0 <= percent <= 100:
            raise ValidationError("Speed must be within 0–100 percent")
        self._send("set_speed", percent=percent)
        super().set_speed(percent)

    def home(self) -> None:
        self._require_connection()
        self._send("home")
        super().home()
