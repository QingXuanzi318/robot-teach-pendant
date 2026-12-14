import json
from pathlib import Path
import pytest
from backend.exceptions import ValidationError
from backend.manifest import load_manifest
from backend.models import AXES, TeachPoint
from backend.services.motion_engine import MotionEngine
from backend.services.trajectory_manager import TrajectoryManager


def test_synchronous_interpolation_direct_rotation_pause_speed_stop():
    start=dict.fromkeys(AXES,0);target={n:(i+1)*10 for i,n in enumerate(AXES)}
    start['J1']=170;target['J1']=-170
    e=MotionEngine(start,target,2)
    q=e.advance(1,100)
    assert q['J1']==0
    for n in AXES:assert q[n]==(start[n]+target[n])/2
    e.pause();assert e.advance(1)==q
    e.resume();assert e.advance(1,0)==q
    assert e.advance(1,50)['J2']==15
    e.stop();assert e.advance(100)['J2']==15
    e2=MotionEngine(start,target,1);assert e2.advance(2)==target and e2.finished

@pytest.mark.parametrize('duration',[0,-1,True,float('nan')])
def test_bad_duration(duration):
    with pytest.raises(ValidationError):MotionEngine(dict.fromkeys(AXES,0),dict.fromkeys(AXES,0),duration)

@pytest.fixture
def manager():return TrajectoryManager(load_manifest('config/fake_manifest.json'))

def test_roundtrip_and_isolation(manager,tmp_path):
    p=TeachPoint('P1',dict.fromkeys(AXES,0),.1,'note')
    manager.record(p);p.axis_values['J1']=30
    with pytest.raises(ValidationError):manager.record(p)
    snap=manager.snapshot();snap.points[0].axis_values['J1']=40
    path=tmp_path/'program.json';manager.save(path)
    manager.delete('P1');manager.load(path)
    assert manager.snapshot().points[0].axis_values['J1']==0
    assert manager.snapshot().points[0].dwell_time==.1
    assert manager.snapshot().points[0].description=='note'
    assert not list(tmp_path.glob('*.tmp'))

@pytest.mark.parametrize('payload',[{}, {'schema_version':2,'program_name':'P','points':[]},
    {'schema_version':1,'program_name':'P','points':[{'name':'P','axis_values':{}}]},
    {'schema_version':1,'program_name':'P','points':[{'name':'P','axis_values':dict.fromkeys(AXES,999)}]},
    {'schema_version':1,'name':'Mock','points':[]}])
def test_failed_load_preserves_program(manager,tmp_path,payload):
    manager.record(TeachPoint('Existing',dict.fromkeys(AXES,0)))
    path=tmp_path/'bad.json';path.write_text(json.dumps(payload),encoding='utf-8')
    with pytest.raises(ValidationError):manager.load(path)
    assert manager.snapshot().points[0].name=='Existing'

def test_atomic_replace_failure(manager,tmp_path,monkeypatch):
    path=tmp_path/'program.json';path.write_text('original')
    def fail(*args):raise OSError('replace failure')
    monkeypatch.setattr('backend.services.trajectory_manager.os.replace',fail)
    with pytest.raises(OSError):manager.save(path)
    assert path.read_text()=='original' and len(list(tmp_path.iterdir()))==1
