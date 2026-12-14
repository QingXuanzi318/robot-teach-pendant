from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from dataclasses import asdict
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from threading import Barrier
import pytest
from backend.adapters.fake_adapter import FakeAdapter
from backend.exceptions import AxisLimitError, ConnectionError, ValidationError
from backend.manifest import load_manifest
from backend.models import AXES, MotionStatus

@pytest.fixture
def manifest(): return load_manifest('config/fake_manifest.json')

@pytest.fixture
def adapter(manifest):
    result=FakeAdapter(manifest); result.connect(); return result

def test_connection_lifecycle(manifest):
    a=FakeAdapter(manifest); initial=a.get_state()
    assert not a.is_connected() and initial.motion_status==MotionStatus.DISCONNECTED
    assert initial.axis_values=={n:c.home_value for n,c in manifest.axes.items()}
    a.disconnect(); assert a.get_state()==initial
    a.connect(); connected=a.get_state();a.connect();assert a.get_state()==connected
    a.set_axis('J1',manifest.axes['J1'].max_value);position=a.get_state().axis_values
    a.disconnect();assert not a.is_connected()
    assert a.get_state().motion_status==MotionStatus.DISCONNECTED
    disconnected=a.get_state();a.disconnect();assert a.get_state()==disconnected
    a.connect();assert a.get_state().axis_values==position
    assert a.get_state().motion_status==MotionStatus.IDLE

@pytest.mark.parametrize('name',AXES)
def test_single_axis_and_boundaries(adapter,manifest,name):
    before=adapter.get_state().axis_values
    c=manifest.axes[name]
    for value in (c.min_value,c.max_value):
        adapter.set_axis(name,value)
        assert adapter.get_state().axis_values=={**before,name:value}
    for value in (c.min_value-1,c.max_value+1):
        prior=adapter.get_state()
        with pytest.raises(AxisLimitError):adapter.set_axis(name,value)
        assert adapter.get_state()==prior

@pytest.mark.parametrize('name,value',[('J7',0),('',0),(None,0),([],0),('J1',True),('J2','1'),('J3',None),('J4',float('nan')),('J5',float('inf')),('J6',-float('inf'))])
def test_invalid_single_unchanged(adapter,name,value):
    before=adapter.get_state()
    with pytest.raises(ValidationError):adapter.set_axis(name,value)
    assert adapter.get_state()==before

@pytest.mark.parametrize('command',['set_axis','set_all_axes','set_speed','home'])
def test_disconnected_mutations(manifest,command):
    a=FakeAdapter(manifest);before=a.get_state()
    args={'set_axis':('J1',0),'set_all_axes':(before.axis_values,),'set_speed':(50,),'home':()}[command]
    with pytest.raises(ConnectionError):getattr(a,command)(*args)
    assert a.get_state()==before

def test_batch_and_input_isolation(adapter,manifest):
    values={n:c.max_value for n,c in manifest.axes.items()}
    adapter.set_all_axes(values);expected=values.copy();values['J1']=-999
    assert adapter.get_state().axis_values==expected

@pytest.mark.parametrize('case',['missing','unknown','limit','bool','nan','string','not_dict'])
def test_batch_failure_atomicity(adapter,manifest,case):
    before=adapter.get_state();values={n:c.max_value for n,c in manifest.axes.items()}
    if case=='missing':del values['J6']
    elif case=='unknown':values['J7']=0
    elif case=='limit':values['J6']=manifest.axes['J6'].max_value+1
    elif case=='bool':values['J6']=True
    elif case=='nan':values['J6']=float('nan')
    elif case=='string':values['J6']='5'
    else:values=[]
    with pytest.raises(ValidationError):adapter.set_all_axes(values)
    assert adapter.get_state()==before

@pytest.mark.parametrize('speed',[0,50,100])
def test_speed(adapter,speed):
    axes=adapter.get_state().axis_values
    adapter.set_speed(speed)
    state=adapter.get_state()
    assert state.axis_values==axes and state.speed_percent==speed
    assert state.motion_status==MotionStatus.IDLE

