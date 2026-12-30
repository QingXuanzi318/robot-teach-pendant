"""从九组 STEP 和腕部加长件 STL 重建工作站。"""
import json
import math
from pathlib import Path

from robodk.robolink import (Robolink, ITEM_TYPE_OBJECT, MAKE_ROBOT_1R, MAKE_ROBOT_1T,
                             MAKE_ROBOT_GRIPPER, RUNMODE_SIMULATE)
from robodk.robomath import eye, transl, rotx, roty, rotz

ROOT = Path(__file__).resolve().parents[1]
WRISTS = {'L': (-398.38481605, -0.60481605), 'R': (363.17518395, -0.60481605)}
COLORS = ['47596c', '157a85', 'afc2d4', '245175', '245175',
          'ed973b', 'ed973b', 'ed973b', 'ed973b']
DEG = math.pi / 180


def color(hex_code):
    return [c / 255.0 for c in bytes.fromhex(hex_code)] + [1.0]


def build(rdk, destination):
    if rdk.RunMode() != RUNMODE_SIMULATE:
        raise RuntimeError('请切换至 RoboDK 仿真模式')
    destination = Path(destination).resolve()
    if destination.exists():
        raise FileExistsError(destination)
    spec = json.loads((ROOT / 'station_manifest.json').read_text(encoding='utf-8'))
    assets = sorted((ROOT / 'assets').glob('*.step'))
    if len(assets) != 9 or any(not f.name.startswith(f'{i:02d}_') for i, f in enumerate(assets)):
        raise ValueError('请检查 00 至 08 共九个 STEP 文件')
    if not spec['station']['simulation_only'] or spec['purpose'] != 'REAL':
        raise ValueError('需要本工作站的仿真配置')
    station = rdk.AddStation('Dual gripper | Group 2')
    rdk.Render(False)
    try:
        def frame(name, parent, pose):
            ref = rdk.AddFrame(name, parent)
            ref.setPose(pose)
            ref.setVisible(False)
            return ref

        def geometry(index, wcs):
            if index is None:
                # 固定件已归入上游，用隐藏三角片占位。
                return rdk.AddShape([[0, 0, 0], [0.1, 0, 0], [0, 0.1, 0]])
            item = rdk.AddFile(str(assets[index]), station)
            if not item.Valid() or item.Type() != ITEM_TYPE_OBJECT or item.Childs():
                raise RuntimeError(f'需以单个几何对象导入 {assets[index].name}')
            item.setGeometryPose(wcs.inv() * item.Pose() * item.GeometryPose(), True)
            item.setPose(eye(4))
            item.setColor(color(COLORS[index]))
            return item

        def axis(number, kind, parent, mount, wcs, indices, mount_name):
            axis_conf = spec['axes'][f'J{number}']
            name = axis_conf['control']['item_name']
            home = axis_conf['home_value']
            assembled = home if kind == MAKE_ROBOT_GRIPPER else 0
            low = axis_conf['min_value']
            high = axis_conf['max_value']
            objs = [geometry(j, wcs) for j in indices]
            grip = kind == MAKE_ROBOT_GRIPPER
            # 双指沿局部 ±X 各移动开口变化量的一半。
            mechanism = rdk.BuildMechanism(
                kind, objs, [0.5] if grip else [],
                [assembled] * 12, [home] * 12, [1] * 12, [low] * 12, [high] * 12,
                roty(90 * DEG) if grip else eye(4), eye(4), name)
            if not mechanism.Valid():
                raise RuntimeError(name)
            for obj in objs:
                obj.Delete()
            ref = mechanism.Parent()
            ref.setName(mount_name)
            if parent != station:
                ref.setParent(parent)
            ref.setPose(mount)
            ref.setVisible(False)
            mechanism.setVisible(True, {1: 10, 5: 40, 6: 40}.get(number, 8))
            mechanism.setJoints([home])
            rdk.Update()
            return mechanism

        turn = axis(1, MAKE_ROBOT_1R, station, eye(4), eye(4), (0, 1), 'Base')
        lift_pose = transl(-17, 0, 230)
        lift = axis(2, MAKE_ROBOT_1T, turn, lift_pose, lift_pose, (None, 2), 'Lift_origin')
        beam = frame('Crossbeam', lift, transl(0, 0, 85))
        for side, (x, y) in WRISTS.items():
            left = side == 'L'
            extension = rdk.AddFile(str(ROOT / 'assets' / 'wrist_extension.stl'), station)
            if not extension.Valid() or extension.Type() != ITEM_TYPE_OBJECT:
                raise RuntimeError('无法导入腕部加长件')
            extension.setName(f'Extension_{side}')
            extension.setParent(beam)
            extension.setPose(transl(x + 17, y, -20))
            extension.setColor(color('5c6978'))
            # 原 STEP 仍按 Z=243 定义腕部几何，安装点随加长件下移 90 mm。
            wrist_pose = transl(x, y, 243)
            wrist = axis(3 if left else 4, MAKE_ROBOT_1R, beam,
                         transl(x + 17, y, -162), wrist_pose,
                         (None, 3 if left else 4), f'Wrist_origin_{side}')
            jaw_mount = transl(0, 0, -38) * rotz(45 * DEG)
            jaw = axis(5 if left else 6, MAKE_ROBOT_GRIPPER, wrist,
                       jaw_mount, wrist_pose * jaw_mount,
                       (None, 5, 6) if left else (None, 7, 8), f'Grip_origin_{side}')
            tcp_name = spec["tcp_frames"]["left" if left else "right"]
            tcp = frame(tcp_name, jaw.Parent(), transl(0, 0, -50))
            frame(f'Slot_{side}_minus', tcp, transl(0, -50, 0))
            frame(f'Slot_{side}_plus', tcp, transl(0, 50, 0))

        rdk.Update()
        for item in rdk.ItemList():
            if item.Childs():
                item.setParam('Tree', 'expand')
        rdk.setViewPose(rotx(-67 * DEG) * rotz(-21 * DEG) * transl(17, 0, -176))
        station.setParam('FitAll', '1')
        rdk.Save(str(destination), station)
        if not destination.is_file() or destination.stat().st_size < 10000:
            raise RuntimeError('保存失败，请检查 RoboDK 许可与输出目录。')
        return station
    finally:
        rdk.Render(True)


if __name__ == '__main__':
    build(Robolink(), ROOT / 'robot_station_rebuilt.rdk')
