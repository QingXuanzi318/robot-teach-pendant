"""在独立副本上检查关节、运动分支和 TCP。"""
import json
import math
import shutil
import tempfile
from pathlib import Path

from robodk.robolink import ITEM_TYPE_FRAME, ITEM_TYPE_ROBOT, RUNMODE_SIMULATE, Robolink
from robodk.robomath import rotz, transl

ROOT = Path(__file__).resolve().parents[1]
HOME = (0, 0, 0, 0, 76, 76)
LIMITS = ((-135, 135), (0, 100), (0, 180), (0, 180), (56, 76), (56, 76))
MIXED = (37, 60, 128, 42, 56, 62)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def cases():
    yield HOME
    for i, values in enumerate(((5, -5, -135, 135), (5, 100), (5, 90, 180),
                                (5, 90, 180), (70, 65, 56), (70, 65, 56))):
        for value in values:
            yield HOME[:i] + (value,) + HOME[i + 1:]
        yield HOME
    yield MIXED
    yield (-135, 100, 180, 180, 56, 56)
    yield HOME


def validate(rdk, config):
    items = rdk.ItemList()
    tree = {item.Name(): item for item in items}
    require(len(tree) == len(items), '对象重名')
    require(len(rdk.ItemList(ITEM_TYPE_ROBOT)) == 6, '机构数量')
    axes = []
    for i, limits in enumerate(LIMITS):
        spec = config['axes'][f'J{i+1}']
        control = spec['control']
        name = control['item_name']
        axis = tree[name]
        require(axis.Type() == ITEM_TYPE_ROBOT and axis.Visible(), name)
        require(control == dict(mode='mechanism_joint', item_name=name, joint_index=0,
                                direction=1, scale=1, reference_value=0), f'{name} 映射')
        require(axis.Joints().list() == axis.JointsHome().list() == [spec['home_value']]
                == [HOME[i]], f'{name} 初始位置')
        low, high, _ = axis.JointLimits()
        require((low.list()[0], high.list()[0]) == limits ==
                (spec['min_value'], spec['max_value']), f'{name} 限位')
        axes.append(axis)
    require(len(set(a.Name() for a in axes)) == 6, '重复机构')
    require(config['tcp_frames'] == {'left': 'TCP_L', 'right': 'TCP_R'}, 'TCP 映射')
    paths = [[tree['Base'], axes[0], tree['Lift_origin'], axes[1], tree['Crossbeam']]]
    for i, side in enumerate('LR'):
        grip = tree[f'Grip_origin_{side}']
        tcp = tree[f'TCP_{side}']
        paths.append([tree['Crossbeam'], tree[f'Wrist_origin_{side}'], axes[2+i], grip, axes[4+i]])
        paths.append([grip, tcp])
        for suffix in ('minus', 'plus'):
            paths.append([tcp, tree[f'Slot_{side}_{suffix}']])
    for path in paths:
        for item in path:
            require(item in axes or item.Type() == ITEM_TYPE_FRAME, item.Name())
        for parent, child in zip(path, path[1:]):
            require(child.Parent() == parent, f'{parent.Name()} → {child.Name()}')
    return tree, axes


def verify_pose(tree, axes, q):
    def compare(item, expected):
        actual = item.PoseAbs()
        error = max(abs(actual[i, j] - expected[i, j]) for i in range(3) for j in range(4))
        require(error < 1e-5, f'{item.Name()} 位姿偏差 {error}，关节 {q}')

    require(tuple(a.Joints().list()[0] for a in axes) == q, f'关节回读 {q}')
    base = rotz(math.radians(q[0]))
    compare(axes[0], transl(0, 0, 0))
    compare(axes[1], base * transl(-17, 0, 230))
    compare(tree['Crossbeam'], base * transl(-17, 0, 315 + q[1]))
    for i, (side, x) in enumerate(zip('LR', (-398.38481605, 363.17518395))):
        extension = tree[f'Extension_{side}']
        require(extension.Parent() == tree['Crossbeam'], extension.Name())
        compare(extension, base * transl(x, -0.60481605, 295 + q[1]))
        wrist = base * transl(x, -0.60481605, 153 + q[1])
        compare(axes[2+i], wrist)
        tcp = wrist * rotz(math.radians(45 + q[2+i])) * transl(0, 0, -88)
        compare(tree[f'TCP_{side}'], tcp)
        grip = axes[4+i]
        compare(grip, tcp * transl(0, 0, 50))
        links = grip.JointPoses()
        require(len(links) == 3, grip.Name())
        for k, sign, suffix in ((1, 1, 'plus'), (2, -1, 'minus')):
            compare(tree[f'Slot_{side}_{suffix}'], tcp * transl(0, 50 * sign, 0))
            actual = (grip.PoseAbs() * links[k]).Pos()
            expected = (tcp * transl(sign * q[4+i] / 2, 0, 50)).Pos()
            require(math.dist(actual, expected) < 0.001, f'{side} 指爪 {k}，关节 {q}')


def check(rdk, source=None):
    config = json.loads((ROOT / 'station_manifest.json').read_text(encoding='utf-8'))
    require(rdk.RunMode() == RUNMODE_SIMULATE, '仅支持 RoboDK 仿真模式')
    require(config['purpose'] == 'REAL' and config['station']['simulation_only'] is True, '配置错误')
    previous = rdk.ActiveStation()
    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        path = shutil.copyfile(source or ROOT / config['station']['file'], Path(tmp) / 'check.rdk')
        for poses in (cases(), (HOME, MIXED)):
            station = rdk.AddFile(str(path))
            require(station.Valid(), '无法加载工作站副本')
            try:
                tree, axes = validate(rdk, config)
                rdk.Render(False)
                for q in poses:
                    for axis, value in zip(axes, q):
                        axis.setJoints([value])
                    rdk.Update()
                    verify_pose(tree, axes, q)
                    count += 1
            finally:
                rdk.Render(True)
                rdk.setActiveStation(station)
                rdk.CloseStation()
                if previous != station and previous.Valid(True):
                    rdk.setActiveStation(previous)
    print(f'通过 {count} 组关节与位姿检查')


if __name__ == '__main__':
    check(Robolink())
