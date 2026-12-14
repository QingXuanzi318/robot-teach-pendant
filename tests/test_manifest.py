import json
import pytest
from backend.manifest import load_manifest
from backend.exceptions import ManifestError
def test_fake(): assert len(load_manifest('config/fake_manifest.json').axes)==6
def test_real_template():
    with pytest.raises(ManifestError): load_manifest('config/station_manifest.example.json',for_real=True)
@pytest.mark.parametrize('case',range(10))
def test_invalid(tmp_path,case):
    d=json.loads(__import__('pathlib').Path('config/fake_manifest.json').read_text(encoding='utf-8')); a=d['axes']['J1']
    if case==0: del d['axes']['J2']
    elif case==1: a['unit']='rad'
    elif case==2: a['motion_type']='gripper'
    elif case==3: a['min_value']=200
    elif case==4: a['home_value']=999
    elif case==5: a['control']['mode']='unknown'
    elif case==6: a['control']['targets']=[]
    elif case==7: a['control']['targets'][0]['item_name']=''
    elif case==8: d['schema_version']=2
    else: a['max_value']=float('inf')
    p=tmp_path/'m.json';p.write_text(json.dumps(d))
    with pytest.raises(ManifestError): load_manifest(p)
@pytest.mark.parametrize('text',['{','{"axes":{},"axes":{}}'])
def test_bad_json(tmp_path,text):
    p=tmp_path/'bad.json';p.write_text(text)
    with pytest.raises(ManifestError): load_manifest(p)
def test_demo_rejected():
    with pytest.raises(ManifestError): load_manifest('config/fake_manifest.json',for_real=True)
