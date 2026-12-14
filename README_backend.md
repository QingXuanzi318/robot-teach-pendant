# Python 后端说明（Phase 2）

FakeAdapter 是标准库实现的确定性逻辑状态模拟器，不是动力学或真实机器人仿真。它严格继承 BaseAdapter，维护 J1/J2 共享轴、左分支 J3/J5、右分支 J4/J6 的六个独立逻辑值，不计算几何父子变换。所有限位、home 和单位来自已验证 Manifest，DEMO_ONLY 不是实际机器人参数。

## 环境与运行

使用 Python 3.11（当前验证版本 3.11.9）。Windows：

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python -m examples.fake_adapter_demo
```

Ubuntu：

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
.venv/bin/python -m examples.fake_adapter_demo
```

从仓库根目录运行。运行示例仅需标准库；pytest/jsonschema 是测试依赖。不需安装 RoboDK、PySide6 或仿真软件。当前已执行 Windows 测试，Ubuntu 命令尚未在 Ubuntu 主机验证。

## 最小使用示例

```python
from backend.manifest import load_manifest
from backend.adapters.fake_adapter import FakeAdapter
from backend.exceptions import AxisLimitError

manifest = load_manifest("config/fake_manifest.json")
adapter = FakeAdapter(manifest)
adapter.connect()
try:
    c = manifest.axes["J1"]
    adapter.set_axis("J1", (c.min_value + c.max_value) / 2)
    target = {name: (c.min_value + c.max_value) / 2
              for name, c in manifest.axes.items()}
    adapter.set_all_axes(target)
    adapter.set_speed(50)
    state = adapter.get_state()
    print(state.axis_values, state.speed_percent)
    print(adapter.get_tcp_pose("left"), adapter.get_tcp_pose("right"))
    adapter.home()
finally:
    adapter.disconnect()
```

构造器接收 `load_manifest` 返回的已验证 StationManifest，并私有复制其配置。调用者不应手工构造或在传入前修改已验证对象。连接、断开幂等；重新连接保留位置与速度。初始位置为每轴 home_value，默认速度使用 RobotState 的 100%。即时轴更新完成后状态仍为 IDLE；本阶段没有可观察的 MOVING 过程。0% 只保存为速度参数，不阻止即时设置轴值；后续 MotionEngine 决定推进时间。

单轴失败不改变状态；批量要求完整 J1–J6，先验证全部值，再一次替换。未知轴、非有限数值、bool、错误类型抛 ValidationError；超限抛 AxisLimitError（ValidationError 子类）；断开时运动、速度和 home 抛 backend.exceptions.ConnectionError。输入不会被静默截断。home 读取配置的各自 home，保留速度和连接状态。

所有更新和快照读取由同一 RLock 保护，无常驻线程。get_state 返回独立深复制；修改返回的字典、TCP 对象不会改变内部状态。timestamp 是最后成功状态变更的 UTC ISO 时间；读取、重复连接/断开和失败指令不刷新时间。调用者应避免在调用过程中由其他线程修改同一个输入字典。

当前 Manifest 只定义 TCP Frame 名称，不包含演示绝对位姿。未连接时 reason=disconnected；连接且名称为 null 时 reason=not_configured；有名称但无几何求解时 reason=simulation_pose_unavailable。所有不可用坐标均为 None，不假装得到真实测量结果。

## 模块和当前边界

- backend/models.py、manifest.py、exceptions.py：冻结 V1.0 数据模型、配置校验及异常。
- backend/adapters/base_adapter.py：统一阻塞 Adapter 接口，未来由 Controller worker 调用。
- backend/adapters/fake_adapter.py：内存模拟连接、六轴设置、回零、速度和 TCP 不可用状态。
- examples/fake_adapter_demo.py：遍历六轴、批量设置、速度、TCP、限位拒绝与回零演示，数值按配置范围选择。
- tests/test_fake_adapter.py：连接、六轴、原子性、隔离、并发与无可选软件依赖测试。

未实现：示教点管理、JSON 程序存取、轨迹插值和播放、RobotController、RoboDKAdapter、UI、硬件和蓝牙。成员 C 仍依据 docs/contracts/CONTROLLER_API.md 构建 MockController；FakeAdapter 是 Adapter 层，不能作为最终 UI 入口。Phase 5 才提供完整 RobotController。Phase 1 冻结接口未修改。

成员 A 仍需提供 Station、确认的 Item 和层级、限位/零位/正方向、固定参考位姿、夹爪比例及 TCP 定义。本阶段通过不能代表真实 RoboDK 集成通过。
