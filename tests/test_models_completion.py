from backend.models import *
from backend.exceptions import ValidationError
import pytest

@pytest.mark.parametrize('value',[True,False,None,'0',float('nan'),float('inf'),-float('inf')])
def test_axis_numeric_types(value):
    values=dict.fromkeys(AXES,0);values['J1']=value
    with pytest.raises(ValidationError):TeachPoint('P',values)

@pytest.mark.parametrize('speed',[-1,101,True,float('nan'),'50'])
def test_speed(speed):
    with pytest.raises(ValidationError):RobotState(dict.fromkeys(AXES,0),speed_percent=speed)

def test_invalid_motion_status():
    with pytest.raises(ValidationError):RobotState(dict.fromkeys(AXES,0),motion_status='busy')

def test_negative_dwell():
    with pytest.raises(ValidationError):TeachPoint('P',dict.fromkeys(AXES,0),dwell_time=-1)

def test_snapshot_isolation():
    source=dict.fromkeys(AXES,0);tcp=TcpPose(True,None,1,2,3,4,5,6)
    state=RobotState(source,left_tcp_pose=tcp)
    source['J1']=10;tcp.x=99
    assert state.axis_values['J1']==0 and state.left_tcp_pose.x==1
    snapshot=state.snapshot();snapshot.axis_values['J1']=20;snapshot.left_tcp_pose.x=88
    assert state.axis_values['J1']==0 and state.left_tcp_pose.x==1

@pytest.mark.parametrize('kwargs',[{'available':False,'x':0},{'available':True},{'available':1},{'available':False,'reason':''}])
def test_tcp_invalid(kwargs):
    with pytest.raises(ValidationError):TcpPose(**kwargs)

def test_both_tcp_unavailable():
    state=RobotState(dict.fromkeys(AXES,0))
    for tcp in (state.left_tcp_pose,state.right_tcp_pose):
        assert not tcp.available and tcp.reason=='not_configured' and tcp.x is None

@pytest.mark.parametrize('low,high',[(-1,100),(0,101)])
def test_percent_range(low,high):
    with pytest.raises(ValidationError):AxisConfig('J5','gripper','gripper','percent',low,high,0,{})

def test_copy_point_and_event():
    values=dict.fromkeys(AXES,0);point=TeachPoint('P',values);values['J1']=10
    trajectory=Trajectory('T',[point]);point.axis_values['J1']=20
    assert trajectory.points[0].axis_values['J1']==0
    data={'nested':[]};event=ControllerEvent('state_updated','',data=data);data['nested'].append(1)
    assert not event.data['nested']
