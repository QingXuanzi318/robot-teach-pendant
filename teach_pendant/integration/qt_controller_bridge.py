"""Qt-only adaptation of member C's UI protocol to the V1 backend."""
from PySide6.QtCore import QObject, QTimer, Signal
from backend.exceptions import BackendError
from backend.manifest import StationManifest
from backend.models import AXES
from backend.robot_controller import RobotController
from teach_pendant.ui.mock_controller import PICK_POINTS, PLACE_POINTS


class QtControllerBridge(QObject):
    state_changed = Signal(dict)
    tcp_changed = Signal(dict)
    speed_changed = Signal(float)
    points_changed = Signal(list)
    playback_state_changed = Signal(str)
    playback_progress_changed = Signal(int, int)
    materials_changed = Signal(list)
    material_task_state_changed = Signal(str, list)
    material_task_progress_changed = Signal(int, int)
    material_task_step_changed = Signal(int, str)
    event_raised = Signal(str, str)
    backend_mode = True
    supports_trajectory = True
    source_name = 'FakeAdapter · DEMO_ONLY'

    def __init__(self, controller: RobotController, manifest: StationManifest, parent=None):
        super().__init__(parent)
        self.backend = controller
        self.device_link = False
        if manifest.data["purpose"] == "REAL":
            self.source_name = "FakeAdapter · Station参数 · 非RoboDK连接"
        self.active_tcp_side = 'left'
        self._selected_axis = 'J1'
        self.points = []
        self.playback_state = 'idle'
        self.material_task_state = 'unavailable'
        self.materials = [dict(id=f'M{i+1}',index=i,pick=dict(x=p[0],y=p[1]),
                               place=dict(x=q[0],y=q[1]),state='pending')
                          for i,(p,q) in enumerate(zip(PICK_POINTS,PLACE_POINTS))]
        self.joint_specs = []
        for name,c in manifest.axes.items():
            side = 'shared' if name in ('J1','J2') else 'left' if name in ('J3','J5') else 'right'
            self.joint_specs.append(dict(name=name,label=c.label,min=c.min_value,max=c.max_value,
                                         unit=c.unit,step=1.0,scope={'shared':'整体','left':'左端','right':'右端'}[side],scope_key=side))
        self._pending = {}
        self._inflight = set()
        self._pending_speed = None
        self._closed = False
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._refresh)
        self._timer.start()
        self._last_points = []
        QTimer.singleShot(0, self._enable_teaching)

    @property
    def joints(self): return self.backend.get_state().axis_values
    @property
    def speed(self): return self.backend.get_state().speed_percent
    @property
    def tcp(self): return self.tcp_for(self.active_tcp_side)

    def tcp_for(self, side=None):
        p=self.backend.get_tcp_pose(side or self.active_tcp_side)
        return {**{k.upper():getattr(p,k) for k in ('x','y','z','rx','ry','rz')},
                'available':p.available,'reason':p.reason}

    def state_snapshot(self):
        s=self.backend.get_state()
        return {**s.axis_values,'speed':s.speed_percent,'speed_percent':s.speed_percent,
                'connected':s.connected,'motion_status':s.motion_status.value,'tcp':self.tcp,
                'active_tcp_side':self.active_tcp_side,'playback_state':self.playback_state,
                'active_point_id':s.current_point,'material_task_state':self.material_task_state,
                'active_material_id':'','active_material_ids':[],'source':self.source_name}

    def _call(self, method, *args):
        try:
            result=method(*args)
            if not result.success:self.event_raised.emit(result.message,'danger')
            return result
        except BackendError as exc:
            self.event_raised.emit(str(exc),'danger')
            self.state_changed.emit(self.state_snapshot())
            return None

    def _refresh(self):
        for event in self.backend.poll_events():
            if event.event_type in ('command_completed','error'):
                self._inflight.discard(event.data.get('command_id'))
            if event.event_type=='error':self.event_raised.emit(event.message,'danger')
            if event.event_type=='motion_progress':
                self.playback_progress_changed.emit(event.data['current'],event.data['total'])
        status=self.backend.get_state().motion_status.value
        playback={'moving':'playing','paused':'paused'}.get(status,'idle')
        if playback != self.playback_state:
            self.playback_state=playback
            self.playback_state_changed.emit(playback)
        points=[dict(id=p.name,name=p.name,joints=p.axis_values,created_at=p.recorded_at,
                     status='已示教',dwell_time=p.dwell_time,description=p.description)
                for p in self.backend.get_points()]
        if points != self._last_points:
            self.points=points;self._last_points=points
            self.points_changed.emit(points)
        # Coalesce before backend acceptance; accepted commands are never cancelled.
        if not self._inflight and self._pending:
            pending,self._pending=self._pending,{}
            for axis,value in pending.items():
                result=self._call(self.backend.set_axis,axis,value)
                if result and result.success:self._inflight.add(result.command_id)
        if not self._inflight and self._pending_speed is not None:
            speed,self._pending_speed=self._pending_speed,None
            result=self._call(self.backend.set_speed,speed)
            if result and result.success:self._inflight.add(result.command_id)
        self._enable_teaching()
        self.state_changed.emit(self.state_snapshot())
        self.speed_changed.emit(self.speed)
        self.tcp_changed.emit(self.tcp)

    def set_joint(self, axis, value):
        self._pending[axis]=value

    def nudge_joint(self, axis, direction, multiplier=1.0):
        spec=next((s for s in self.joint_specs if s['name']==axis),None)
        if spec is None:
            self.event_raised.emit('Unknown axis','danger');return
        self._pending.pop(axis,None)
        self._call(self.backend.jog,axis,direction,spec['step']*multiplier)

    def home_all(self):
        self._pending.clear()
        self._call(self.backend.home)

    def set_speed(self, percent):self._pending_speed=percent

    def set_active_tcp_side(self, side):
        if side not in ('left','right'):return
        self.active_tcp_side=side
        self.tcp_changed.emit(self.tcp)
        self.state_changed.emit(self.state_snapshot())

    def select_axis(self, axis):
        if axis in AXES:self._selected_axis=axis

    def emergency_stop(self):
        self._pending.clear()
        self._call(self.backend.disconnect)
        self.event_raised.emit('模拟停止：已请求断开后端，无硬件急停功能','warning')

    def _unavailable(self,*args,**kwargs):
        self.event_raised.emit('待接入后端（Phase 3 / MaterialTaskManager）','warning')
        return False

    def _enable_teaching(self):
        # Integration capability wiring; member C's panel business code stays intact.
        from PySide6.QtWidgets import QApplication
        for window in QApplication.topLevelWidgets():
            if getattr(window,'controller',None) is self:
                window.teach_panel.setEnabled(True)
                window.teach_panel.setToolTip('后端示教与轨迹')
                window.teach_panel.data_source.setText(self.source_name.split(' · ')[0])
                window.teach_panel.rename_btn.setEnabled(False)
                window.teach_panel.rename_btn.setToolTip('V1.0 未定义重命名接口')

    def record_point(self,name):return self._call(self.backend.record_point,name)
    def delete_point(self,point_id):return self._call(self.backend.delete_point,point_id)
    def clear_points(self):
        for point in self.backend.get_points():self._call(self.backend.delete_point,point.name)
    def rename_point(self,*args):
        self.event_raised.emit('V1.0 未定义重命名接口；可删除后重新记录','warning')
        return False
    def start_playback(self):
        self._pending.clear()
        return self._call(self.backend.resume_trajectory if self.playback_state=='paused' else self.backend.play_trajectory)
    def pause_playback(self):return self._call(self.backend.pause_trajectory)
    def stop_playback(self,emit_event=True):return self._call(self.backend.stop_trajectory)
    def save_program(self,path):return self._call(self.backend.save_program,path)
    def load_program(self,path):return self._call(self.backend.load_program,path)
    start_material_task=stop_material_task=reset_material_task=_unavailable

    def connect_device(self, payload):
        from backend.adapters.serial_adapter import SerialAdapter, SerialConfig, WiredSerialTransport
        from backend.adapters.bluetooth_adapter import BluetoothAdapter, BluetoothConfig, ClassicSppTransport
        from backend.models import MotionStatus
        if self.backend.get_state().motion_status in (MotionStatus.MOVING,MotionStatus.PAUSED):
            raise BackendError('请先停止轨迹，再切换通信方式')
        path=self.backend._manifest_path if hasattr(self.backend,'_manifest_path') else self.backend._manifest_source
        if payload['transport']=='serial':
            config=SerialConfig(payload['port'],payload['baudrate']);config.validate()
            adapter=SerialAdapter(path,config,WiredSerialTransport())
            source=f"USB-TTL · {payload['port']} · {payload['baudrate']} · 指令缓存"
        else:
            config=BluetoothConfig(**payload);config.validate()
            adapter=BluetoothAdapter(path,config,ClassicSppTransport())
            source=f"蓝牙 SPP · {payload['port']} · 指令缓存"
        previous=self.backend
        previous.close()
        replacement=RobotController(adapter,path)
        replacement._trajectory=previous._trajectory
        self.backend=replacement
        self._pending.clear();self._inflight.clear();self._pending_speed=None
        self.device_link=True;self.source_name=source
        self.backend.connect()
        self.state_changed.emit(self.state_snapshot())

    def disconnect_device(self):
        self._pending.clear()
        return self._call(self.backend.disconnect)

    def close(self):
        if not self._closed:
            self._timer.stop();self._pending.clear()
            self.backend.close()
            self._closed=True
