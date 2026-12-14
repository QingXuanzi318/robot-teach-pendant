"""Run from repository root: python -m examples.fake_adapter_demo."""
from pathlib import Path
from backend.adapters.fake_adapter import FakeAdapter
from backend.exceptions import AxisLimitError
from backend.manifest import load_manifest


def main() -> None:
    manifest = load_manifest(Path(__file__).resolve().parents[1] / 'config/fake_manifest.json')
    adapter = FakeAdapter(manifest)
    print('[DEMO_ONLY] Logical state simulation, not actual robot parameters')
    adapter.connect()
    try:
        print('[CONNECT] Connected to FakeAdapter')
        print('[STATE]', adapter.get_state())
        for name, config in manifest.axes.items():
            value = config.min_value + (config.max_value - config.min_value) * 0.6
            adapter.set_axis(name, value)
            print(f'[COMMAND] Set {name} = {value} {config.unit}')
        adapter.set_all_axes({n: c.min_value + (c.max_value-c.min_value)*0.4
                              for n, c in manifest.axes.items()})
        print('[BATCH]', adapter.get_state().axis_values)
        adapter.set_speed(50)
        print('[SPEED]', adapter.get_state().speed_percent)
        for side in ('left', 'right'):
            print(f'[TCP {side}]', adapter.get_tcp_pose(side))
        c = manifest.axes['J1']
        try:
            adapter.set_axis('J1', c.max_value + (c.max_value-c.min_value))
        except AxisLimitError as exc:
            print('[EXPECTED ERROR]', exc)
        adapter.home()
        print('[HOME]', adapter.get_state().axis_values)
    finally:
        adapter.disconnect()
        print('[DISCONNECT]', adapter.get_state().motion_status.value)


if __name__ == '__main__':
    main()
