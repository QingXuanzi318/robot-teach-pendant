"""Headless teach/replay demo: python -m examples.trajectory_demo."""
from pathlib import Path
import tempfile
import time
from backend.adapters.fake_adapter import FakeAdapter
from backend.manifest import load_manifest
from backend.robot_controller import RobotController


def main() -> None:
    path=Path(__file__).resolve().parents[1]/'config/fake_manifest.json'
    manifest=load_manifest(path)
    controller=RobotController(FakeAdapter(manifest),path)
    def done(receipt):
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            for event in controller.poll_events():
                if event.data.get('command_id')==receipt.command_id and event.event_type in ('command_completed','error'):
                    if event.event_type=='error':raise RuntimeError(event.message)
                    return
            time.sleep(.01)
        raise RuntimeError('Command timeout')
    try:
        done(controller.connect())
        done(controller.record_point('P1'))
        done(controller.set_all_axes({n:c.min_value+(c.max_value-c.min_value)*.6 for n,c in manifest.axes.items()}))
        done(controller.record_point('P2'))
        with tempfile.TemporaryDirectory() as directory:
            program=Path(directory)/'demo.json'
            done(controller.save_program(program));done(controller.load_program(program))
            done(controller.play_trajectory())
        print('DEMO_ONLY: taught, saved, loaded and replayed',controller.get_state().axis_values)
    finally:controller.close()


if __name__=='__main__':main()
