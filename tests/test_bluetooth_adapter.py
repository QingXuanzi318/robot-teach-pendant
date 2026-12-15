import json
import pytest

from backend.adapters.bluetooth_adapter import BluetoothAdapter, BluetoothConfig
from backend.exceptions import ConnectionError

PATH = 'teach_pendant/station/station_manifest.json'


class FakeTransport:
    def __init__(self):
        self.connected = False
        self.sent = []

    def connect(self, config):
        self.connected = True

    def disconnect(self):
        self.connected = False

    def is_connected(self):
        return self.connected

    def send(self, payload):
        self.sent.append(json.loads(payload.decode('utf-8')))


def config():
    return BluetoothConfig(
        transport='ble',
        address='AA:BB:CC:DD:EE:FF',
        service_uuid='service',
        write_uuid='write',
    )


def test_bluetooth_interface_is_reserved_until_transport_is_injected():
    adapter = BluetoothAdapter(PATH, config())
    with pytest.raises(ConnectionError, match='接口已预留'):
        adapter.connect()
    assert not adapter.is_connected()


def test_bluetooth_adapter_maps_controller_commands_to_transport_frames():
    transport = FakeTransport()
    adapter = BluetoothAdapter(PATH, config(), transport)
    adapter.connect()
    adapter.set_axis('J1', 10)
    adapter.set_speed(60)
    adapter.home()
    assert transport.connected
    assert transport.sent[0] == {'cmd': 'set_axis', 'axis': 'J1', 'value': 10}
    assert transport.sent[1] == {'cmd': 'set_speed', 'percent': 60}
    assert transport.sent[2] == {'cmd': 'home'}
    assert adapter.get_state().axis_values['J1'] == 0
    adapter.disconnect()
    assert not transport.connected
