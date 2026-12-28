"""Classic Bluetooth SPP adapter for the real robot controller.

The transport uses an already-paired SPP serial port (for example HC-05/06,
COM5 on Windows or /dev/cu.* on macOS).  Frames are newline-delimited UTF-8
text so they remain readable in any phone Bluetooth serial terminal.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Callable, Optional, Protocol

from ..exceptions import BackendError, ConnectionError, ValidationError
from ..manifest import load_manifest
from ..driver_protocol import encode_command
from ..models import axes, number
from .fake_adapter import FakeAdapter


LINE_ENDING = b"\r\n"


@dataclass
class BluetoothConfig:
    transport: str = "spp"
    device_name: str = "Robot-Controller"
    port: str = ""
    address: str = ""
    service_uuid: str = ""
    write_uuid: str = ""
    notify_uuid: str = ""
    baudrate: int = 9600

    def validate(self) -> None:
        if self.transport not in {"spp", "ble"}:
            raise ValidationError("Bluetooth transport must be 'spp' or 'ble'")
        if self.transport == "spp":
            if not isinstance(self.port, str) or not self.port.strip():
                raise ValidationError("经典蓝牙 SPP 需要选择或填写串口端口")
            if self.baudrate != 9600:
                raise ValidationError("经典蓝牙 SPP 当前固定使用 9600 波特率")
        else:
            if not self.address.strip():
                raise ValidationError("BLE 蓝牙地址不能为空")
            if not self.service_uuid.strip() or not self.write_uuid.strip():
                raise ValidationError("BLE requires service_uuid and write_uuid")
        if type(self.baudrate) is not int or self.baudrate <= 0:
            raise ValidationError("Bluetooth baudrate must be a positive integer")

    @classmethod
    def from_json(cls, path: str | Path) -> "BluetoothConfig":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValidationError("Bluetooth config must be a JSON object")
        allowed = cls.__dataclass_fields__
        values = {key: payload[key] for key in allowed if key in payload}
        if values.get("transport", "spp") == "spp" and not values.get("port"):
            values["port"] = payload.get("address", "")
        config = cls(**values)
        config.validate()
        return config

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class BluetoothTransport(Protocol):
    """Minimal transport contract for SPP or a future BLE implementation."""

    def connect(self, config: BluetoothConfig) -> None: ...

    def disconnect(self) -> None: ...

    def is_connected(self) -> bool: ...

    def send(self, payload: bytes) -> None: ...


class ClassicSppTransport:
    """pyserial-backed classic Bluetooth SPP transport at 9600 baud."""

    def __init__(self, serial_factory: Optional[Callable[..., Any]] = None) -> None:
        self._serial_factory = serial_factory
        self._serial: Any = None

    def _factory(self):
        if self._serial_factory is not None:
            return self._serial_factory
        try:
            import serial  # pyserial
        except ImportError as exc:
            raise BackendError("未安装 pyserial，请先执行 pip install -r requirements-bluetooth.txt") from exc
        return serial.Serial

    def connect(self, config: BluetoothConfig) -> None:
        if config.transport != "spp":
            raise ValidationError("ClassicSppTransport only supports transport='spp'")
        config.validate()
        if self.is_connected():
            return
        try:
            factory = self._factory()
            self._serial = factory(
                port=config.port,
                baudrate=9600,
                timeout=0.2,
                write_timeout=1.0,
            )
        except BackendError:
            raise
        except Exception as exc:
            self._serial = None
            raise ConnectionError(f"蓝牙串口打开失败：{exc}") from exc

    def disconnect(self) -> None:
        serial_port = self._serial
        self._serial = None
        if serial_port is None:
            return
        try:
            if getattr(serial_port, "is_open", True):
                serial_port.close()
        except Exception:
            pass

    def is_connected(self) -> bool:
        return self._serial is not None and bool(getattr(self._serial, "is_open", True))

    def send(self, payload: bytes) -> None:
        if not self.is_connected():
            raise ConnectionError("蓝牙串口尚未连接")
        line = payload.rstrip(b"\r\n") + LINE_ENDING
        try:
            written = self._serial.write(line)
            if written != len(line):
                raise ConnectionError(f"串口发送不完整：{written}/{len(line)} 字节")
            self._serial.flush()
        except Exception as exc:
            raise ConnectionError(f"蓝牙串口发送失败：{exc}") from exc

    def send_text(self, message: str) -> None:
        """Send one plain text line that a phone serial terminal can display."""
        self.send(message.encode("utf-8"))

    def read_line(self, timeout: Optional[float] = None) -> str:
        if not self.is_connected():
            raise ConnectionError("蓝牙串口尚未连接")
        try:
            if timeout is not None:
                self._serial.timeout = timeout
            raw = self._serial.readline()
        except Exception as exc:
            raise ConnectionError(f"蓝牙串口读取失败：{exc}") from exc
        return raw.decode("utf-8", errors="replace").strip()


class BluetoothAdapter(FakeAdapter):
    """Controller-compatible adapter routed through classic SPP or future BLE."""

    def __init__(
        self,
        manifest_path: str | Path,
        config: Optional[BluetoothConfig] = None,
        transport: Optional[BluetoothTransport] = None,
    ) -> None:
        super().__init__(load_manifest(manifest_path))
        self.config = config or BluetoothConfig()
        self.transport = transport

    def _require_transport(self) -> BluetoothTransport:
        if self.transport is None:
            raise ConnectionError(
                "真实机器人蓝牙接口已预留：请注入 ClassicSppTransport 或 BLE 传输层"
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
        # Plain text commands shared by wired UART and Bluetooth SPP.
        self._require_transport().send(encode_command(command, **payload))

    def send_status_text(self, message: str) -> None:
        """Send a phone-readable status line over the connected transport."""
        self._require_connection()
        if not isinstance(message, str) or any(c in message for c in ('\r', '\n')):
            raise ValidationError('Status must be a single text line')
        self._require_transport().send(('STATUS=' + message).encode('utf-8'))

    def _wire_value(self, name: str, value: float):
        """Convert UI/model units to discrete hardware actions."""
        config = self._configs[name]
        midpoint = (config.min_value + config.max_value) / 2
        if name == 'J2':
            return int(value > midpoint)
        if name in ('J5', 'J6'):
            return int(value < midpoint)
        return value

    def set_axis(self, axis_name: str, value: float) -> None:
        self._require_connection()
        self._validate_axis(axis_name, value)
        self._send("set_axis", axis=axis_name, value=self._wire_value(axis_name, value))
        super().set_axis(axis_name, value)

    def set_all_axes(self, values: dict[str, float]) -> None:
        self._require_connection()
        target = values.copy()
        axes(target)
        for name, value in target.items():
            self._validate_axis(name, value)
        self._send("set_all_axes", values={n: self._wire_value(n, v) for n, v in target.items()})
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
        FakeAdapter.set_all_axes(self, {n: c.home_value for n, c in self._configs.items()})
