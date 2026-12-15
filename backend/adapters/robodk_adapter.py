"""Simulation-only RoboDK adapter. Optional API imports are delayed until connect."""
from copy import deepcopy
from math import radians
from pathlib import Path
import os
from .base_adapter import BaseAdapter
from ..exceptions import AxisLimitError, BackendError, ConnectionError, ValidationError
from ..manifest import load_manifest
from ..models import RobotState, TcpPose, MotionStatus, axes, number, now


class RoboDKAdapter(BaseAdapter):
    def __init__(self, manifest_path: str | Path, *, rdk_factory=None):
        self.path=Path(manifest_path).resolve()
        self.manifest=load_manifest(self.path,for_real=True)
        self._factory=rdk_factory
        self._rdk=None
        self._items={}
        self._tcp={}
        self._state=RobotState({n:c.home_value for n,c in self.manifest.axes.items()})

    def _require(self):
        if self._rdk is None or not self._state.connected:
            raise ConnectionError('RoboDK simulator is disconnected')

    def _guard(self):
        self._require()
        if self._rdk.RunMode()!=self._api.RUNMODE_SIMULATE:
            raise BackendError('RoboDK is no longer in simulation mode; motion refused')

    def _failure(self,exc):
        self._state.connected=False;self._state.motion_status=MotionStatus.ERROR
        self._state.left_tcp_pose=TcpPose(reason='disconnected')
        self._state.right_tcp_pose=TcpPose(reason='disconnected')
        raise ConnectionError(f'RoboDK API failed: {exc}') from exc

    @staticmethod
    def _belongs(item, station):
        for _ in range(100):
            if item == station:return True
            item=item.Parent()
            if not item.Valid():return False
        return False

    def connect(self) -> None:
        if self.is_connected():return
        self.manifest.require_real()
        station_path=self.path.parent/self.manifest.data['station']['file']
        if not station_path.is_file():raise ConnectionError(f'Station not found: {station_path}')
        try:
            from robodk import robolink, robomath
            self._api=robolink;self._math=robomath
            self._rdk=self._factory() if self._factory else robolink.Robolink(robodk_path=os.environ.get("ROBODK_PATH") or ("D:/RoboDK/bin/RoboDK.exe" if Path("D:/RoboDK/bin/RoboDK.exe").is_file() else None))
            self._rdk.setRunMode(robolink.RUNMODE_SIMULATE)
            station=self._rdk.AddFile(str(station_path))
            if not station.Valid() or station.Type()!=robolink.ITEM_TYPE_STATION:
                raise BackendError('Failed to load the requested Station')
            self._items={}
            for name,config in self.manifest.axes.items():
                c=config.control_config
                targets=c['targets'] if c['mode']=='frame_pose' else [c]
                for t in targets:
                    matches=[i for i in self._rdk.ItemList() if i.Name()==t['item_name'] and self._belongs(i,station)]
                    if len(matches)!=1:raise BackendError(f"Missing or duplicate Item: {t['item_name']}")
                    item=matches[0]
                    expected=robolink.ITEM_TYPE_FRAME if c['mode']=='frame_pose' else robolink.ITEM_TYPE_ROBOT
                    if item.Type()!=expected:raise BackendError(f"Unsupported Item type: {t['item_name']}")
                    if c['mode']=='mechanism_joint' and len(item.Joints().list())<=c['joint_index']:
                        raise BackendError(f'{name}: joint_index out of range')
                    self._items[t['item_name']]=item
            self._tcp={}
            for side,name in self.manifest.data['tcp_frames'].items():
                if name is None:continue
                matches=[i for i in self._rdk.ItemList() if i.Name()==name and self._belongs(i,station)]
                if len(matches)!=1 or matches[0].Type()!=robolink.ITEM_TYPE_FRAME:raise BackendError(f'Invalid TCP Frame: {name}')
                self._tcp[side]=matches[0]
            self._state.connected=True;self._state.motion_status=MotionStatus.IDLE
            self._refresh()
        except Exception as exc:
            if self._rdk is not None:
                try:self._rdk.Disconnect()
                except Exception:pass
            self._rdk=None
            self._failure(exc)

    def disconnect(self) -> None:
        rdk,self._rdk=self._rdk,None
        self._state.connected=False;self._state.motion_status=MotionStatus.DISCONNECTED
        self._state.left_tcp_pose=TcpPose(reason='disconnected');self._state.right_tcp_pose=TcpPose(reason='disconnected')
        self._state.timestamp=now()
        if rdk is not None:
            try:rdk.Disconnect()
            except Exception as exc:raise ConnectionError(f'Disconnect failed: {exc}') from exc

    def is_connected(self) -> bool:
        return self._rdk is not None and self._state.connected

    def _refresh(self):
        values={}
        for name,config in self.manifest.axes.items():
            c=config.control_config
            if c['mode']=='mechanism_joint':
                raw=self._items[c['item_name']].Joints().list()[c['joint_index']]
                values[name]=raw/(c['direction']*c['scale'])+c['reference_value']
            else:
                readings=[]
                for t in c['targets']:
                    base=self._math.xyzrpw_2_pose(t['reference_pose'])
                    delta=base.inv()*self._items[t['item_name']].Pose()
                    idx='xyz'.index(t['axis_local'])
                    amount=self._math.pose_2_xyzrpw(delta)[3+idx] if t['motion_type']=='rotation' else delta.Pos()[idx]
                    readings.append(amount/(t['direction']*t['scale'])+c['reference_value'])
                if max(readings)-min(readings)>1e-4:raise BackendError(f'{name}: target frames disagree')
                values[name]=readings[0]
        axes(values)
        self._state.axis_values=values
        for side in ('left','right'):
            if side in self._tcp:
                pose=self._math.pose_2_xyzrpw(self._tcp[side].PoseAbs())
                result=TcpPose(True,None,*pose)
            else:result=TcpPose(reason='not_configured')
            setattr(self._state,f'{side}_tcp_pose',result)
        self._state.timestamp=now()

    def get_state(self) -> RobotState:
        if self.is_connected():
            try:self._guard();self._refresh()
            except Exception as exc:self._failure(exc)
        return self._state.snapshot()

    def _validate(self,name,value):
        if not isinstance(name,str) or name not in self.manifest.axes:raise ValidationError('Unknown axis')
        number(value);c=self.manifest.axes[name]
        if not c.min_value<=value<=c.max_value:raise AxisLimitError(f'{name}: value outside limits')

    def set_axis(self, axis_name: str, value: float) -> None:
        self._require();self._validate(axis_name,value)
        values=self._state.axis_values.copy();values[axis_name]=value
        self.set_all_axes(values)

    def set_all_axes(self, values: dict[str,float]) -> None:
        self._require();axes(values)
        for n,v in values.items():self._validate(n,v)
        try:
            self._guard()
            joints={}
            frames=[]
            for name,value in values.items():
                c=self.manifest.axes[name].control_config
                if c['mode']=='mechanism_joint':
                    key=c['item_name'];item=self._items[key]
                    if key not in joints:joints[key]=item.Joints().list()
                    joints[key][c['joint_index']]=(value-c['reference_value'])*c['direction']*c['scale']
                else:
                    for t in c['targets']:
                        amount=(value-c['reference_value'])*t['direction']*t['scale']
                        idx='xyz'.index(t['axis_local'])
                        if t['motion_type']=='rotation':delta=(self._math.rotx,self._math.roty,self._math.rotz)[idx](radians(amount))
                        else:
                            offset=[0,0,0];offset[idx]=amount;delta=self._math.transl(*offset)
                        frames.append((self._items[t['item_name']],self._math.xyzrpw_2_pose(t['reference_pose'])*delta))
            for key,q in joints.items():self._items[key].setJoints(q)
            for item,pose in frames:item.setPose(pose)
            self._rdk.Update();self._refresh()
            for name,value in values.items():
                if abs(self._state.axis_values[name]-value)>1e-3:raise BackendError(f'{name}: readback mismatch')
        except Exception as exc:self._failure(exc)

    def set_speed(self, percent: float) -> None:
        self._require();number(percent)
        if not 0<=percent<=100:raise ValidationError('Speed outside 0–100')
        self._state.speed_percent=percent;self._state.timestamp=now()

    def get_tcp_pose(self, side: str) -> TcpPose:
        if not isinstance(side,str) or side not in ('left','right'):raise ValidationError('Invalid TCP side')
        return deepcopy(getattr(self._state,f'{side}_tcp_pose'))

    def home(self) -> None:
        self.set_all_axes({n:c.home_value for n,c in self.manifest.axes.items()})
