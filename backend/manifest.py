"""Manifest V1: strict structural and semantic checks, no RoboDK dependency."""
from dataclasses import dataclass
from pathlib import Path
from typing import Any
import json
from .models import AxisConfig, AXES, number, text
from .exceptions import ManifestError


def _object(value: Any, keys: set[str], context: str) -> dict:
    if not isinstance(value, dict):
        raise ManifestError(f'{context}: expected object')
    if set(value) != keys:
        raise ManifestError(f'{context}: missing {sorted(keys-set(value))}, unknown {sorted(set(value)-keys)}')
    return value


def _name(value: Any, context: str, *, real: bool) -> None:
    text(value, context)
    markers = ('TODO', 'TBD', '待填写', '待确认') + (('DEMO_ONLY',) if real else ())
    if any(marker in value.upper() for marker in markers):
        raise ManifestError(f'{context}: unresolved or demo name: {value}')


def _mapping(target: dict, context: str, *, real: bool) -> None:
    _name(target['item_name'], f'{context}.item_name', real=real)
    number(target['direction']); number(target['scale'])
    if target['direction'] not in (-1, 1):
        raise ManifestError(f'{context}.direction: expected -1 or 1')
    if target['scale'] <= 0:
        raise ManifestError(f'{context}.scale: expected positive nonzero magnitude; use direction for sign')


def _validate(data: Any, *, for_real: bool = False) -> dict[str, AxisConfig]:
    d = _object(data, {'schema_version', 'purpose', 'station', 'axes', 'tcp_frames'}, 'manifest')
    if type(d['schema_version']) is not int or d['schema_version'] != 1:
        raise ManifestError('Unsupported schema_version; expected integer 1')
    if d['purpose'] not in ('REAL', 'DEMO_ONLY'):
        raise ManifestError('purpose must be REAL or DEMO_ONLY')
    real = d['purpose'] == 'REAL'
    if for_real and not real:
        raise ManifestError('DEMO_ONLY cannot control RoboDK')
    station = _object(d['station'], {'file', 'simulation_only'}, 'station')
    if station['simulation_only'] is not True:
        raise ManifestError('station.simulation_only must be true')
    if station['file'] is not None:
        _name(station['file'], 'station.file', real=real)
    elif real:
        raise ManifestError('REAL station.file must be configured')
    axis_data = _object(d['axes'], set(AXES), 'axes')
    configs = {}
    frame_owners: set[str] = set()
    joint_owners: set[tuple[str, int]] = set()
    for name, a in axis_data.items():
        _object(a, {'label', 'motion_type', 'unit', 'min_value', 'max_value', 'home_value', 'control'}, name)
        _name(a['label'], f'{name}.label', real=real)
        config = AxisConfig(name, a['label'], a['motion_type'], a['unit'], a['min_value'], a['max_value'], a['home_value'], a['control'])
        configs[name] = config
        c = a['control']
        if not isinstance(c, dict): raise ManifestError(f'{name}.control must be an object')
        mode = c.get('mode')
        if mode == 'frame_pose':
            _object(c, {'mode', 'reference_value', 'reference_pose_rule', 'targets'}, f'{name}.control')
            if c['reference_pose_rule'] != 'explicit':
                raise ManifestError(f'{name}: only explicit fixed baselines are supported in V1')
            if not isinstance(c['targets'], list) or not c['targets']:
                raise ManifestError(f'{name}: nonempty targets required')
            for i, t in enumerate(c['targets']):
                context = f'{name}.targets[{i}]'
                _object(t, {'item_name', 'motion_type', 'axis_local', 'direction', 'scale', 'reference_pose'}, context)
                _mapping(t, context, real=real)
                if t['item_name'] in frame_owners:
                    raise ManifestError(f'{context}: Frame already controlled by another target')
                frame_owners.add(t['item_name'])
                expected = 'rotation' if a['motion_type'] == 'revolute' else 'translation'
                if t['motion_type'] != expected or t['axis_local'] not in ('x', 'y', 'z'):
                    raise ManifestError(f'{context}: invalid motion_type or axis_local')
                if not isinstance(t['reference_pose'], list) or len(t['reference_pose']) != 6:
                    raise ManifestError(f'{context}: reference_pose must contain six numbers')
                for v in t['reference_pose']: number(v)
        elif mode == 'mechanism_joint':
            _object(c, {'mode', 'reference_value', 'item_name', 'joint_index', 'direction', 'scale'}, f'{name}.control')
            _mapping(c, name, real=real)
            if type(c['joint_index']) is not int or c['joint_index'] < 0:
                raise ManifestError(f'{name}: joint_index must be a nonnegative integer (zero based)')
            key = (c['item_name'], c['joint_index'])
            if key in joint_owners: raise ManifestError(f'{name}: joint already controlled')
            joint_owners.add(key)
        else:
            raise ManifestError(f'{name}: unsupported control mode {mode!r}')
        number(c['reference_value'])
    tcp = _object(d['tcp_frames'], {'left', 'right'}, 'tcp_frames')
    for side, value in tcp.items():
        if value is not None: _name(value, f'tcp_frames.{side}', real=real)
    return configs


@dataclass
class StationManifest:
    data: dict
    axes: dict[str, AxisConfig]

    def require_real(self) -> None:
        """Revalidate before real simulator use, including any intervening edits."""
        try:
            _validate(self.data, for_real=True)
        except (ValueError, TypeError) as exc:
            raise ManifestError(f'Invalid REAL manifest: {exc}') from exc


def unique(pairs: list[tuple[str, Any]]) -> dict:
    """Reject duplicate fields at every JSON object level."""
    out = {}
    for k, v in pairs:
        if k in out: raise ManifestError(f'Duplicate key: {k}')
        out[k] = v
    return out


def _reject_constant(value: str) -> None:
    raise ManifestError(f'Nonstandard JSON number: {value}')


def load_manifest(path: str | Path, *, for_real: bool = False) -> StationManifest:
    """Load a runnable V1 config; templates fail, null TCPs are permitted.

    Relative station paths are resolved by the future adapter against this file's
    parent directory. Station existence and Item types are checked on connect.
    """
    try:
        d = json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=unique, parse_constant=_reject_constant)
        return StationManifest(d, _validate(d, for_real=for_real))
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        raise ManifestError(f'Invalid manifest {path}: {exc}') from exc
