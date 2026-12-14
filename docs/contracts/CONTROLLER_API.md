# Controller API：成员 C 交接协议（V1.0，协议冻结；实现留待后续阶段）

UI 仅使用 RobotController，不导入 RoboDK。后续构造方式：
`RobotController(adapter=FakeAdapter(), manifest_path="config/fake_manifest.json")`。
本阶段没有 FakeAdapter 或 RobotController 可运行实现；UI 可按此协议构建 MockController。

所有写方法均快速返回 CommandResult(success, message, command_id)。success 表示入队受理，不表示执行完成。验证错误抛 ValidationError；断连抛 ConnectionError；限位错误抛 AxisLimitError；忙或非法运动状态抛 MotionError。后台失败通过 error 事件报告并附 command_id；成功通过 command_completed 事件关联原命令。命令串行，状态快照不等待通信。连接/断开幂等；断开后禁止运动。播放期间拒绝手动运动、删除点和加载程序，允许暂停/继续/停止。

## `connect() -> CommandResult`

提交连接。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.connect()`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `disconnect() -> CommandResult`

停止运动并断开。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.disconnect()`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `set_axis(axis: str, value: float) -> CommandResult`

设置单轴。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.set_axis("J1", 30)`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `set_all_axes(values: dict[str, float]) -> CommandResult`

完整六轴设置。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.set_all_axes(dict.fromkeys(("J1", "J2", "J3", "J4", "J5", "J6"), 0))`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `jog(axis: str, direction: int, step: float) -> CommandResult`

direction 为 ±1，step 为正数。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.jog("J2", 1, 5)`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `home() -> CommandResult`

所有轴回配置 home_value。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.home()`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `set_speed(percent: float) -> CommandResult`

0–100；0 暂停推进。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.set_speed(50)`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `record_point(name: str) -> CommandResult`

记录缓存六轴，名称唯一。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.record_point("P1")`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `delete_point(point_name: str) -> CommandResult`

删除指定点。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.delete_point("P1")`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `play_trajectory() -> CommandResult`

按当前点列表播放，重复播放拒绝。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.play_trajectory()`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `pause_trajectory() -> CommandResult`

保留进度。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.pause_trajectory()`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `resume_trajectory() -> CommandResult`

恢复暂停进度。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.resume_trajectory()`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `stop_trajectory() -> CommandResult`

取消后续运动。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.stop_trajectory()`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `save_program(path: str | Path) -> CommandResult`

校验后原子写 JSON。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.save_program("programs/demo.json")`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## `load_program(path: str | Path) -> CommandResult`

校验完整文件后替换程序。异步命令，结果由事件获取。参数按签名；未列参数即无参数。示例：`controller.load_program("programs/demo.json")`。参数错误拒绝入队；涉及文件的方法还可能通过 error 事件报告文件错误。

## 同步只读方法

- `is_connected() -> bool`：缓存连接状态，示例 `controller.is_connected()`，无参数，不等待设备。
- `get_state() -> RobotState`：返回深复制快照，示例 `state = controller.get_state()`。
- `get_points() -> list[TeachPoint]`：深复制点列表，示例 `controller.get_points()`。
- `get_tcp_pose(side: str) -> TcpPose`：side 只能 left/right，非法值 ValidationError；示例 `controller.get_tcp_pose("left")`。读取缓存，未配置 available=false、reason=not_configured，各坐标为 None。
- `poll_events() -> list[ControllerEvent]`：非阻塞取走当前事件，示例 `events = controller.poll_events()`。

RobotState 包含 axis_values（完整 J1–J6 字典）、speed_percent、connected、motion_status、current_program、current_point、UTC ISO timestamp、left_tcp_pose、right_tcp_pose。MotionStatus：disconnected/idle/moving/paused/error。TeachPoint 包含 name、axis_values、dwell_time 秒、description、recorded_at。事件含 event_type、message、timestamp、data。
事件至少包括 connected、disconnected、state_updated、motion_started、motion_paused、motion_resumed、motion_stopped、motion_finished、point_recorded、program_saved、error、command_completed。data 包含关联 command_id；异步错误含错误类型和说明。

TCP 使用 Station 世界坐标系，位置 mm，姿态 degree，采用固定轴 XYZ 欧拉角：R = Rz(rz) Ry(ry) Rx(rx)，奇异位置允许等价欧拉表示；不提供逆解或任意 XYZ 移动。Reference pose 同此格式，表示相对父 Frame 位姿。

