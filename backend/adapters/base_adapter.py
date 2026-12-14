"""Worker-only blocking interface, never called on the UI thread.

connect/disconnect are idempotent and allowed in all connection states.
is_connected returns cached connectivity. get_state returns an isolated cached
snapshot even when disconnected. get_tcp_pose accepts left/right, returns cached
TcpPose (unavailable after disconnect), and raises ValidationError on bad side.
All mutation methods other than connect/disconnect require a connection.
Validate every value before mutation; never clamp. Units are logical deg/mm or
configured gripper percent; all conversion is adapter-owned. set_all_axes requires
exactly J1–J6. set_speed accepts finite 0–100, zero halts time advancement.

Raises ConnectionError for disconnected mutation/connection failure,
ValidationError for malformed input, AxisLimitError for out-of-range values,
and BackendError for API failures. API failures must be surfaced, not swallowed;
a multi-Item API failure may partially apply and must put later controller state
in ERROR. All RoboDK operations belong to one worker and simulation mode only.
"""
from abc import ABC, abstractmethod
from ..models import RobotState, TcpPose


class BaseAdapter(ABC):
    @abstractmethod
    def connect(self) -> None:
        """Connect simulation, validate station and fixed baselines."""

    @abstractmethod
    def disconnect(self) -> None:
        """Release simulation connection; safe to repeat."""

    @abstractmethod
    def is_connected(self) -> bool:
        """Return connection state without modifying the station."""

    @abstractmethod
    def get_state(self) -> RobotState:
        """Return an independent cached state snapshot."""

    @abstractmethod
    def set_axis(self, axis_name: str, value: float) -> None:
        """Set one logical axis, rejecting invalid names and limits."""

    @abstractmethod
    def set_all_axes(self, values: dict[str, float]) -> None:
        """Validate complete logical state before sending any updates."""

    @abstractmethod
    def set_speed(self, percent: float) -> None:
        """Set simulation speed multiplier in 0–100 percent."""

    @abstractmethod
    def get_tcp_pose(self, side: str) -> TcpPose:
        """Return left/right cached world TCP, mm and XYZ fixed-axis degrees."""

    @abstractmethod
    def home(self) -> None:
        """Set six axes to manifest home values through normal validation."""
