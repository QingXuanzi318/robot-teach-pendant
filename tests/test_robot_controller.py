import time
from threading import Event, get_ident
import pytest
from backend.adapters.fake_adapter import FakeAdapter
from backend.robot_controller import RobotController
from backend.manifest import load_manifest
from backend.exceptions import AxisLimitError, BackendError

PATH='config/ui_demo_manifest.json'

def terminal(c,result):
    deadline=time.monotonic()+3
    while time.monotonic()<deadline:
        for e in c.poll_events():
            if e.data.get('command_id')==result.command_id and e.event_type in ('error','command_completed'):return e
        time.sleep(.005)
    pytest.fail('No terminal event')

@pytest.fixture
def controller():
    c=RobotController(FakeAdapter(load_manifest(PATH)),PATH)
    assert terminal(c,c.connect()).event_type=='command_completed'
    yield c
    c.close()

def test_commands_and_snapshot(controller):
    for receipt in [controller.set_axis('J2',285),controller.set_all_axes(dict(J1=30,J2=300,J3=20,J4=-20,J5=55,J6=55))]:
        assert receipt.success
    # Drain all accepted commands by appending a sentinel-like speed command.
    assert terminal(controller,controller.set_speed(0)).event_type=='command_completed'
    s=controller.get_state();assert s.axis_values['J2']==300 and s.speed_percent==0
    s.axis_values['J2']=999;assert controller.get_state().axis_values['J2']==300
    with pytest.raises(AxisLimitError):controller.set_axis('J2',421)
    assert terminal(controller,controller.jog('J2',1,1)).event_type=='command_completed'
    assert controller.get_state().axis_values['J2']==301
    terminal(controller,controller.home());assert controller.get_state().axis_values['J2']==0
    assert not controller.get_tcp_pose('left').available

def test_failure_event():
    class Failing(FakeAdapter):
        def connect(self):raise BackendError('fixture connection failed')
    c=RobotController(Failing(load_manifest(PATH)),PATH)
    try:
        result=c.connect();e=terminal(c,result)
        assert e.event_type=='error' and e.data['error_type']=='BackendError'
        assert not c.is_connected()
    finally:c.close()

def test_nonblocking_cache_single_worker_and_cleanup():
    entered=Event();release=Event();threads=[]
    class Slow(FakeAdapter):
        def connect(self):
            threads.append(get_ident());entered.set();release.wait(3);super().connect()
        def set_axis(self,*args):threads.append(get_ident());super().set_axis(*args)
    c=RobotController(Slow(load_manifest(PATH)),PATH)
    try:
        receipt=c.connect();assert entered.wait(1)
        start=time.monotonic();assert not c.get_state().connected;c.poll_events()
        assert time.monotonic()-start<.1
        release.set();terminal(c,receipt)
        receipts=[c.set_axis('J1',i) for i in range(10)]
        c.close()
        events=c.poll_events()
        ids=[e.data['command_id'] for e in events if e.event_type in ('error','command_completed')]
        assert sorted(ids)==sorted(r.command_id for r in receipts)
        assert len(set(threads))==1 and threads[0]!=get_ident()
        assert not c._worker.is_alive() and not c.is_connected()
        assert c.connect().success is False
    finally:release.set();c.close()

def test_unimplemented_explicit(controller):
    with pytest.raises(BackendError):controller.play_trajectory()