UI 可用 QTimer 每 33–100ms 读取快照及事件。MockController 应使用独立内存状态、深复制和事件队列，写操作先返回 command_id，再产生完成事件；不得伪造 RoboDK 已连接。后端不导入 PySide6。调用示例：`controller.set_axis("J1", 30)`、`controller.jog("J2", 1, 5)`、`controller.record_point("P1")`、`controller.save_program("programs/demo.json")`。

## 调用规则与数据约定 V1.0

所有数值拒绝 bool、NaN、Infinity 和字符串；绝不截断。axis 必须是 J1–J6；value 和 step 使用该轴 Manifest 单位。set_all_axes 必须包含且仅包含六轴，全部校验后才执行。jog 的 direction 为整数 ±1，step>0，计算后的目标也必须在限位内。百分比夹爪范围在 0–100 内，实际范围以配置为准。

运动、home、set_speed、record_point 需要连接；文件操作、get_points、delete_point 可在断开时使用。connect/disconnect 可重复。暂停只允许 MOVING，继续只允许 PAUSED，stop 在无播放时幂等。暂停和停止必须通过控制信号优先处理，不能排在整段轨迹之后；等待正在进行的一次 API 调用返回后生效。播放时禁止再次播放、删除点、加载程序和手动运动；允许记录当前缓存快照和保存点列表。record_point 的 dwell_time 默认为 0 秒、description 默认为空串，记录时间为命令在 worker 执行的 UTC 时间。点名重复、删除不存在点或空程序播放为 ValidationError。save/load 的 path 为非空 str 或 pathlib.Path，相对路径相对进程工作目录；文件错误在后台 error 事件报告，加载失败保留原程序。

CommandResult 的 success=false 表示队列拒绝受理（例如控制器关闭），不会随后产生完成事件；success=true 表示受理。可在调用前识别的输入错误抛出统一异常，调用时检查与执行时状态可能变化，worker 必须再次校验。每个已受理命令恰好产生一个 command_completed 或 error 终态事件。播放命令的 command_completed 在整条轨迹完成或停止时产生，data.outcome 为 finished/stopped；后台 error 终结该命令。motion_* 是进度事件，使用播放命令的 command_id。自发断线等非命令事件 data.command_id=null。

RobotState 是可修改但独立的深复制数据对象；修改快照不控制机器人。后端必须在锁内调用 state.snapshot()。timestamp 是最后刷新时间，故断线后缓存可能过期；connected=false 时不能把旧位姿当作实时反馈。TcpPose.available=true 时六个坐标均为有限数值、reason=None；不可用时六个坐标均为 None，reason 为 not_configured/disconnected/read_error 等非空原因。get_tcp_pose 不触发设备查询。所有同步只读方法（除非法 side）无需连接，不抛通信异常。

零速表示推进时间为零，保持 MOVING 状态；它不等同于 pause 命令。恢复正速度后继续推进。运动时间和更新频率由后续 MotionEngine 配置，本接口不接受笛卡尔目标。

## 最小 UI Mock（仅文档示例，无 RoboDK）

```python
from queue import Queue, Empty
from uuid import uuid4
from backend.models import AXES, RobotState, CommandResult, ControllerEvent

class MockController:
    def __init__(self):
        self._state = RobotState(dict.fromkeys(AXES, 0))
        self._events = Queue()

    def get_state(self) -> RobotState:
        return self._state.snapshot()

    def record_point(self, name: str) -> CommandResult:
        # 仅演示 UI 的受理/事件关联，不宣称连接了仿真器。
        command_id = uuid4().hex
        self._events.put(ControllerEvent(
            "command_completed", "Mock recorded", data={"command_id": command_id}))
        return CommandResult(True, "Mock accepted", command_id)

    def poll_events(self) -> list[ControllerEvent]:
        events = []
        while True:
            try:
                events.append(self._events.get_nowait())
            except Empty:
                return events

controller = MockController()
receipt = controller.record_point("P1")
state = controller.get_state()
for event in controller.poll_events():
    assert event.data["command_id"] == receipt.command_id
```

此 Mock 只覆盖刷新及命令关联演示；其他按钮按上面的同名签名补充内存行为。多线程 Mock 同样需要锁；此例单线程供 UI 初始开发。
