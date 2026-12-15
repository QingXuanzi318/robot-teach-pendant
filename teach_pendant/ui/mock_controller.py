"""UI-independent mock controller for the teach pendant.

The UI only talks to this object.  A real backend can expose the same public
methods/signals and replace ``MockController`` without changing any widgets.
"""

from __future__ import annotations

import json
import math
import time
import uuid
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal


JOINT_SPECS: tuple[dict[str, Any], ...] = (
    {"name": "J1", "label": "中央大转台", "min": -180.0, "max": 180.0, "step": 1.0, "unit": "°", "scope": "整体", "scope_key": "shared"},
    {"name": "J2", "label": "电动推杆", "min": 0.0, "max": 420.0, "step": 1.0, "unit": "mm", "scope": "整体", "scope_key": "shared"},
    {"name": "J3", "label": "左侧小转台", "min": -180.0, "max": 180.0, "step": 1.0, "unit": "°", "scope": "左端", "scope_key": "left"},
    {"name": "J4", "label": "右侧小转台", "min": -180.0, "max": 180.0, "step": 1.0, "unit": "°", "scope": "右端", "scope_key": "right"},
    {"name": "J5", "label": "左夹爪开合", "min": 56.0, "max": 76.0, "step": 1.0, "unit": "mm", "scope": "左端", "scope_key": "left"},
    {"name": "J6", "label": "右夹爪开合", "min": 56.0, "max": 76.0, "step": 1.0, "unit": "mm", "scope": "右端", "scope_key": "right"},
)

JOINT_NAMES = tuple(item["name"] for item in JOINT_SPECS)
DEMO_JOINTS: dict[str, float] = {
    "J1": 0.0,
    "J2": 285.0,
    "J3": 0.0,
    "J4": 0.0,
    "J5": 76.0,
    "J6": 76.0,
}

# Task geometry supplied by the mechanical team. The 700 mm direction is X;
# the 400 mm direction is Y. The right-side stations mirror the left-side
# stations across the longitudinal (Y-axis) centerline, so B1 keeps A1's Y
# coordinate and only X changes sign.
WORKSPACE_SPEC: dict[str, Any] = {
    "length_x_mm": 700.0,
    "width_y_mm": 400.0,
    "cylinder_diameter_mm": 50.0,
    "cylinder_height_mm": 80.0,
    "center_pitch_mm": 100.0,
    "beam_radius_mm": 350.0,
}
PICK_POINTS: tuple[tuple[float, float], ...] = (
    (-300.0, -200.0),
    (-300.0, -100.0),
    (-300.0, 0.0),
    (-300.0, 100.0),
    (-300.0, 200.0),
)
PLACE_POINTS: tuple[tuple[float, float], ...] = tuple((-x, y) for x, y in PICK_POINTS)
MATERIAL_GROUPS: tuple[tuple[int, ...], ...] = ((0, 1), (2, 3), (4,))
TASK_STEPS: tuple[str, ...] = (
    "复位",
    "夹 A1–A2",
    "放 B1–B2",
    "夹 A3–A4",
    "放 B3–B4",
    "夹 A5",
    "放 B5",
)


