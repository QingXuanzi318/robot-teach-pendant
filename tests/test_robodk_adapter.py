import pytest
pytest.importorskip('robodk')
from robodk import robolink as api, robomath as m
from backend.adapters.robodk_adapter import RoboDKAdapter
from backend.exceptions import ConnectionError, AxisLimitError

PATH='teach_pendant/station/station_manifest.json'
class Item:
    def __init__(self,name,kind,parent=None,q=0):self.name=name;self.kind=kind;self.parent=parent;self.q=[q];self.pose=m.eye(4)
    def Name(self):return self.name
    def Type(self):return self.kind
    def Valid(self):return True
    def Parent(self):return self.parent
    def Joints(self):return m.Mat(self.q)
    def setJoints(self,q):self.q=list(q)
    def PoseAbs(self):return m.transl(10,20,30)*m.rotz(.5)
    def Pose(self):return self.pose
    def setPose(self,p):self.pose=p
class RDK:
    def __init__(self):
        from backend.manifest import load_manifest
        self.station=Item('Station',api.ITEM_TYPE_STATION);self.mode=None;self.closed=False
        config=load_manifest(PATH)
        self.items=[Item(c.control_config['item_name'],api.ITEM_TYPE_ROBOT,self.station,c.home_value) for c in config.axes.values()]
        self.items += [Item(n,api.ITEM_TYPE_FRAME,self.station) for n in ('TCP_L','TCP_R')]
    def AddFile(self,path):return self.station
    def ItemList(self):return self.items
    def setRunMode(self,mode):self.mode=mode
    def RunMode(self):return self.mode
    def Update(self):pass
    def Disconnect(self):self.closed=True

def test_mechanism_and_tcp():
    r=RDK();a=RoboDKAdapter(PATH,rdk_factory=lambda:r);a.connect()
    assert r.mode==api.RUNMODE_SIMULATE
    a.set_axis('J2',60);assert a.get_state().axis_values['J2']==60
    assert a.get_tcp_pose('left').x==10
    before=[i.q[:] for i in r.items]
    with pytest.raises(AxisLimitError):a.set_axis('J5',48)
    assert before==[i.q for i in r.items]
    a.home();assert a.get_state().axis_values['J5']==70
    a.disconnect();assert r.closed and not a.is_connected()

def test_missing_and_wrong_type():
    for mutate in (lambda r:r.items.pop(0),lambda r:setattr(r.items[0],'kind',api.ITEM_TYPE_FRAME)):
        r=RDK();mutate(r);a=RoboDKAdapter(PATH,rdk_factory=lambda:r)
        with pytest.raises(ConnectionError):a.connect()
        assert not a.is_connected()

def test_run_mode_guard_and_api_failure():
    r=RDK();a=RoboDKAdapter(PATH,rdk_factory=lambda:r);a.connect();r.mode=999
    with pytest.raises(ConnectionError):a.set_axis('J1',10)
    assert not a.is_connected()

def test_frame_baseline_multitarget_reconnect(tmp_path):
    import json
    from pathlib import Path
    from backend.manifest import load_manifest
    d=json.loads(Path('config/fake_manifest.json').read_text(encoding='utf-8'))
    d=json.loads(json.dumps(d).replace('DEMO_ONLY','ConfirmedFixture'));d['purpose']='REAL';d['station']['file']='fixture.rdk'
    path=tmp_path/'manifest.json';path.write_text(json.dumps(d),encoding='utf-8');(tmp_path/'fixture.rdk').write_bytes(b'fixture')
    r=RDK();r.items=[]
    for c in d['axes'].values():
        for t in c['control']['targets']:r.items.append(Item(t['item_name'],api.ITEM_TYPE_FRAME,r.station))
    d['tcp_frames']={'left':None,'right':None};path.write_text(json.dumps(d),encoding='utf-8')
    a=RoboDKAdapter(path,rdk_factory=lambda:r);a.connect()
    a.set_axis('J1',30);a.set_axis('J1',10)
    assert abs(a.get_state().axis_values['J1']-10)<1e-6
    a.set_axis('J5',50)
    targets=d['axes']['J5']['control']['targets']
    positions=[next(i for i in r.items if i.name==t['item_name']).Pose().Pos()[2] for t in targets]
    assert positions==[50,-50]
    a.disconnect();a.connect()
    assert abs(a.get_state().axis_values['J1']-10)<1e-6
    a.set_axis('J1',0);assert abs(a.get_state().axis_values['J1'])<1e-6
    a.disconnect()
