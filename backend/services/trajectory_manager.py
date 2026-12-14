"""Validated teaching storage and atomic JSON persistence."""
from copy import deepcopy
from dataclasses import asdict
import json
import os
from pathlib import Path
import tempfile
from threading import RLock
from ..exceptions import AxisLimitError, ValidationError
from ..manifest import StationManifest, unique
from ..models import TeachPoint, Trajectory, axes


class TrajectoryManager:
    def __init__(self, manifest: StationManifest):
        self._configs = deepcopy(manifest.axes)
        self._trajectory = Trajectory('Untitled')
        self._lock = RLock()

    def validate_values(self, values: dict[str, float]) -> None:
        axes(values)
        for name, value in values.items():
            c = self._configs[name]
            if not c.min_value <= value <= c.max_value:
                raise AxisLimitError(f'{name}: {value} outside limits')

    def snapshot(self) -> Trajectory:
        with self._lock: return deepcopy(self._trajectory)

    def record(self, point: TeachPoint) -> None:
        point = TeachPoint(**asdict(point))
        self.validate_values(point.axis_values)
        with self._lock:
            if any(p.name == point.name for p in self._trajectory.points):
                raise ValidationError(f'Duplicate point: {point.name}')
            self._trajectory.points.append(point)

    def delete(self, name: str) -> None:
        with self._lock:
            if not any(p.name == name for p in self._trajectory.points):
                raise ValidationError(f'Unknown point: {name}')
            self._trajectory.points = [p for p in self._trajectory.points if p.name != name]

    def save(self, path: str | Path) -> None:
        trajectory = self.snapshot()
        for p in trajectory.points: self.validate_values(p.axis_values)
        payload = asdict(trajectory)
        payload['program_name'] = payload.pop('name')
        payload['axis_units'] = {n:c.unit for n,c in self._configs.items()}
        target = Path(path)
        temp = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=target.parent,
                                             prefix=f'.{target.name}.', suffix='.tmp', delete=False) as stream:
                temp = stream.name
                json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
                stream.flush(); os.fsync(stream.fileno())
            os.replace(temp, target)
        finally:
            if temp and os.path.exists(temp): os.unlink(temp)

    def load(self, path: str | Path) -> None:
        def reject(value): raise ValidationError(f'Invalid JSON number: {value}')
        try:
            data = json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique, parse_constant=reject)
            if not isinstance(data,dict) or set(data)-{'schema_version','program_name','points','created_at','description','axis_units'}:
                raise ValidationError('Expected backend trajectory format, not UI Mock program')
            if type(data['schema_version']) is not int or data['schema_version'] != 1:
                raise ValidationError('Unsupported program schema_version')
            if 'axis_units' in data and data['axis_units'] != {n:c.unit for n,c in self._configs.items()}:
                raise ValidationError('Program units do not match manifest')
            if not isinstance(data['points'],list): raise ValidationError('points must be a list')
            points = [TeachPoint(**p) for p in data['points']]
            trajectory = Trajectory(data['program_name'], points,
                                    **{k:data[k] for k in ('created_at','description') if k in data})
            for p in points: self.validate_values(p.axis_values)
        except (KeyError, TypeError, ValueError) as exc:
            raise ValidationError(f'Invalid program: {exc}') from exc
        with self._lock: self._trajectory = trajectory
