"""Shared Schema/runtime cases, including mode boundaries and malformed input."""
from copy import deepcopy
import json
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator
from backend.manifest import load_manifest
from backend.exceptions import ManifestError

SCHEMA = json.loads(Path('config/station_manifest.schema.json').read_text(encoding='utf-8'))
VALIDATOR = Draft202012Validator(SCHEMA)

def sample():
    return json.loads(Path('config/fake_manifest.json').read_text(encoding='utf-8'))

def write(tmp_path, d):
    p = tmp_path/'manifest.json'
    p.write_text(json.dumps(d), encoding='utf-8')
    return p

def change(d, path, value):
    current=d
    for key in path[:-1]: current=current[key]
    if value == '__DELETE__': del current[path[-1]]
    else: current[path[-1]]=value

@pytest.mark.parametrize('path,value', [
    (['axes','J1','control','targets'], []),
    (['axes','J1','control','targets',0,'item_name'], '__DELETE__'),
    (['axes','J1','control','targets',0,'axis_local'], 'w'),
    (['axes','J1','control','targets',0,'direction'], 0),
    (['axes','J1','control','targets',0,'direction'], True),
    (['axes','J1','control','targets',0,'scale'], 0),
    (['axes','J1','control','targets',0,'scale'], -1),
    (['axes','J1','control','targets',0,'scale'], '1'),
    (['axes','J1','control','reference_value'], True),
    (['axes','J1','control','reference_value'], float('inf')),
    (['axes','J1','control','targets',0,'reference_pose'], [0,0]),
    (['axes','J1','control','reference_pose_rule'], 'capture_on_connect'),
    (['axes','J1','control','joint_index'], 0),
    (['axes','J1','unit'], 'mm'),
    (['axes','J2','motion_type'], 'revolute'),
    (['axes','J5','max_value'], 101),
    (['axes','J6','min_value'], -1),
    (['axes','J2'], '__DELETE__'),
    (['schema_version'], 2),
    (['schema_version'], True),
    (['station','simulation_only'], False),
    (['tcp_frames','left'], 'TODO_CONFIRM'),
])
def test_shared_rejections(tmp_path,path,value):
    d=sample(); change(d,path,value)
    assert not VALIDATOR.is_valid(d)
    with pytest.raises(ManifestError): load_manifest(write(tmp_path,d))

def test_schema_valid(): Draft202012Validator.check_schema(SCHEMA)

def joint():
    return dict(mode='mechanism_joint',item_name='DEMO_ONLY_Mechanism',joint_index=0,direction=-1,scale=2,reference_value=10)

@pytest.mark.parametrize('mode',['frame_pose','mechanism_joint'])
def test_valid_modes(tmp_path,mode):
    d=sample()
    if mode=='mechanism_joint':d['axes']['J1']['control']=joint()
    assert VALIDATOR.is_valid(d)
    assert load_manifest(write(tmp_path,d)).axes['J1'].control_config['mode']==mode

@pytest.mark.parametrize('index',[-1,True,0.5,'0',None])
def test_joint_index(tmp_path,index):
    d=sample(); d['axes']['J1']['control']=joint();d['axes']['J1']['control']['joint_index']=index
    assert not VALIDATOR.is_valid(d)
    with pytest.raises(ManifestError):load_manifest(write(tmp_path,d))

@pytest.mark.parametrize('field,value',[('targets',[]),('axis_local','z'),('reference_pose_rule','explicit'),('item_name','__DELETE__'),('direction',2)])
def test_joint_fields(tmp_path,field,value):
    d=sample();d['axes']['J1']['control']=joint();change(d,['axes','J1','control',field],value)
    assert not VALIDATOR.is_valid(d)
    with pytest.raises(ManifestError):load_manifest(write(tmp_path,d))

def test_unknown_axis(tmp_path):
    d=sample();d['axes']['J7']=deepcopy(d['axes']['J1'])
    assert not VALIDATOR.is_valid(d)
    with pytest.raises(ManifestError):load_manifest(write(tmp_path,d))

def test_opposite_fingers_and_fixed_baselines(tmp_path):
    d=sample();before=deepcopy(d)
    m=load_manifest(write(tmp_path,d))
    for name in ('J5','J6'):
        targets=m.axes[name].control_config['targets']
        assert [t['direction'] for t in targets]==[1,-1]
        assert len({t['item_name'] for t in targets})==2
        assert all(len(t['reference_pose'])==6 for t in targets)
    assert m.data==before
    assert load_manifest(write(tmp_path,d)).data==before

@pytest.mark.parametrize('path,value',[
    (['axes','J1','min_value'],200),
    (['axes','J1','home_value'],999),
    (['axes','J1','max_value'],float('nan')),
])
def test_python_semantics(tmp_path,path,value):
    # Standard JSON Schema cannot compare sibling numeric values or recognize NaN.
    d=sample();change(d,path,value)
    with pytest.raises(ManifestError):load_manifest(write(tmp_path,d))

@pytest.mark.parametrize('raw',['{"schema_version":1,"schema_version":1}', '{"nested":{"name":1,"name":2}}', 'NaN','Infinity','-Infinity','[]','null'])
def test_invalid_json_objects(tmp_path,raw):
    p=tmp_path/'bad.json';p.write_text(raw,encoding='utf-8')
    with pytest.raises(ManifestError):load_manifest(p)

def test_real_template_and_demo_guard(tmp_path):
    d=json.loads(Path('config/station_manifest.example.json').read_text(encoding='utf-8'))
    assert not VALIDATOR.is_valid(d)
    with pytest.raises(ManifestError):load_manifest(write(tmp_path,d),for_real=True)
    m=load_manifest('config/fake_manifest.json')
    with pytest.raises(ManifestError):m.require_real()

def test_duplicate_physical_target(tmp_path):
    d=sample();d['axes']['J2']['control']['targets'][0]['item_name']=d['axes']['J1']['control']['targets'][0]['item_name']
    with pytest.raises(ManifestError):load_manifest(write(tmp_path,d))

def test_file_errors(tmp_path):
    with pytest.raises(ManifestError):load_manifest(tmp_path/'missing')
    p=tmp_path/'bad';p.write_bytes(b'\xff')
    with pytest.raises(ManifestError):load_manifest(p)

def test_confirmed_real_shape_and_revalidation(tmp_path):
    # Synthetic test fixture, never a delivered robot configuration.
    raw=json.dumps(sample(),ensure_ascii=False).replace('DEMO_ONLY','FixtureConfirmed')
    d=json.loads(raw);d['purpose']='REAL';d['station']['file']='fixture_station.rdk'
    assert VALIDATOR.is_valid(d)
    m=load_manifest(write(tmp_path,d),for_real=True);m.require_real()
    m.data['axes']['J1']['control']['targets']=[]
    with pytest.raises(ManifestError):m.require_real()
