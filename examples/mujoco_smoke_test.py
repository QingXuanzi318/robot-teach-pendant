"""MuJoCo backend teach/replay smoke test; optional --viewer."""
import argparse
from pathlib import Path
import tempfile
import time
from backend.adapters.mujoco_adapter import MuJoCoAdapter
from backend.robot_controller import RobotController

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--viewer',action='store_true');args=parser.parse_args()
    path=Path(__file__).resolve().parents[1]/'teach_pendant/station/station_manifest.json'
    c=RobotController(MuJoCoAdapter(path,show_viewer=args.viewer),path)
    events=[]
    def done(receipt):
        end=time.monotonic()+15
        while time.monotonic()<end:
            events.extend(c.poll_events())
            for e in events:
                if e.data.get('command_id')==receipt.command_id and e.event_type in ('error','command_completed'):
                    if e.event_type=='error':raise RuntimeError(e.message)
                    return
            time.sleep(.01)
        raise RuntimeError('Timeout')
    try:
        done(c.connect());done(c.record_point('Home'))
        done(c.set_all_axes(dict(J1=45,J2=70,J3=90,J4=45,J5=55,J6=55)))
        done(c.record_point('Raised'))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'program.json';done(c.save_program(p));done(c.load_program(p))
            play=c.play_trajectory();time.sleep(.2);done(c.pause_trajectory())
            paused=c.get_state().axis_values;time.sleep(.15)
            assert c.get_state().axis_values==paused
            done(c.resume_trajectory());done(play)
            play=c.play_trajectory();time.sleep(.2);done(c.stop_trajectory());done(play)
        print('MuJoCo teach/save/load/play/pause/resume/stop PASS')
        print(c.get_tcp_pose('left'));print(c.get_tcp_pose('right'))
        done(c.home())
    finally:c.close()

if __name__=='__main__':main()
