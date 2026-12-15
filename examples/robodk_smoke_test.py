"""Pure Python RoboDK simulation teach/replay acceptance entry."""
from pathlib import Path
import time
from backend.adapters.robodk_adapter import RoboDKAdapter
from backend.robot_controller import RobotController

def main():
    path=Path(__file__).resolve().parents[1]/'teach_pendant/station/station_manifest.json'
    controller=RobotController(RoboDKAdapter(path),path)
    def done(receipt):
        end=time.monotonic()+30
        while time.monotonic()<end:
            for e in controller.poll_events():
                if e.data.get('command_id')==receipt.command_id and e.event_type in ('command_completed','error'):
                    if e.event_type=='error':raise RuntimeError(e.message)
                    return
            time.sleep(.01)
        raise RuntimeError('Command timed out')
    try:
        done(controller.connect());original=controller.get_state().axis_values
        done(controller.record_point('Start'))
        target={n:(c.min_value+c.max_value)/2 for n,c in controller._manifest.axes.items()}
        done(controller.set_all_axes(target));done(controller.record_point('Middle'))
        done(controller.play_trajectory())
        print('RoboDK simulation TCP:',controller.get_tcp_pose('left'),controller.get_tcp_pose('right'))
        done(controller.set_all_axes(original))
    finally:controller.close()

if __name__=='__main__':main()
