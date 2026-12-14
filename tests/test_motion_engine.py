import json
import time
import pytest
from backend.adapters.fake_adapter import FakeAdapter
from backend.robot_controller import RobotController
from backend.manifest import load_manifest
from backend.models import AXES, MotionStatus
from backend.exceptions import MotionError

PATH='config/fake_manifest.json'

def wait(c,predicate,timeout=4):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if predicate():return
        time.sleep(.005)
    pytest.fail('Timed out')

class Events:
    def __init__(self,c):self.c=c;self.items=[]
    def terminal(self,r):
        def done():
            self.items.extend(self.c.poll_events())
            return any(e.data.get('command_id')==r.command_id and e.event_type in ('command_completed','error') for e in self.items)
        wait(self.c,done)
        return next(e for e in self.items if e.data.get('command_id')==r.command_id and e.event_type in ('command_completed','error'))

@pytest.fixture
def setup():
    c=RobotController(FakeAdapter(load_manifest(PATH)),PATH);events=Events(c)
    events.terminal(c.connect());c._segment_duration=.25
    yield c,events
    c.close()

def seed(c,events,tmp_path,dwell=.1):
    payload=dict(schema_version=1,program_name='Demo',points=[dict(name='P1',axis_values={n:10 for n in AXES},dwell_time=dwell),dict(name='P2',axis_values={n:20 for n in AXES})])
    path=tmp_path/'program.json';path.write_text(json.dumps(payload),encoding='utf-8')
    assert events.terminal(c.load_program(path)).event_type=='command_completed'

def test_record_delete_save_load(setup,tmp_path):
    c,e=setup
    e.terminal(c.record_point('P1'))
    assert e.terminal(c.record_point('P1')).event_type=='error'
    assert len(c.get_points())==1
    path=tmp_path/'saved.json';e.terminal(c.save_program(path));e.terminal(c.delete_point('P1'))
    assert c.get_points()==[]
    e.terminal(c.load_program(path));assert c.get_points()[0].name=='P1'
    assert e.terminal(c.load_program(tmp_path/'missing')).event_type=='error'
    assert len(c.get_points())==1

def test_play_pause_resume_complete(setup,tmp_path):
    c,e=setup;seed(c,e,tmp_path)
    play=c.play_trajectory()
    wait(c,lambda:c.get_state().axis_values['J2']>1)
    with pytest.raises(MotionError):c.play_trajectory()
    with pytest.raises(MotionError):c.set_axis('J1',0)
    assert e.terminal(c.pause_trajectory()).event_type=='command_completed'
    paused=c.get_state();time.sleep(.1)
    assert c.get_state().axis_values==paused.axis_values and paused.motion_status==MotionStatus.PAUSED
    e.terminal(c.record_point('during_pause'))
    e.terminal(c.resume_trajectory())
    final=e.terminal(play)
    assert final.data['outcome']=='finished'
    assert c.get_state().axis_values==dict.fromkeys(AXES,20)
    assert c.get_state().motion_status==MotionStatus.IDLE
    assert sum(x.event_type=='command_completed' and x.data['command_id']==play.command_id for x in e.items)==1

def test_zero_speed_stop_and_no_future_writes(setup,tmp_path):
    c,e=setup;seed(c,e,tmp_path)
    e.terminal(c.set_speed(0));play=c.play_trajectory()
    wait(c,lambda:c.get_state().motion_status==MotionStatus.MOVING)
    time.sleep(.08);assert c.get_state().axis_values==dict.fromkeys(AXES,0)
    e.terminal(c.set_speed(100));wait(c,lambda:c.get_state().axis_values['J2']>1)
    e.terminal(c.stop_trajectory());assert e.terminal(play).data['outcome']=='stopped'
    stopped=c.get_state().axis_values;time.sleep(.15);assert c.get_state().axis_values==stopped

def test_close_during_paused_play(setup,tmp_path):
    c,e=setup;seed(c,e,tmp_path)
    play=c.play_trajectory();wait(c,lambda:c.get_state().motion_status==MotionStatus.MOVING)
    e.terminal(c.pause_trajectory());c.close()
    assert not c._worker.is_alive() and not c.is_connected()
    assert e.terminal(play).data['outcome']=='stopped'

def test_motion_error_terminal_and_serial_adapter(tmp_path):
    from threading import get_ident
    class Failing(FakeAdapter):
        def __init__(self,m):super().__init__(m);self.ids=[]
        def set_all_axes(self,values):
            self.ids.append(get_ident())
            raise RuntimeError('motion update failed')
    a=Failing(load_manifest(PATH));c=RobotController(a,PATH);e=Events(c)
    try:
        e.terminal(c.connect());seed(c,e,tmp_path)
        play=c.play_trajectory();assert e.terminal(play).event_type=='error'
        assert c.get_state().motion_status==MotionStatus.ERROR
        assert len(set(a.ids))==1
    finally:c.close()

def test_dwell_and_disconnect(setup,tmp_path):
    c,e=setup;seed(c,e,tmp_path,dwell=.4)
    play=c.play_trajectory()
    wait(c,lambda:c.get_state().axis_values==dict.fromkeys(AXES,10))
    time.sleep(.15);assert c.get_state().axis_values==dict.fromkeys(AXES,10)
    e.terminal(c.disconnect());assert e.terminal(play).data['outcome']=='stopped'
    assert not c.is_connected()
