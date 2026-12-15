"""Opt-in actual RoboDK simulation check; never runs without explicit flag."""
import os
import pytest

@pytest.mark.skipif(os.environ.get('RUN_ROBODK_INTEGRATION')!='1',reason='Requires installed/running RoboDK; set RUN_ROBODK_INTEGRATION=1 explicitly')
def test_real_station_roundtrip():
    from backend.adapters.robodk_adapter import RoboDKAdapter
    a=RoboDKAdapter('teach_pendant/station/station_manifest.json')
    try:
        a.connect();original=a.get_state().axis_values
        for name,c in a.manifest.axes.items():
            a.set_axis(name,(c.min_value+c.max_value)/2)
        assert a.get_tcp_pose('left').available and a.get_tcp_pose('right').available
        a.set_all_axes(original)
    finally:a.disconnect()

@pytest.mark.skipif(os.environ.get('RUN_ROBODK_INTEGRATION')!='1',reason='Requires running RoboDK simulation')
def test_real_controller_pause_stop_reconnect():
    import time
    from backend.adapters.robodk_adapter import RoboDKAdapter
    from backend.robot_controller import RobotController
    from backend.models import MotionStatus
    path='teach_pendant/station/station_manifest.json'
    c=RobotController(RoboDKAdapter(path),path)
    events=[]
    def wait(predicate):
        end=time.monotonic()+10
        while time.monotonic()<end:
            events.extend(c.poll_events())
            if predicate():return
            time.sleep(.01)
        raise AssertionError('RoboDK operation timed out')
    def done(r):
        wait(lambda:any(e.data.get('command_id')==r.command_id and e.event_type in ('error','command_completed') for e in events))
        event=next(e for e in events if e.data.get('command_id')==r.command_id and e.event_type in ('error','command_completed'))
        assert event.event_type=='command_completed',event.message
        return event
    try:
        done(c.connect());original=c.get_state().axis_values
        done(c.home());done(c.record_point('Home'))
        target={n:(a.min_value+a.max_value)/2 for n,a in c._manifest.axes.items()}
        done(c.set_all_axes(target));done(c.record_point('Middle'))
        play=c.play_trajectory();wait(lambda:c.get_state().motion_status==MotionStatus.MOVING)
        time.sleep(.15);done(c.pause_trajectory())
        paused=c.get_state().axis_values;time.sleep(.2)
        assert c.get_state().axis_values==paused
        done(c.resume_trajectory());time.sleep(.15);done(c.stop_trajectory())
        assert done(play).data['outcome']=='stopped'
        stopped=c.get_state().axis_values;time.sleep(.2)
        assert c.get_state().axis_values==stopped
        done(c.disconnect());done(c.connect())
        # A freshly loaded station restores the saved station posture, not a sampled zero.
        assert c.get_tcp_pose('left').available
        done(c.set_all_axes(original))
    finally:c.close()