@pytest.mark.parametrize('speed',[-1,101,True,'50',None,float('nan'),float('inf')])
def test_bad_speed_unchanged(adapter,speed):
    before=adapter.get_state()
    with pytest.raises(ValidationError):adapter.set_speed(speed)
    assert adapter.get_state()==before

def test_nonzero_home_and_config_isolation(tmp_path,manifest):
    d=manifest.data
    for a in d['axes'].values():a['home_value']=a['min_value']+(a['max_value']-a['min_value'])*0.25
    p=tmp_path/'fake.json';p.write_text(json.dumps(d),encoding='utf-8')
    config=load_manifest(p);a=FakeAdapter(config)
    homes={n:c.home_value for n,c in config.axes.items()}
    config.axes['J1'].home_value=999;config.axes['J1'].max_value=999
    a.connect();a.set_speed(25);a.set_all_axes({n:c.max_value for n,c in manifest.axes.items()});a.home()
    assert a.get_state().axis_values==homes and a.get_state().speed_percent==25
    assert a.is_connected()

def test_state_snapshot_and_timestamp(adapter):
    before=adapter.get_state();adapter.set_speed(25);state=adapter.get_state()
    assert datetime.fromisoformat(state.timestamp)>=datetime.fromisoformat(before.timestamp)
    assert set(asdict(state))=={'axis_values','speed_percent','connected','motion_status','current_program','current_point','timestamp','left_tcp_pose','right_tcp_pose'}
    assert state.current_program is None and state.current_point is None
    state.axis_values['J1']=999;state.left_tcp_pose.x=999;state.right_tcp_pose.reason='edited'
    actual=adapter.get_state()
    assert actual.axis_values['J1']!=999 and actual.left_tcp_pose.x is None
    assert actual.right_tcp_pose.reason=='not_configured'

@pytest.mark.parametrize('side',['left','right'])
def test_tcp_unavailable_and_isolated(adapter,side):
    pose=adapter.get_tcp_pose(side)
    assert not pose.available and pose.reason=='not_configured'
    assert all(getattr(pose,k) is None for k in ('x','y','z','rx','ry','rz'))
    pose.x=123;assert adapter.get_tcp_pose(side).x is None
    adapter.disconnect();assert adapter.get_tcp_pose(side).reason=='disconnected'

@pytest.mark.parametrize('side',['LEFT','middle',None,[]])
def test_invalid_tcp(adapter,side):
    with pytest.raises(ValidationError):adapter.get_tcp_pose(side)

def test_frame_name_does_not_invent_geometry(tmp_path,manifest):
    manifest.data['tcp_frames']['left']='DEMO_ONLY_TCP'
    p=tmp_path/'fake.json';p.write_text(json.dumps(manifest.data),encoding='utf-8')
    a=FakeAdapter(load_manifest(p));a.connect()
    assert a.get_tcp_pose('left').reason=='simulation_pose_unavailable'
    assert a.get_tcp_pose('left').x is None

def test_concurrent_atomic_snapshots(adapter,manifest):
    low={n:c.min_value for n,c in manifest.axes.items()}
    high={n:c.max_value for n,c in manifest.axes.items()}
    adapter.set_all_axes(low)
    barrier=Barrier(4)
    def writer():
        barrier.wait()
        for i in range(600):adapter.set_all_axes(high if i%2 else low)
    def reader():
        barrier.wait()
        for _ in range(600):
            state=adapter.get_state()
            assert state.axis_values in (low,high)
            assert state.connected and state.motion_status==MotionStatus.IDLE
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures=[pool.submit(writer)]+[pool.submit(reader) for _ in range(3)]
        for future in futures:future.result(timeout=15)

def test_import_without_optional_software():
    script='''
import sys
class Block:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'robodk','PySide6'}:
            raise AssertionError('Forbidden dependency: '+fullname)
sys.meta_path.insert(0,Block())
from backend.adapters.fake_adapter import FakeAdapter
from backend.manifest import load_manifest
a=FakeAdapter(load_manifest('config/fake_manifest.json'))
a.connect();a.home();a.disconnect()
'''
    subprocess.run([sys.executable,'-c',script],check=True,capture_output=True,text=True)
