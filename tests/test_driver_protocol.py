"""Six-driver firmware contract tested without physical hardware."""
import json
import pytest
from backend.driver_protocol import encode_command
from backend.exceptions import ValidationError, ConnectionError, AxisLimitError
from backend.adapters.serial_adapter import SerialAdapter, SerialConfig, WiredSerialTransport
from backend.manifest import load_manifest

PATH = 'teach_pendant/station/station_manifest.json'


class BoardPort:
    is_open = True

    def __init__(self):
        self.commands = []

    def write(self, data):
        assert data.endswith(b'\r\n')
        self.commands.append(json.loads(data))
        return len(data)

    def flush(self):
        pass

    def close(self):
        self.is_open = False


def test_six_individual_drivers_and_atomic_batch():
    board = BoardPort()
    adapter = SerialAdapter(PATH, SerialConfig('TEST'), WiredSerialTransport(lambda **_: board))
    manifest = load_manifest(PATH)
    adapter.connect()
    assert board.commands == []
    values = {n: (c.min_value + c.max_value) / 2 for n, c in manifest.axes.items()}
    for name, value in values.items():
        adapter.set_axis(name, value)
    adapter.set_all_axes(values)
    assert [m['axis'] for m in board.commands[:6]] == list(values)
    assert board.commands[6] == {'cmd': 'set_all_axes', 'values': values}
    assert adapter.get_state().axis_values == values
    before = adapter.get_state()
    with pytest.raises(AxisLimitError):
        adapter.set_all_axes({**values, 'J6': manifest.axes['J6'].max_value + 1})
    assert len(board.commands) == 7
    assert adapter.get_state() == before
    adapter.disconnect()


@pytest.mark.parametrize('value', [True, None, '30', float('nan'), float('inf')])
def test_invalid_values(value):
    with pytest.raises(ValidationError):
        encode_command('set_axis', axis='J1', value=value)


@pytest.mark.parametrize('cmd,payload', [
    ('set_axis', {'axis': 'J7', 'value': 1}),
    ('set_all_axes', {'values': {'J1': 1}}),
    ('set_speed', {'percent': 101}),
    ('home', {'value': 0}),
    ('unknown', {}),
])
def test_invalid_structure(cmd, payload):
    with pytest.raises(ValidationError):
        encode_command(cmd, **payload)


def test_partial_write_preserves_state():
    class Partial(BoardPort):
        def write(self, data):
            return len(data) - 1
    adapter = SerialAdapter(PATH, SerialConfig('TEST'), WiredSerialTransport(lambda **_: Partial()))
    adapter.connect()
    before = adapter.get_state()
    with pytest.raises(ConnectionError, match='不完整'):
        adapter.set_axis('J1', 10)
    assert adapter.get_state() == before
    adapter.disconnect()
