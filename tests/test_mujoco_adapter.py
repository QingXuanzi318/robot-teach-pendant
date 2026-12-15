import math
import pytest
pytest.importorskip('mujoco')
from backend.adapters.mujoco_adapter import MuJoCoAdapter
from backend.exceptions import AxisLimitError, ConnectionError
PATH='teach_pendant/station/station_manifest.json'

@pytest.fixture
def adapter():
    a=MuJoCoAdapter(PATH);a.connect();yield a;a.disconnect()

def test_home_tcp_and_limits(adapter):
    s=adapter.get_state()
    assert s.axis_values['J5']==76
    assert s.left_tcp_pose.x==pytest.approx(-398.38481605)
    assert s.left_tcp_pose.z==pytest.approx(155)
    assert s.left_tcp_pose.rz==pytest.approx(45)
    before=adapter.get_state()
    with pytest.raises(AxisLimitError):adapter.set_axis('J5',48)
    assert adapter.get_state()==before
    batch=before.axis_values.copy();batch['J2']=101
    with pytest.raises(AxisLimitError):adapter.set_all_axes(batch)
    assert adapter.get_state()==before

def test_shared_and_branch_motion(adapter):
    a=adapter
    a.set_axis('J2',60)
    assert a.get_tcp_pose('left').z==pytest.approx(215)
    assert a.get_tcp_pose('right').z==pytest.approx(215)
    right=a.get_tcp_pose('right')
    a.set_axis('J3',90)
    assert a.get_tcp_pose('left').rz==pytest.approx(135)
    assert a.get_tcp_pose('right')==right
    a.set_axis('J1',90)
    assert a.get_tcp_pose('left').x==pytest.approx(.60481605)
    assert a.get_tcp_pose('left').y==pytest.approx(-398.38481605)

@pytest.mark.parametrize('axis',['J5','J6'])
def test_symmetric_jaws(adapter,axis):
    adapter.set_axis(axis,56)
    for address,t in adapter._addresses[axis]:assert adapter._data.qpos[address]==pytest.approx(-.01)
    assert adapter.get_state().axis_values[axis]==56
    adapter.home()
    for address,t in adapter._addresses[axis]:assert adapter._data.qpos[address]==0

def test_reconnect_and_snapshot(adapter):
    adapter.set_axis('J2',30);s=adapter.get_state();s.axis_values['J2']=99
    assert adapter.get_state().axis_values['J2']==30
    adapter.disconnect()
    with pytest.raises(ConnectionError):adapter.home()
    adapter.connect();assert adapter.get_state().axis_values['J2']==30
