"""Qt-independent asynchronous controller foundation (V1.0 basic commands)."""
from copy import deepcopy
import logging
from pathlib import Path
from queue import Empty, Queue
from threading import Lock, Thread
from time import monotonic
import json
from uuid import uuid4

from .adapters.base_adapter import BaseAdapter
from .exceptions import AxisLimitError, BackendError, ConnectionError, ValidationError, MotionError
from .manifest import load_manifest
from .models import AXES, CommandResult, ControllerEvent, MotionStatus, RobotState, TcpPose, TeachPoint, axes, now, number, text

from .services.motion_engine import MotionEngine
from .services.trajectory_manager import TrajectoryManager

logger = logging.getLogger(__name__)


class RobotController:
    """Serialize adapter access on one worker; reads only access locked cache.

    Call close() at application shutdown. All accepted commands produce exactly
    one command_completed/error terminal event. Motion advances on this worker;
    no second thread may write adapter state.
    """

    def __init__(self, adapter: BaseAdapter, manifest_path: str | Path) -> None:
        self._manifest_source = Path(manifest_path).resolve()
        self._manifest = load_manifest(manifest_path)
        self._adapter = adapter
        self._lock = Lock()
        self._state = RobotState({n: c.home_value for n, c in self._manifest.axes.items()})
        self._events: Queue[ControllerEvent] = Queue()
        self._commands: Queue = Queue()
        settings = json.loads((Path(__file__).resolve().parents[1] / 'config/motion_settings.json').read_text(encoding='utf-8'))
        self._segment_duration = settings['segment_duration_seconds']
        self._frequency = settings['update_frequency_hz']
        number(self._segment_duration); number(self._frequency)
        if self._segment_duration <= 0 or self._frequency <= 0:
            raise ValidationError('Invalid motion settings')
        self._trajectory = TrajectoryManager(self._manifest)
        self._controls = Queue()
        self._play = None
        self._playing = False
        self._closed = False
        self._worker = Thread(target=self._run, name='RobotController-worker', daemon=False)
        self._worker.start()

    def _emit(self, kind: str, message: str, command_id: str | None, **data) -> None:
        self._events.put(ControllerEvent(kind, message, data={'command_id': command_id, **data}))

    def _accept(self, name: str, *args) -> CommandResult:
        with self._lock:
            command_id = uuid4().hex
            if self._closed:
                return CommandResult(False, 'Controller is closed', command_id)
            if self._playing and name in ('play', 'set_axis', 'set_all_axes', 'jog', 'home', 'delete', 'load'):
                raise MotionError('Operation forbidden during trajectory playback')
            if name == 'play': self._playing = True
            queue = self._controls if name in ('pause', 'resume', 'stop', 'disconnect') else self._commands
            queue.put((command_id, name, deepcopy(args)))
        return CommandResult(True, 'Command accepted', command_id)

    def _connected(self) -> None:
        if not self.is_connected():
            raise ConnectionError('Controller is disconnected')

    def _axis(self, axis: str, value: float) -> None:
        if not isinstance(axis, str) or axis not in AXES:
            raise ValidationError(f'Unknown logical axis: {axis!r}')
        number(value)
        c = self._manifest.axes[axis]
        if not c.min_value <= value <= c.max_value:
            raise AxisLimitError(f'{axis}: {value} outside [{c.min_value}, {c.max_value}] {c.unit}')

    def connect(self) -> CommandResult:
        """Accept asynchronous simulator connection."""
        return self._accept('connect')

    def disconnect(self) -> CommandResult:
        """Accept asynchronous disconnect."""
        return self._accept('disconnect')

    def is_connected(self) -> bool:
        """Return cached connection state without adapter calls."""
        with self._lock:
            return self._state.connected

    def get_state(self) -> RobotState:
        """Return a deeply isolated cached snapshot."""
        with self._lock:
            return self._state.snapshot()

    def set_axis(self, axis: str, value: float) -> CommandResult:
        """Validate and accept a logical single-axis command."""
        self._connected(); self._axis(axis, value)
        return self._accept('set_axis', axis, value)

    def set_all_axes(self, values: dict[str, float]) -> CommandResult:
        """Validate all six axes before accepting a batch command."""
        self._connected(); axes(values)
        target = values.copy()
        for axis, value in target.items(): self._axis(axis, value)
        return self._accept('set_all_axes', target)

    def jog(self, axis: str, direction: int, step: float) -> CommandResult:
        """Jog from the worker's latest state, preserving queued jog increments."""
        self._connected(); number(step)
        if type(direction) is not int or direction not in (-1, 1) or step <= 0:
            raise ValidationError('Jog requires direction ±1 and positive finite step')
        state = self.get_state()
        if not isinstance(axis, str) or axis not in AXES:
            raise ValidationError('Unknown logical axis')
        self._axis(axis, state.axis_values[axis] + direction * step)
        return self._accept('jog', axis, direction, step)

    def home(self) -> CommandResult:
        """Accept configured home motion."""
        self._connected()
        return self._accept('home')

    def set_speed(self, percent: float) -> CommandResult:
        """Accept speed in finite 0–100 percent, without truncation."""
        self._connected(); number(percent)
        if not 0 <= percent <= 100: raise ValidationError('Speed outside 0–100')
        return self._accept('set_speed', percent)

    def get_tcp_pose(self, side: str) -> TcpPose:
        """Return cached world TCP or explicit unavailable state."""
        if not isinstance(side, str) or side not in ('left', 'right'):
            raise ValidationError('TCP side must be left or right')
        return getattr(self.get_state(), f'{side}_tcp_pose')

    def poll_events(self) -> list[ControllerEvent]:
        """Drain available events without blocking."""
        events = []
        while True:
            try: events.append(self._events.get_nowait())
            except Empty: return events

    def _publish(self) -> None:
        state = self._adapter.get_state()
        trajectory = self._trajectory.snapshot()
        state.current_program = trajectory.name
        if self._play:
            state.motion_status = MotionStatus.PAUSED if self._play['paused'] else MotionStatus.MOVING
            state.current_point = self._play['points'][self._play['index']].name
        with self._lock: self._state = state.snapshot()

    def _finish(self, outcome: str) -> None:
        if not self._play: return
        command_id = self._play['id']
        self._play = None
        with self._lock: self._playing = False
        self._publish()
        self._emit('motion_finished' if outcome == 'finished' else 'motion_stopped', outcome, command_id)
        self._emit('command_completed', 'play', command_id, outcome=outcome)

    def _tick(self) -> None:
        play = self._play
        if not play: return
        current = monotonic()
        dt = current - play['last']
        play['last'] = current
        if play['paused']: return
        speed = self.get_state().speed_percent
        engine = play['engine']
        if not engine.finished:
            values = engine.advance(dt, speed)
            self._adapter.set_all_axes(values)
            self._publish()
            self._emit('state_updated', 'Interpolation', play['id'])
            return
        play['dwell'] += dt * speed / 100
        point = play['points'][play['index']]
        if play['dwell'] < point.dwell_time: return
        play['index'] += 1
        self._emit('motion_progress', 'Point reached', play['id'], current=play['index'], total=len(play['points']))
        if play['index'] == len(play['points']):
            self._finish('finished'); return
        play['engine'] = MotionEngine(self.get_state().axis_values,
                                      play['points'][play['index']].axis_values, self._segment_duration)
        play['dwell'] = 0
        self._publish()

    def _execute(self, command_id: str, name: str, args: tuple) -> bool:
        if self._play and name in ('set_axis','set_all_axes','jog','home','delete','load','play'):
            raise MotionError('Operation forbidden during trajectory playback')
        if name == 'play':
            if not self._adapter.is_connected(): raise ConnectionError('Disconnected')
            points = self._trajectory.snapshot().points
            if not points: raise ValidationError('Cannot play an empty program')
            for p in points: self._trajectory.validate_values(p.axis_values)
            self._play = dict(id=command_id,points=points,index=0,paused=False,dwell=0,last=monotonic(),
                              engine=MotionEngine(self.get_state().axis_values,points[0].axis_values,self._segment_duration))
            self._emit('motion_started','play',command_id)
            return False
        if name in ('pause','resume'):
            if not self._play or self._play['paused'] != (name == 'resume'):
                raise MotionError('Invalid pause/resume state')
            self._play['paused'] = name == 'pause'
            self._play['last'] = monotonic()
            self._emit('motion_paused' if name == 'pause' else 'motion_resumed', name, self._play['id'])
        elif name == 'stop': self._finish('stopped')
        elif name == 'record':
            if not self._adapter.is_connected(): raise ConnectionError('Disconnected')
            self._trajectory.record(TeachPoint(args[0],self.get_state().axis_values))
            self._emit('point_recorded',args[0],command_id)
        elif name == 'delete': self._trajectory.delete(args[0])
        elif name == 'save':
            self._trajectory.save(args[0]); self._emit('program_saved',str(args[0]),command_id)
        elif name == 'load': self._trajectory.load(args[0])
        elif name == 'jog':
            axis,direction,step=args
            target=self._adapter.get_state().axis_values[axis]+direction*step
            self._axis(axis,target);self._adapter.set_axis(axis,target)
        else:
            if name == 'disconnect': self._finish('stopped')
            getattr(self._adapter,name)(*args)
        return True

    def _run(self) -> None:
        try:
            while True:
                try:
                    command = self._controls.get_nowait()
                except Empty:
                    try: command = self._commands.get(timeout=1/self._frequency)
                    except Empty: command = 'tick'
                if command is None:
                    self._finish('stopped')
                    break
                if command == 'tick':
                    try: self._tick()
                    except Exception as exc:
                        logger.exception('Motion failed')
                        play_id = self._play['id'] if self._play else None
                        self._play = None
                        with self._lock:
                            self._playing = False
                            self._state.motion_status = MotionStatus.ERROR
                        self._emit('error',str(exc),play_id,error_type=type(exc).__name__)
                    continue
                command_id,name,args=command
                try:
                    complete=self._execute(command_id,name,args)
                    self._publish()
                    if name in ('connect','disconnect'):
                        self._emit('connected' if self.is_connected() else 'disconnected',name,command_id)
                    self._emit('state_updated','State refreshed',command_id)
                    if complete:self._emit('command_completed',name,command_id)
                except Exception as exc:
                    logger.exception('Backend command %s failed',name)
                    if name == 'play':
                        with self._lock: self._playing = False
                    with self._lock:
                        if not self._play: self._state.motion_status=MotionStatus.ERROR
                        self._state.timestamp=now()
                        if name == 'connect': self._state.connected=False
                    self._emit('error',str(exc),command_id,error_type=type(exc).__name__)
                # Commands must not starve the interpolation clock.
                try: self._tick()
                except Exception as exc:
                    logger.exception('Motion failed')
                    play_id=self._play['id'] if self._play else None
                    self._play=None
                    with self._lock:
                        self._playing=False
                        self._state.motion_status=MotionStatus.ERROR
                    self._emit('error',str(exc),play_id,error_type=type(exc).__name__)
        finally:
            try:
                self._adapter.disconnect()
                self._publish()
            except Exception as exc:
                logger.exception('Adapter shutdown failed')
                self._emit('error',str(exc),None,error_type=type(exc).__name__)

    def close(self, timeout: float = 5.0) -> None:
        """Drain accepted commands, disconnect and join worker; raise on timeout."""
        with self._lock:
            if not self._closed:
                self._closed = True
                self._commands.put(None)
        self._worker.join(timeout)
        if self._worker.is_alive():
            raise BackendError('Controller worker did not exit before shutdown timeout')

    def record_point(self, name: str) -> CommandResult:
        self._connected(); text(name,'point name')
        return self._accept('record',name)

    def delete_point(self, point_name: str) -> CommandResult:
        text(point_name,'point name')
        return self._accept('delete',point_name)

    def get_points(self) -> list[TeachPoint]:
        return self._trajectory.snapshot().points

    def play_trajectory(self) -> CommandResult:
        self._connected()
        if not self.get_points(): raise ValidationError('Cannot play an empty program')
        return self._accept('play')

    def pause_trajectory(self) -> CommandResult:
        return self._accept('pause')

    def resume_trajectory(self) -> CommandResult:
        return self._accept('resume')

    def stop_trajectory(self) -> CommandResult:
        return self._accept('stop')

    def save_program(self, path: str | Path) -> CommandResult:
        if not isinstance(path,(str,Path)) or not str(path).strip(): raise ValidationError('Path required')
        return self._accept('save',str(path))

    def load_program(self, path: str | Path) -> CommandResult:
        if not isinstance(path,(str,Path)) or not str(path).strip(): raise ValidationError('Path required')
        return self._accept('load',str(path))
