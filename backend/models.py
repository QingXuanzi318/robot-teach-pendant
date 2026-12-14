"""Logical axes are independent of station items; all angles use degrees."""
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timezone
from typing import Any
from copy import deepcopy
import math
from .exceptions import ValidationError
AXES = tuple(f"J{i}" for i in range(1,7))
def now() -> str: return datetime.now(timezone.utc).isoformat()
def number(v: float) -> None:
    try:
        valid = not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v)
    except OverflowError:
        valid = False
    if not valid: raise ValidationError("Expected finite number (bool is not a number)")
def text(value: str, field_name: str, *, nonempty: bool = True) -> None:
    if not isinstance(value, str) or (nonempty and not value.strip()):
        raise ValidationError(f"{field_name} must be a {'nonempty ' if nonempty else ''}string")
def timestamp(value: str) -> None:
    text(value, 'timestamp')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValidationError('timestamp must be ISO 8601') from exc
    if parsed.utcoffset() is None: raise ValidationError('timestamp requires a timezone')
def axes(values: dict[str,float]) -> None:
    if not isinstance(values, dict) or set(values)!=set(AXES): raise ValidationError("Exactly J1–J6 required")
    for v in values.values(): number(v)
class MotionStatus(str,Enum):
    DISCONNECTED="disconnected"
    IDLE="idle"
    MOVING="moving"
    PAUSED="paused"
    ERROR="error"
@dataclass
class AxisConfig:
    name: str
    label: str
    motion_type: str
    unit: str
    min_value: float
    max_value: float
    home_value: float
    control_config: dict[str,Any]
    def __post_init__(self):
        text(self.name, 'axis name'); text(self.label, 'label')
        if self.name not in AXES: raise ValidationError("Unknown logical axis")
        expected = 'prismatic' if self.name=='J2' else 'gripper' if self.name in ('J5','J6') else 'revolute'
        if self.motion_type!=expected: raise ValidationError("Incorrect axis motion type")
        if self.unit not in ({'deg'} if expected=='revolute' else {'mm'} if expected=='prismatic' else {'mm','percent'}): raise ValidationError("Invalid unit")
        for v in (self.min_value,self.max_value,self.home_value): number(v)
        if not self.min_value < self.max_value or not self.min_value<=self.home_value<=self.max_value: raise ValidationError("Invalid range or home")
        if self.unit == 'percent' and not 0 <= self.min_value < self.max_value <= 100:
            raise ValidationError('Percent gripper limits must be within 0–100')
        if not isinstance(self.control_config, dict): raise ValidationError('control_config must be a dict')
        self.control_config = deepcopy(self.control_config)
@dataclass
class TcpPose:
    available: bool=False
    reason: str|None=None
    x: float|None=None
    y: float|None=None
    z: float|None=None
    rx: float|None=None
    ry: float|None=None
    rz: float|None=None
    reference_frame: str="station_world"
    def __post_init__(self):
        if type(self.available) is not bool: raise ValidationError('available must be bool')
        if self.reference_frame != 'station_world': raise ValidationError('TCP reference must be station_world')
        values=(self.x,self.y,self.z,self.rx,self.ry,self.rz)
        if self.available:
            if self.reason is not None: raise ValidationError('Available TCP must have reason=None')
            for v in values: number(v)
        else:
            if any(v is not None for v in values): raise ValidationError("Unavailable TCP cannot contain coordinates")
            if self.reason is None: self.reason = 'not_configured'
            text(self.reason, 'unavailable TCP reason')
@dataclass
class RobotState:
    axis_values: dict[str,float]
    speed_percent: float=100
    connected: bool=False
    motion_status: MotionStatus=MotionStatus.DISCONNECTED
    current_program: str|None=None
    current_point: str|None=None
    timestamp: str=field(default_factory=now)
    left_tcp_pose: TcpPose=field(default_factory=TcpPose)
    right_tcp_pose: TcpPose=field(default_factory=TcpPose)
    def __post_init__(self):
        axes(self.axis_values); number(self.speed_percent)
        if not 0<=self.speed_percent<=100: raise ValidationError("Speed outside 0–100")
        try:
            self.motion_status=MotionStatus(self.motion_status)
        except (ValueError, TypeError) as exc:
            raise ValidationError('Invalid motion_status') from exc
        if type(self.connected) is not bool: raise ValidationError('connected must be bool')
        for value in (self.current_program, self.current_point):
            if value is not None: text(value, 'current program/point')
        timestamp(self.timestamp)
        if not isinstance(self.left_tcp_pose, TcpPose) or not isinstance(self.right_tcp_pose, TcpPose):
            raise ValidationError('TCP fields must be TcpPose')
        self.axis_values = deepcopy(self.axis_values)
        self.left_tcp_pose = deepcopy(self.left_tcp_pose)
        self.right_tcp_pose = deepcopy(self.right_tcp_pose)

    def snapshot(self) -> 'RobotState':
        """Return an isolated copy; the owning controller must hold its state lock."""
        return deepcopy(self)
@dataclass
class TeachPoint:
    name: str
    axis_values: dict[str,float]
    dwell_time: float=0
    description: str=""
    recorded_at: str=field(default_factory=now)
    def __post_init__(self):
        text(self.name, 'point name'); text(self.description, 'description', nonempty=False)
        axes(self.axis_values); number(self.dwell_time)
        if self.dwell_time<0: raise ValidationError("Negative dwell")
        timestamp(self.recorded_at)
        self.axis_values = deepcopy(self.axis_values)
@dataclass
class Trajectory:
    name: str
    points: list[TeachPoint]=field(default_factory=list)
    created_at: str=field(default_factory=now)
    schema_version: int=1
    description: str=""
    def __post_init__(self):
        text(self.name, 'trajectory name'); text(self.description, 'description', nonempty=False)
        timestamp(self.created_at)
        if type(self.schema_version)!=int or self.schema_version!=1: raise ValidationError("Invalid trajectory")
        if not isinstance(self.points, list): raise ValidationError('points must be a list')
        if any(not isinstance(p,TeachPoint) for p in self.points) or len({p.name for p in self.points})!=len(self.points): raise ValidationError("Invalid or duplicate points")
        self.points = deepcopy(self.points)
@dataclass
class CommandResult:
    success: bool
    message: str
    command_id: str
    def __post_init__(self):
        if type(self.success) is not bool: raise ValidationError('success must be bool')
        text(self.message, 'message', nonempty=False); text(self.command_id, 'command_id')
@dataclass
class ControllerEvent:
    event_type: str
    message: str
    timestamp: str=field(default_factory=now)
    data: dict[str,Any]=field(default_factory=dict)
    def __post_init__(self):
        text(self.event_type, 'event_type'); text(self.message, 'message', nonempty=False)
        timestamp(self.timestamp)
        if not isinstance(self.data, dict): raise ValidationError('event data must be a dict')
        self.data = deepcopy(self.data)