class MockController(QObject):
    """Small deterministic simulator used while the MuJoCo backend is absent."""

    state_changed = Signal(dict)
    tcp_changed = Signal(dict)
    speed_changed = Signal(int)
    points_changed = Signal(list)
    playback_state_changed = Signal(str)
    playback_progress_changed = Signal(int, int)
    materials_changed = Signal(list)
    material_task_state_changed = Signal(str, list)  # state, active material ids
    material_task_progress_changed = Signal(int, int)
    material_task_step_changed = Signal(int, str)
    event_raised = Signal(str, str)  # message, level: info/success/warning/danger

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.joints: dict[str, float] = dict(DEMO_JOINTS)
        self.speed = 55
        self.points: list[dict[str, Any]] = []
        self.playback_state = "idle"
        self._active_point_id: str | None = None
        self._selected_axis = "J1"
        self.active_tcp_side = "left"
        self.material_task_state = "idle"
        self.active_material_id = ""
        self.active_material_ids: list[str] = []
        self.materials: list[dict[str, Any]] = [
            {
                "id": f"M{index + 1}",
                "index": index,
                "pick": {"x": pick[0], "y": pick[1]},
                "place": {"x": place[0], "y": place[1]},
                "state": "pending",
            }
            for index, (pick, place) in enumerate(zip(PICK_POINTS, PLACE_POINTS))
        ]

        self._play_timer = QTimer(self)
        self._play_timer.setInterval(16)
        self._play_timer.timeout.connect(self._tick_playback)
        self._from_joints: dict[str, float] = {}
        self._to_joints: dict[str, float] = {}
        self._segment_index = 0
        self._segment_elapsed = 0
        self._segment_duration = 1
        self._playing_point_id: str | None = None

        self._material_timer = QTimer(self)
        self._material_timer.setInterval(25)
        self._material_timer.timeout.connect(self._tick_material_task)
        self._material_task_from: dict[str, float] = {}
        self._material_task_to: dict[str, float] = {}
        self._material_task_elapsed = 0
        self._material_task_duration = 1
        self._material_task_phase = ""
        self._material_task_group_index = 0

        self._seed_demo_points()
        self._emit_state()
        self._emit_tcp()
        self.materials_changed.emit(list(self.materials))
        self.material_task_state_changed.emit(self.material_task_state, [])
        self.material_task_step_changed.emit(0, TASK_STEPS[0])

    # ------------------------------------------------------------------ state
    def tcp_for(self, side: str | None = None) -> dict[str, float]:
        """Return a mock TCP pose for the selected end effector.

        Coordinate values are display-only. Real forward/inverse kinematics and
        unit conversion belong to member B's backend.
        """
        side = side or self.active_tcp_side
        angle_deg = self.joints["J1"] + (180.0 if side == "left" else 0.0)
        angle = math.radians(angle_deg)
        radius = WORKSPACE_SPEC["beam_radius_mm"]
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        z = self.joints["J2"] + 80.0
        yaw_axis = self.joints["J3"] if side == "left" else self.joints["J4"]
        rz = (self.joints["J1"] + yaw_axis) % 360.0
        if rz > 180.0:
            rz -= 360.0
        return {
            "X": round(x, 1),
            "Y": round(y, 1),
            "Z": round(z, 1),
            "RX": 180.0,
            "RY": 0.0,
            "RZ": round(rz, 2),
        }

    @property
    def tcp(self) -> dict[str, float]:
        return self.tcp_for(self.active_tcp_side)

    def set_active_tcp_side(self, side: str) -> None:
        if side not in {"left", "right"} or side == self.active_tcp_side:
            return
        self.active_tcp_side = side
        self._emit_tcp()

    def state_snapshot(self) -> dict[str, Any]:
        return {
            **self.joints,
            "speed": self.speed,
            "tcp": self.tcp,
            "playback_state": self.playback_state,
            "active_point_id": self._active_point_id,
            "active_tcp_side": self.active_tcp_side,
            "material_task_state": self.material_task_state,
            "active_material_id": self.active_material_id,
            "active_material_ids": list(self.active_material_ids),
        }

    def set_joint(self, axis: str, value: float) -> None:
        if axis not in self.joints:
            raise KeyError(axis)
        spec = next(item for item in JOINT_SPECS if item["name"] == axis)
        value = min(float(spec["max"]), max(float(spec["min"]), float(value)))
        if math.isclose(self.joints[axis], value, abs_tol=1e-9):
            return
        self.joints[axis] = round(value, 2)
        self._selected_axis = axis
        if self.playback_state == "playing":
            self.pause_playback()
            self.event_raised.emit("检测到手动调节，轨迹播放已暂停", "warning")
        if self.material_task_state == "running":
            self.stop_material_task(emit_event=False)
            self.event_raised.emit("检测到手动调节，物料作业已停止", "warning")
        self._emit_state()
        self._emit_tcp()

    def nudge_joint(self, axis: str, direction: int, multiplier: float = 1.0) -> None:
        spec = next(item for item in JOINT_SPECS if item["name"] == axis)
        step = float(spec["step"]) * multiplier
        self.set_joint(axis, self.joints[axis] + direction * step)

    def set_speed(self, percent: int) -> None:
        percent = max(5, min(100, int(percent)))
        if percent == self.speed:
            return
        self.speed = percent
        self.speed_changed.emit(percent)
        self._emit_state()

    def home_all(self) -> None:
        if self.playback_state == "playing":
            self.pause_playback()
        if self.material_task_state == "running":
            self.stop_material_task(emit_event=False)
        for axis in JOINT_NAMES:
            self.joints[axis] = 0.0
        self._emit_state()
        self._emit_tcp()
        self.event_raised.emit("六轴已回到机械零位", "success")

    def emergency_stop(self) -> None:
        self.stop_playback()
        self.stop_material_task(emit_event=False)
        self.event_raised.emit("模拟急停已触发：运动输出已停止", "danger")

    def select_axis(self, axis: str) -> None:
        if axis in JOINT_NAMES:
            self._selected_axis = axis

    # ------------------------------------------------------------ material task
    def start_material_task(self) -> bool:
        if self.material_task_state == "running":
            self.event_raised.emit("物料搬运作业正在运行", "warning")
            return False
        if self.playback_state in {"playing", "paused"}:
            self.stop_playback(emit_event=False)
        pending_groups = [
            index
            for index, group in enumerate(MATERIAL_GROUPS)
            if any(self.materials[item]["state"] != "placed" for item in group)
        ]
        if not pending_groups:
            self.reset_material_task(emit_event=False)
            pending_groups = list(range(len(MATERIAL_GROUPS)))
        self.material_task_state = "running"
        self._material_task_group_index = pending_groups[0]
        self._set_active_group(self._material_task_group_index)
        self.material_task_state_changed.emit(self.material_task_state, list(self.active_material_ids))
        self.material_task_step_changed.emit(0, TASK_STEPS[0])
        self._begin_material_stage("to_pick")
        self.event_raised.emit("开始按 1–2 / 3–4 / 5 顺序搬运", "success")
        return True

    def stop_material_task(self, emit_event: bool = True) -> None:
        was_running = self.material_task_state == "running"
        self._material_timer.stop()
        for material in self._active_materials():
            if material["state"] == "carrying":
                material["state"] = "pending"
        self.material_task_state = "idle"
        self.active_material_id = ""
        self.active_material_ids = []
        self.materials_changed.emit(list(self.materials))
        self.material_task_state_changed.emit(self.material_task_state, [])
        self.material_task_step_changed.emit(0, TASK_STEPS[0])
        if was_running and emit_event:
            self.event_raised.emit("物料搬运作业已停止", "info")

    def reset_material_task(self, emit_event: bool = True) -> None:
        self._material_timer.stop()
        self.material_task_state = "idle"
        self.active_material_id = ""
        self.active_material_ids = []
        self._material_task_group_index = 0
        for material in self.materials:
            material["state"] = "pending"
        self.joints = dict(DEMO_JOINTS)
        self.materials_changed.emit(list(self.materials))
        self.material_task_state_changed.emit(self.material_task_state, [])
        self.material_task_progress_changed.emit(0, len(self.materials))
        self.material_task_step_changed.emit(0, TASK_STEPS[0])
        self._emit_state()
        self._emit_tcp()
        if emit_event:
            self.event_raised.emit("机构、夹爪与 5 件物料已复位", "success")

    def _set_active_group(self, group_index: int) -> None:
        group = MATERIAL_GROUPS[group_index]
        self.active_material_ids = [str(self.materials[index]["id"]) for index in group]
        self.active_material_id = self.active_material_ids[0] if self.active_material_ids else ""

    def _active_materials(self) -> list[dict[str, Any]]:
        return [material for material in self.materials if material["id"] in self.active_material_ids]

    def _normalize_angle(self, angle: float) -> float:
        return (angle + 180.0) % 360.0 - 180.0

    def _group_center(self, position_key: str) -> tuple[float, float]:
        materials = self._active_materials()
        if not materials:
            return 0.0, 0.0
        x = sum(float(material[position_key]["x"]) for material in materials) / len(materials)
        y = sum(float(material[position_key]["y"]) for material in materials) / len(materials)
        return x, y

    def _mission_joint_targets(self, stage: str) -> dict[str, float]:
        pick_x, pick_y = self._group_center("pick")
        place_x, place_y = self._group_center("place")
        pick_angle = math.degrees(math.atan2(pick_y, pick_x))
        place_angle = math.degrees(math.atan2(place_y, place_x))
        pick_base = self._normalize_angle(pick_angle - 180.0)
        # The left gripper is mounted at J1 + 180 degrees. Aim that gripper at
        # the axisymmetric B station; the right gripper need not land on B.
        place_base = self._normalize_angle(place_angle - 180.0)
        clearance = 330.0
        descent = 30.0 if self._material_task_group_index == 0 else 89.0
        grasp_height = clearance - descent
        common = {
            "J3": 0.0,
            "J4": 0.0,
        }
        targets = {
            "to_pick": {**common, "J1": pick_base, "J2": grasp_height, "J5": 76.0, "J6": 76.0},
            "close_both": {**common, "J1": pick_base, "J2": grasp_height, "J5": 56.0, "J6": 56.0},
            "transfer": {**common, "J1": place_base, "J2": clearance, "J5": 56.0, "J6": 56.0},
            "descend_place": {**common, "J1": place_base, "J2": grasp_height, "J5": 56.0, "J6": 56.0},
            "open_both": {**common, "J1": place_base, "J2": grasp_height, "J5": 76.0, "J6": 76.0},
            "lift": {**common, "J1": place_base, "J2": clearance, "J5": 76.0, "J6": 76.0},
        }
        return targets[stage]

    def _begin_material_stage(self, phase: str) -> None:
        if not self.active_material_ids:
            self._finish_material_task()
            return
        durations = {
            "to_pick": 900,
            "close_both": 420,
            "transfer": 1450,
            "descend_place": 720,
            "open_both": 420,
            "lift": 520,
        }
        self._material_task_phase = phase
        self._material_task_from = dict(self.joints)
        self._material_task_to = self._mission_joint_targets(phase)
        self._material_task_elapsed = 0
        self._material_task_duration = max(180, int(durations[phase] * 55 / max(self.speed, 5)))
        step_index = self._material_task_group_index * 2 + (1 if phase in {"to_pick", "close_both"} else 2)
        self.material_task_step_changed.emit(step_index, TASK_STEPS[step_index])
        self._material_timer.start()
        self.state_changed.emit(self.state_snapshot())

    def _tick_material_task(self) -> None:
        if self.material_task_state != "running":
            self._material_timer.stop()
            return
        self._material_task_elapsed += self._material_timer.interval()
        ratio = min(1.0, self._material_task_elapsed / self._material_task_duration)
        eased = ratio * ratio * (3.0 - 2.0 * ratio)
        for axis in JOINT_NAMES:
            self.joints[axis] = round(
                self._material_task_from[axis]
                + (self._material_task_to[axis] - self._material_task_from[axis]) * eased,
                2,
            )
        self._emit_state()
        self._emit_tcp()
        if ratio < 1.0:
            return
        self._material_timer.stop()
        phase = self._material_task_phase
        if phase == "to_pick":
            self._begin_material_stage("close_both")
        elif phase == "close_both":
            for material in self._active_materials():
                material["state"] = "carrying"
            self.materials_changed.emit(list(self.materials))
            self._begin_material_stage("transfer")
        elif phase == "transfer":
            self._begin_material_stage("descend_place")
        elif phase == "descend_place":
            self._begin_material_stage("open_both")
        elif phase == "open_both":
            for material in self._active_materials():
                material["state"] = "placed"
            self.materials_changed.emit(list(self.materials))
            completed = sum(1 for item in self.materials if item["state"] == "placed")
            self.material_task_progress_changed.emit(completed, len(self.materials))
            self._begin_material_stage("lift")
        elif phase == "lift":
            self._advance_material_task()

    def _advance_material_task(self) -> None:
        current_group = self._material_task_group_index
        for group_index in range(current_group + 1, len(MATERIAL_GROUPS)):
            if any(self.materials[item]["state"] != "placed" for item in MATERIAL_GROUPS[group_index]):
                self._material_task_group_index = group_index
                self._set_active_group(group_index)
                self.material_task_state_changed.emit(self.material_task_state, list(self.active_material_ids))
                self._begin_material_stage("to_pick")
                return
        self._finish_material_task()

    def _finish_material_task(self) -> None:
        self._material_timer.stop()
        self.material_task_state = "idle"
        self.active_material_id = ""
        self.active_material_ids = []
        self.material_task_state_changed.emit(self.material_task_state, [])
        completed = sum(1 for item in self.materials if item["state"] == "placed")
        self.material_task_progress_changed.emit(completed, len(self.materials))
        self.material_task_step_changed.emit(len(TASK_STEPS), "完成")
        self.event_raised.emit(f"物料搬运完成：{completed}/{len(self.materials)} 件", "success")

    # ----------------------------------------------------------- teach points
    def record_point(self, name: str | None = None) -> dict[str, Any]:
        if self.playback_state == "playing":
            self.pause_playback()
        point_name = (name or "").strip() or f"示教点 {len(self.points) + 1:02d}"
        point = {
            "id": uuid.uuid4().hex[:10],
            "name": point_name,
            "joints": {axis: round(self.joints[axis], 2) for axis in JOINT_NAMES},
            "tcp": dict(self.tcp),
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "已示教",
        }
        self.points.append(point)
        self.points_changed.emit(list(self.points))
        self.event_raised.emit(f"已记录「{point_name}」", "success")
        return point

    def rename_point(self, point_id: str, name: str) -> bool:
        clean = name.strip()
        if not clean:
            self.event_raised.emit("示教点名称不能为空", "warning")
            return False
        for point in self.points:
            if point["id"] == point_id:
                point["name"] = clean
                self.points_changed.emit(list(self.points))
                self.event_raised.emit("示教点已重命名", "success")
                return True
        return False

    def delete_point(self, point_id: str) -> bool:
        before = len(self.points)
        self.points = [p for p in self.points if p["id"] != point_id]
        if len(self.points) == before:
            return False
        if self._playing_point_id == point_id:
            self.stop_playback()
        self.points_changed.emit(list(self.points))
        self.event_raised.emit("示教点已删除", "success")
        return True

    def clear_points(self) -> None:
        self.stop_playback()
        self.points.clear()
        self.points_changed.emit([])
        self.event_raised.emit("示教点列表已清空", "info")

    # --------------------------------------------------------------- playback
    def start_playback(self) -> bool:
        if not self.points:
            self.event_raised.emit("请先记录至少一个示教点", "warning")
            return False
        if self.material_task_state == "running":
            self.stop_material_task(emit_event=False)
        if self.playback_state == "paused":
            self.playback_state = "playing"
            self._play_timer.start()
            self.playback_state_changed.emit(self.playback_state)
            self.event_raised.emit("继续播放示教轨迹", "info")
            return True

        self.playback_state = "playing"
        self._segment_index = 0
        self._segment_elapsed = 0
        self._from_joints = dict(self.joints)
        self._to_joints = dict(self.points[0]["joints"])
        self._segment_duration = self._duration_for_speed()
        self._playing_point_id = self.points[0]["id"]
        self._active_point_id = self._playing_point_id
        self._play_timer.start()
        self.playback_state_changed.emit(self.playback_state)
        self.playback_progress_changed.emit(0, len(self.points))
        self.event_raised.emit("开始播放示教轨迹", "success")
        return True

    def pause_playback(self) -> None:
        if self.playback_state != "playing":
            return
        self._play_timer.stop()
        self.playback_state = "paused"
        self.playback_state_changed.emit(self.playback_state)
        self.event_raised.emit("轨迹播放已暂停", "warning")

    def stop_playback(self, emit_event: bool = True) -> None:
        was_active = self.playback_state in {"playing", "paused"}
        self._play_timer.stop()
        self.playback_state = "idle"
        self._segment_elapsed = 0
        self.playback_progress_changed.emit(0, len(self.points))
        if was_active:
            self.playback_state_changed.emit(self.playback_state)
            if emit_event:
                self.event_raised.emit("轨迹播放已停止", "info")

    def _duration_for_speed(self) -> int:
        # 55% speed is the neutral demo speed.
        return max(360, int(1350 * 55 / max(self.speed, 5)))

    def _tick_playback(self) -> None:
        if self.playback_state != "playing":
            return
        self._segment_elapsed += self._play_timer.interval()
        ratio = min(1.0, self._segment_elapsed / self._segment_duration)
        eased = ratio * ratio * (3.0 - 2.0 * ratio)
        for axis in JOINT_NAMES:
            self.joints[axis] = round(
                self._from_joints[axis] + (self._to_joints[axis] - self._from_joints[axis]) * eased,
                2,
            )
        self._emit_state()
        self._emit_tcp()
        if ratio < 1.0:
            self.playback_progress_changed.emit(self._segment_index, len(self.points))
            return

        self._segment_index += 1
        if self._segment_index >= len(self.points):
            self._play_timer.stop()
            self.playback_state = "idle"
            self._active_point_id = None
            self._playing_point_id = None
            self.playback_progress_changed.emit(len(self.points), len(self.points))
            self.playback_state_changed.emit(self.playback_state)
            self.event_raised.emit("示教轨迹播放完成", "success")
            return

        point = self.points[self._segment_index]
        self._from_joints = dict(self.joints)
        self._to_joints = dict(point["joints"])
        self._segment_elapsed = 0
        self._segment_duration = self._duration_for_speed()
        self._playing_point_id = point["id"]
        self._active_point_id = point["id"]
        self.playback_progress_changed.emit(self._segment_index, len(self.points))
        self.state_changed.emit(self.state_snapshot())

    # ------------------------------------------------------------ persistence
    def save_program(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema_version": 1,
            "name": target.stem,
            "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "joint_units": {item["name"]: item["unit"] for item in JOINT_SPECS},
            "speed": self.speed,
            "current_joints": dict(self.joints),
            "points": list(self.points),
        }
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        self.event_raised.emit(f"程序已保存到 {target.name}", "success")

    def load_program(self, path: str | Path) -> None:
        source = Path(path)
        payload = json.loads(source.read_text(encoding="utf-8"))
        raw_points = payload.get("points", [])
        points: list[dict[str, Any]] = []
        for index, raw in enumerate(raw_points):
            joints = {axis: float(raw.get("joints", {}).get(axis, 0.0)) for axis in JOINT_NAMES}
            points.append(
                {
                    "id": str(raw.get("id") or uuid.uuid4().hex[:10]),
                    "name": str(raw.get("name") or f"示教点 {index + 1:02d}"),
                    "joints": joints,
                    "tcp": dict(raw.get("tcp", self.tcp)),
                    "created_at": str(raw.get("created_at", "")),
                    "status": str(raw.get("status", "已载入")),
                }
            )
        self.stop_playback(emit_event=False)
        self.points = points
        speed = int(payload.get("speed", self.speed))
        self.set_speed(speed)
        if self.points:
            for axis in JOINT_NAMES:
                self.joints[axis] = float(self.points[-1]["joints"][axis])
        self.points_changed.emit(list(self.points))
        self._emit_state()
        self._emit_tcp()
        self.event_raised.emit(f"已加载 {source.name}，共 {len(points)} 个示教点", "success")

    # ---------------------------------------------------------------- helpers
    def _emit_state(self) -> None:
        self.state_changed.emit(self.state_snapshot())

    def _emit_tcp(self) -> None:
        self.tcp_changed.emit(self.tcp)

    def _seed_demo_points(self) -> None:
        samples = (
            ("01 复位 / 夹爪张开", {"J1": 0, "J2": 285, "J3": 0, "J4": 0, "J5": 76, "J6": 76}),
            ("02 夹取 A1-A2", {"J1": 26.6, "J2": 300, "J3": 0, "J4": 0, "J5": 56, "J6": 56}),
            ("03 大转台转运", {"J1": 153.4, "J2": 330, "J3": 0, "J4": 0, "J5": 56, "J6": 56}),
            ("04 放置 B1-B2", {"J1": 153.4, "J2": 300, "J3": 0, "J4": 0, "J5": 76, "J6": 76}),
        )
        for index, (name, joints) in enumerate(samples):
            self.points.append(
                {
                    "id": f"demo-{index + 1}",
                    "name": name,
                    "joints": {axis: float(joints[axis]) for axis in JOINT_NAMES},
                    "tcp": {},
                    "created_at": "2026-12-14 13:20:00",
                    "status": "示例",
                }
            )
