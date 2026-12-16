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

## Phase 2.5 增量

现已提供 RobotController 基础异步命令和 UI QtControllerBridge，尚未提供完整示教/轨迹服务。成员 C 原 Mock 保留；安装 requirements-ui.txt 后使用 `python main.py --mode mock` 或 `python main.py --mode fake`。Fake UI 使用独立 DEMO_ONLY 的 config/ui_demo_manifest.json；原 fake_manifest 保持不变。详情见 docs/integration/UI_BACKEND_INTEGRATION.md。本说明此前关于 Controller 尚未实现的表述仅指 Phase 2 历史状态，完整 Controller 仍待后续阶段。

## Phase 3：Fake 示教再现

在原 RobotController 与 QtControllerBridge 上增量接入 MotionEngine 和 TrajectoryManager；未修改 FakeAdapter、Station 协议或成员 C 面板业务逻辑。使用 `python main.py --mode fake`，示教面板由桥接能力启用：记录、删除、清空、保存/加载、播放、暂停、继续、停止。重命名因 V1.0 未定义接口而明确禁用，不伪造成功；自动搬运仍未接入。Mock 模式原样保留。

`config/motion_settings.json` 配置每段运动时间（默认 1 秒）和更新频率（默认 30 Hz）。从当前状态插值到第一点再顺序到后续点；六轴共用同一比例，旋转按直接数值插值，不绕最短角度。速度倍率对运动和停留推进时间生效，0% 冻结推进但不等于暂停。暂停保留位置和停留进度，停止保留当前位置并终结播放。暂停/继续/停止走控制队列，不排在整段轨迹后面；API 在途调用不能强制中断。

所有 Adapter 操作（含插值）仅在 Controller 原有 worker 串行执行；状态读取和事件轮询不访问设备。已受理播放的 command_completed 只在 finished/stopped 后产生；motion_* 和 motion_progress 带原播放 command_id。暂停/继续/停止命令也各自有终态。关闭停止当前播放，处理已受理命令后断开并 join。

记录默认 dwell_time=0、description 为空。可加载程序设置每点 dwell_time 与备注。正式 JSON 含 schema_version=1、program_name、created_at、description、axis_units、points（name/axis_values/dwell_time/description/recorded_at）。轴值、限位、唯一名称、完整六轴与单位在读取时校验；加载失败保留旧程序，保存使用同目录临时文件、flush/fsync 后 os.replace。为兼容最初格式，axis_units 可缺省，此时按当前 Manifest 单位解释；跨单位程序应保留 axis_units，UI Mock 的旧程序格式明确拒绝，不自动猜测转换。

独立演示：`python -m examples.trajectory_demo`。测试：`python -m pytest -q`，Qt 可选测试在 tests/qt，无 Qt 时跳过。当前验证为 Fake 逻辑和 offscreen UI，不是桌面人工操作或 RoboDK 仿真验收。

## RoboDK 适配接入

可选安装 `python -m pip install -r requirements-robodk.txt`（与 A 使用的 robodk 6.1.1 一致）。先安装并启动 RoboDK 桌面软件。UI 启动 `python main.py --mode robodk`；默认加载成员 A 的 Station Manifest，错误明确反馈，不降级 Fake。纯 Python 验收入口 `python -m examples.robodk_smoke_test`。真实软件专项测试需显式设置 RUN_ROBODK_INTEGRATION=1，再运行 tests/test_robodk_integration.py。

RoboDKAdapter 延迟导入可选 API，强制 RUNMODE_SIMULATE，每次运动再次核验模式；不使用真实机器人连接和 MoveJ。加载指定 Station，在该 Station 树内查找唯一命名对象；mechanism_joint 按关节索引读写独立机制，frame_pose 使用配置固定基准乘局部变换，支持双指方向/比例。TCP 使用 PoseAbs 后按固定 XYZ 欧拉角输出 mm/deg。API 错误使适配器断连并明确报错。所有调用仍由 Controller 单 worker 串行管理。

当前环境未发现 RoboDK 安装/进程，真实软件验证未执行；Mock API 测试不是实际模型控制通过。安装桌面软件后必须实际运行上述入口，核对父子联动、关节回读、左右 TCP、暂停停止和重连。frame_pose 的姿态回读受欧拉角主值限制，超过 ±180°的多圈旋转不能仅靠 Frame 位姿恢复圈数；A 当前使用 mechanism_joint，不受该 Frame 圈数歧义影响。

## MuJoCo 替代仿真路线

当前新增 MuJoCoAdapter（延迟导入可选依赖）和 A 的 STEP 转换得到的 MJCF/OBJ。使用 `python main.py --mode mujoco`，数据源明确为 MuJoCo，仍由单 worker 统一控制。三维窗口和完整示教再现已实际运行。模型参数和测试边界详见 simulation/mujoco/README.md，运行依赖 requirements-mujoco.txt，CAD 转换工具单独列于 requirements-model-tools.txt。旧 RoboDK 验收记录保留，但当前许可受限，不作为当前推荐路线。


## 真实机器人蓝牙连接预留

新增 `backend/adapters/bluetooth_adapter.py`。当前采用经典蓝牙 SPP 串口模块，固定 9600 波特率，`ClassicSppTransport` 使用 `pyserial` 枚举/打开串口，并以 UTF-8 JSON + CRLF 文本行收发，手机蓝牙串口终端可直接查看。入口为 `python main.py --mode bluetooth`；依赖见 `requirements-bluetooth.txt`，协议见 `docs/contracts/BLUETOOTH_INTERFACE.md`。
