"""Member A delivery contract checks without requiring RoboDK installation."""
import json
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator
from backend.adapters.fake_adapter import FakeAdapter
from backend.exceptions import AxisLimitError, ValidationError
from backend.manifest import load_manifest
from backend.models import AXES
from backend.services.trajectory_manager import TrajectoryManager

PATH=Path('teach_pendant/station/station_manifest.json')

def test_station_manifest_and_asset_contract():
    manifest=load_manifest(PATH,for_real=True)
    schema=json.loads(Path('config/station_manifest.schema.json').read_text(encoding='utf-8'))
    Draft202012Validator(schema).validate(manifest.data)
    assert (PATH.parent/manifest.data['station']['file']).is_file()
    assert len(list((PATH.parent/'assets').glob('*.step')))==9
    assert (PATH.parent/'assets'/'wrist_extension.stl').is_file()
    for config in manifest.axes.values():
        assert config.control_config['mode']=='mechanism_joint'
        assert config.control_config['joint_index']==0
    assert manifest.data['tcp_frames']==dict(left='TCP_L',right='TCP_R')

def test_station_parameters_in_fake_and_program_validation(tmp_path):
    manifest=load_manifest(PATH,for_real=True);a=FakeAdapter(manifest);a.connect()
    try:
        assert a.get_state().axis_values=={n:c.home_value for n,c in manifest.axes.items()}
        assert a.get_state().axis_values['J5']==76
        for n,c in manifest.axes.items():a.set_axis(n,c.min_value);a.set_axis(n,c.max_value)
        before=a.get_state()
        for n,value in [('J2',285),('J3',-30),('J5',48)]:
            with pytest.raises(AxisLimitError):a.set_axis(n,value)
            assert a.get_state()==before
        assert not a.get_tcp_pose('left').available
        assert a.get_tcp_pose('left').reason=='simulation_pose_unavailable'
        manager=TrajectoryManager(manifest)
        path=tmp_path/'old_demo.json'
        path.write_text(json.dumps(dict(schema_version=1,program_name='Old demo',points=[dict(name='P',axis_values=dict(J1=0,J2=285,J3=0,J4=0,J5=55,J6=55))])),encoding='utf-8')
        with pytest.raises(ValidationError, match="J2"):manager.load(path)
    finally:a.disconnect()
