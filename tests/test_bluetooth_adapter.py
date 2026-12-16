import json
import pytest

from backend.adapters.bluetooth_adapter import (
    BluetoothAdapter,
    BluetoothConfig,
    ClassicSppTransport,
)
from backend.exceptions import ConnectionError

PATH = 'teach_pendant/station/station_manifest.json'


class FakeSerial:
    def __init__(self):
        self.is_open = True
        self.writes = []
        self.flushed = 0

    def write(self, payload):
        self.writes.append(payload)

    def flush(self):
        self.flushed += 1

    def close(self):
        self.is_open = False


def spp_config():
    return BluetoothConfig(transport='spp', port='COM5', baudrate=9600)


def test_default_bluetooth_profile_is_spp_9600():
    config = BluetoothConfig(port='COM5')
    config.validate()
    assert config.transport == 'spp'
    assert config.baudrate == 9600


def test_classic_spp_opens_port_at_9600_and_writes_phone_readable_lines():
    serial_port = FakeSerial()
    calls = []

    def factory(**kwargs):
        calls.append(kwargs)
        return serial_port

    transport = ClassicSppTransport(factory)
    transport.connect(spp_config())
    assert calls[0] == {
        'port': 'COM5',
        'baudrate': 9600,
        'timeout': 0.2,
        'write_timeout': 1.0,
    }
    transport.send(b'{"cmd":"home"}')
    transport.send_text('机器人已连接')
    assert serial_port.writes[0] == b'{"cmd":"home"}\r\n'
    assert serial_port.writes[1] == '机器人已连接\r\n'.encode('utf-8')
    assert serial_port.flushed == 2
    transport.disconnect()
    assert not serial_port.is_open


def test_bluetooth_interface_is_reserved_until_transport_is_injected():
    adapter = BluetoothAdapter(PATH, spp_config())
    with pytest.raises(ConnectionError, match='接口已预留'):
        adapter.connect()
    assert not adapter.is_connected()


def test_bluetooth_adapter_maps_controller_commands_to_readable_frames():
    serial_port = FakeSerial()
    transport = ClassicSppTransport(lambda **kwargs: serial_port)
    adapter = BluetoothAdapter(PATH, spp_config(), transport)
    adapter.connect()
    adapter.set_axis('J1', 10)
    adapter.set_speed(60)
    adapter.send_status_text('手动运行')
    adapter.home()
    messages = [json.loads(line.decode('utf-8')) for line in serial_port.writes]
    assert messages == [
        {'cmd': 'set_axis', 'axis': 'J1', 'value': 10},
        {'cmd': 'set_speed', 'percent': 60},
        {'type': 'robot_status', 'message': '手动运行'},
        {'cmd': 'home'},
    ]
    assert all(line.endswith(b'\r\n') for line in serial_port.writes)
    assert adapter.get_state().axis_values['J1'] == 0
    adapter.disconnect()
    assert not serial_port.is_open
