import pytest
from backend.models import *
def test_state(): assert RobotState(dict.fromkeys(AXES,0)).left_tcp_pose.available is False
@pytest.mark.parametrize('name,unit,low,home',[('J7','deg',-1,0),('J1','mm',-1,0),('J1','deg',1,0),('J1','deg',-1,float('nan'))])
def test_invalid(name,unit,low,home):
    with pytest.raises(ValueError): AxisConfig(name,'axis','revolute',unit,low,1,home,{})
def test_missing():
    with pytest.raises(ValueError): TeachPoint('P',{})
