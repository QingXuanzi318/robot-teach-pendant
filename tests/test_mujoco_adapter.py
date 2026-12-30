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
    assert s.left_tcp_pose.z==pytest.approx(65)
    assert s.right_tcp_pose.z==pytest.approx(65)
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
    assert a.get_tcp_pose('left').z==pytest.approx(125)
    assert a.get_tcp_pose('right').z==pytest.approx(125)
    right=a.get_tcp_pose('right')
    a.set_axis('J3',90)
    assert a.get_tcp_pose('left').rz==pytest.approx(135)
    assert a.get_tcp_pose('right')==right
    a.set_axis('J1',90)
    assert a.get_tcp_pose('left').x==pytest.approx(.60481605)
    assert a.get_tcp_pose('left').y==pytest.approx(-398.38481605)

@pytest.mark.parametrize('lift', [0, 100])
def test_extensions_and_fingers_follow_lift(adapter, lift):
    import numpy as np

    adapter.set_all_axes(dict(J1=30, J2=lift, J3=133.6, J4=17.84, J5=56, J6=76))
    model, data = adapter._model, adapter._data

    def height_range(geom_id):
        mesh_id = model.geom_dataid[geom_id]
        start = model.mesh_vertadr[mesh_id]
        vertices = model.mesh_vert[start:start + model.mesh_vertnum[mesh_id]]
        z = vertices @ data.geom_xmat[geom_id].reshape(3, 3)[2] + data.geom_xpos[geom_id, 2]
        return np.array([z.min(), z.max()]) * 1000

    for side in ('L', 'R'):
        extension = model.geom(f'extension_{side}')
        assert extension.bodyid[0] == model.body('lift').id
        assert height_range(extension.id) == pytest.approx([205+lift, 295+lift], abs=.001)
        assert data.site(f'TCP_{side}').xpos[2] * 1000 == pytest.approx(65+lift)
        for finger in ('A', 'B'):
            body = model.body(f'finger_{side}_{finger}')
            assert height_range(body.geomadr[0])[0] == pytest.approx(56+lift, abs=.001)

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
