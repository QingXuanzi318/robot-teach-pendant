"""MuJoCo kinematic simulation adapter; UI units remain degrees and mm."""
from copy import deepcopy
import json
import math
from pathlib import Path
from .base_adapter import BaseAdapter
from ..manifest import load_manifest
from ..models import RobotState, TcpPose, MotionStatus, axes, number, now
from ..exceptions import ConnectionError, ValidationError, AxisLimitError, BackendError


class MuJoCoAdapter(BaseAdapter):
    def __init__(self, manifest_path: str | Path, *, mapping_path: str | Path | None = None, show_viewer: bool = False):
        self.manifest=load_manifest(manifest_path)
        self.mapping_path=Path(mapping_path) if mapping_path else Path(__file__).resolve().parents[2]/'simulation/mujoco/mapping.json'
        self._mapping=json.loads(self.mapping_path.read_text(encoding='utf-8'))
        self._state=RobotState({n:c.home_value for n,c in self.manifest.axes.items()})
        self._model=None;self._data=None;self._viewer=None;self._show_viewer=show_viewer

    def _require(self):
        if not self._state.connected:raise ConnectionError('MuJoCo is disconnected')

    def connect(self) -> None:
        if self.is_connected():return
        try:
            import mujoco
            self._mj=mujoco
            self._model=mujoco.MjModel.from_xml_path(str(self.mapping_path.parent/self._mapping['model']))
            self._data=mujoco.MjData(self._model)
            self._addresses={}
            for name,targets in self._mapping['axes'].items():
                self._addresses[name]=[]
                for t in targets:
                    joint=mujoco.mj_name2id(self._model,mujoco.mjtObj.mjOBJ_JOINT,t['joint'])
                    if joint<0:raise BackendError(f"Missing MuJoCo joint: {t['joint']}")
                    self._addresses[name].append((int(self._model.jnt_qposadr[joint]),t))
            if set(self._addresses)!=set(self.manifest.axes):raise BackendError('Mapping must contain six logical axes')
            # Do not let a different UI manifest silently exceed this model's ranges.
            for name,config in self.manifest.axes.items():
                for address,t in self._addresses[name]:
                    jid=mujoco.mj_name2id(self._model,mujoco.mjtObj.mjOBJ_JOINT,t['joint'])
                    low,high=self._model.jnt_range[jid]
                    mapped=sorted((v-t['reference_value'])*t['scale'] for v in (config.min_value,config.max_value))
                    if mapped[0]<low-1e-8 or mapped[1]>high+1e-8:raise BackendError(f'{name}: manifest exceeds MuJoCo model limits')
            self._sites={}
            for side,name in self._mapping['tcp_sites'].items():
                site=mujoco.mj_name2id(self._model,mujoco.mjtObj.mjOBJ_SITE,name)
                if site<0:raise BackendError(f'Missing TCP site: {name}')
                self._sites[side]=site
            self._state.connected=True;self._state.motion_status=MotionStatus.IDLE
            self.set_all_axes(self._state.axis_values)
            if self._show_viewer:
                import mujoco.viewer
                self._viewer=mujoco.viewer.launch_passive(self._model,self._data)
                self._viewer.cam.lookat[:]=[0,0,.25];self._viewer.cam.distance=1.8
                self._viewer.cam.azimuth=120;self._viewer.cam.elevation=-25
                self._viewer.sync()
        except Exception as exc:
            self.disconnect()
            raise ConnectionError(f'MuJoCo initialization failed: {exc}') from exc

    def disconnect(self) -> None:
        if self._viewer is not None:self._viewer.close();self._viewer=None
        self._state.connected=False;self._state.motion_status=MotionStatus.DISCONNECTED
        self._state.left_tcp_pose=TcpPose(reason='disconnected');self._state.right_tcp_pose=TcpPose(reason='disconnected')
        self._state.timestamp=now()

    def is_connected(self) -> bool:return self._state.connected

    def _sync(self):
        self._mj.mj_forward(self._model,self._data)
        for side,idx in self._sites.items():
            p=self._data.site_xpos[idx]*1000
            r=self._data.site_xmat[idx].reshape(3,3)
            pitch=math.atan2(-r[2,0],math.hypot(r[0,0],r[1,0]))
            if abs(math.cos(pitch))<1e-8:
                roll=0.;yaw=math.atan2(-r[0,1],r[1,1])
            else:roll=math.atan2(r[2,1],r[2,2]);yaw=math.atan2(r[1,0],r[0,0])
            setattr(self._state,f'{side}_tcp_pose',TcpPose(True,None,*map(float,p),*map(math.degrees,(roll,pitch,yaw))))
        self._state.timestamp=now()
        if self._viewer is not None and self._viewer.is_running():self._viewer.sync()

    def get_state(self) -> RobotState:
        if self.is_connected() and self._viewer is not None:
            # Controller's single worker owns simulation state; viewer edits are not control commands.
            for name,targets in self._addresses.items():
                for address,t in targets:self._data.qpos[address]=(self._state.axis_values[name]-t['reference_value'])*t['scale']
            self._sync()
        return self._state.snapshot()

    def _validate(self,name,value):
        if not isinstance(name,str) or name not in self.manifest.axes:raise ValidationError('Unknown axis')
        number(value);c=self.manifest.axes[name]
        if not c.min_value<=value<=c.max_value:raise AxisLimitError(f'{name}: {value} outside [{c.min_value},{c.max_value}] {c.unit}')

    def set_axis(self, axis_name: str, value: float) -> None:
        self._require();self._validate(axis_name,value)
        target=self._state.axis_values.copy();target[axis_name]=value;self.set_all_axes(target)

    def set_all_axes(self, values: dict[str,float]) -> None:
        self._require();axes(values)
        for n,v in values.items():self._validate(n,v)
        lock=self._viewer.lock() if self._viewer is not None else __import__('contextlib').nullcontext()
        with lock:
            for name,value in values.items():
                for address,t in self._addresses[name]:self._data.qpos[address]=(value-t['reference_value'])*t['scale']
            self._state.axis_values=values.copy()
        self._sync()

    def set_speed(self, percent: float) -> None:
        self._require();number(percent)
        if not 0<=percent<=100:raise ValidationError('Speed outside 0–100')
        self._state.speed_percent=percent;self._state.timestamp=now()

    def get_tcp_pose(self, side: str) -> TcpPose:
        if not isinstance(side,str) or side not in ('left','right'):raise ValidationError('Invalid TCP side')
        return deepcopy(getattr(self._state,f'{side}_tcp_pose'))

    def home(self) -> None:self.set_all_axes({n:c.home_value for n,c in self.manifest.axes.items()})
