"""Pure time-driven six-axis interpolation; no threads or adapter ownership."""
from copy import deepcopy
from ..models import axes, number
from ..exceptions import MotionError, ValidationError


class MotionEngine:
    """A worker advances active time; pause preserves progress, speed zero freezes it."""
    def __init__(self, start: dict[str, float], target: dict[str, float], duration: float):
        axes(start); axes(target); number(duration)
        if duration <= 0: raise ValidationError('Motion duration must be positive')
        self.start = deepcopy(start)
        self.target = deepcopy(target)
        self.duration = duration
        self.elapsed = 0.0
        self.paused = False
        self.stopped = False

    @property
    def finished(self) -> bool:
        return self.elapsed >= self.duration

    def advance(self, seconds: float, speed_percent: float = 100) -> dict[str, float]:
        number(seconds); number(speed_percent)
        if seconds < 0 or not 0 <= speed_percent <= 100:
            raise ValidationError('Invalid elapsed time or speed')
        if not self.paused and not self.stopped:
            self.elapsed = min(self.duration, self.elapsed + seconds * speed_percent / 100)
        ratio = self.elapsed / self.duration
        return {n: self.start[n] + (self.target[n]-self.start[n])*ratio for n in self.start}

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        if self.stopped: raise MotionError('Stopped motion cannot resume')
        self.paused = False

    def stop(self) -> None:
        self.stopped = True
