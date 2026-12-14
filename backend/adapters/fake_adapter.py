"""Deterministic logical-axis simulator; no geometry or physical-device access."""
from copy import deepcopy
import logging
from threading import RLock

from .base_adapter import BaseAdapter
from ..exceptions import AxisLimitError, ConnectionError, ValidationError
from ..manifest import StationManifest
from ..models import MotionStatus, RobotState, TcpPose, axes, now, number

logger = logging.getLogger(__name__)


class FakeAdapter(BaseAdapter):
    """Maintain instant, atomic logical state from an already validated manifest.

    The caller supplies load_manifest(path). Config is privately copied so later
    edits cannot change limits or homes. Frame names alone provide no TCP geometry.
    Speed is a stored parameter; interpolation belongs to the future motion engine.
    """

    def __init__(self, manifest: StationManifest) -> None:
        if not isinstance(manifest, StationManifest):
            raise ValidationError('FakeAdapter requires load_manifest(path) result')
        self._configs = deepcopy(manifest.axes)
        self._tcp_frames = deepcopy(manifest.data['tcp_frames'])
        self._lock = RLock()
        self._state = RobotState(
            axis_values={name: config.home_value for name, config in self._configs.items()},
            left_tcp_pose=TcpPose(reason='disconnected'),
            right_tcp_pose=TcpPose(reason='disconnected'),
        )

    def _require_connection(self) -> None:
        if not self._state.connected:
            raise ConnectionError('FakeAdapter is disconnected; call connect() first')

    def _validate_axis(self, axis_name: str, value: float) -> None:
        if not isinstance(axis_name, str) or axis_name not in self._configs:
            raise ValidationError(f'Unknown logical axis: {axis_name!r}; expected J1–J6')
        number(value)
        config = self._configs[axis_name]
        if not config.min_value <= value <= config.max_value:
            raise AxisLimitError(
                f'{axis_name}: {value} outside [{config.min_value}, '
                f'{config.max_value}] {config.unit}'
            )

    def _refresh_tcp(self) -> None:
        for side in ('left', 'right'):
            reason = ('disconnected' if not self._state.connected else
                      'not_configured' if self._tcp_frames[side] is None else
                      'simulation_pose_unavailable')
            setattr(self._state, f'{side}_tcp_pose', TcpPose(reason=reason))

    def connect(self) -> None:
        """Connect in memory; repeated calls preserve all existing state."""
        with self._lock:
            if self._state.connected:
                return
            self._state.connected = True
            self._state.motion_status = MotionStatus.IDLE
            self._refresh_tcp()
            self._state.timestamp = now()
            logger.info('Connected to FakeAdapter (logical simulation only)')

    def disconnect(self) -> None:
        """Disconnect without changing axes or speed; safe to repeat."""
        with self._lock:
            if not self._state.connected:
                return
            self._state.connected = False
            self._state.motion_status = MotionStatus.DISCONNECTED
            self._refresh_tcp()
            self._state.timestamp = now()
            logger.info('Disconnected from FakeAdapter')

    def is_connected(self) -> bool:
        """Return cached connection state."""
        with self._lock:
            return self._state.connected

    def get_state(self) -> RobotState:
        """Copy the entire state while holding the same lock as writers."""
        with self._lock:
            return self._state.snapshot()

    def set_axis(self, axis_name: str, value: float) -> None:
        """Immediately update one axis; invalid commands leave state untouched."""
        with self._lock:
            self._require_connection()
            self._validate_axis(axis_name, value)
            self._state.axis_values[axis_name] = value
            self._state.timestamp = now()

    def set_all_axes(self, values: dict[str, float]) -> None:
        """Validate a private input copy completely before atomic replacement."""
        with self._lock:
            self._require_connection()
            if not isinstance(values, dict):
                raise ValidationError('values must be a complete six-axis dict')
            target = values.copy()
            axes(target)
            for name, value in target.items():
                self._validate_axis(name, value)
            self._state.axis_values = target
            self._state.timestamp = now()

    def set_speed(self, percent: float) -> None:
        """Store a finite 0–100 multiplier, without moving or pausing axes."""
        with self._lock:
            self._require_connection()
            number(percent)
            if not 0 <= percent <= 100:
                raise ValidationError('Speed must be within 0–100 percent')
            self._state.speed_percent = percent
            self._state.timestamp = now()

    def get_tcp_pose(self, side: str) -> TcpPose:
        """Return an isolated unavailable pose; no forward kinematics are assumed."""
        if not isinstance(side, str) or side not in ('left', 'right'):
            raise ValidationError('TCP side must be left or right')
        with self._lock:
            return deepcopy(getattr(self._state, f'{side}_tcp_pose'))

    def home(self) -> None:
        """Restore each configured home, preserving speed and connection."""
        with self._lock:
            self.set_all_axes({name: c.home_value for name, c in self._configs.items()})
