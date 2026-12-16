# UI 与后端集成（Phase 2.5）

## Git 与保留范围

从 ee114269b54cc5e9afa459e1400ed629c128bae3 的 feature/backend-core 创建 integration/ui-backend，合并 origin/main 的 7bb9d6865c0fef9d1c1cfe72f94cbb3f231106d5。双方是本项目独立 root commit，无共同祖先，使用 allow-unrelated-histories。本地合并提交 544d03f。冲突为 .gitignore 和 requirements.txt：合并忽略规则，标准库后端依赖保留，PySide6 移至 requirements-ui.txt。main 未修改，未推送集成分支。

成员 C 的 MockController、布局、作业地图、程序样例和原说明保留。修改仅为模式注入、动态轴配置、状态来源、TCP 空状态、功能禁用和关闭清理。Mock 模式仍用其原播放器和物料定时器。

## 实际代码结构与完整 UI 接口映射

main.py 处理启动/Qt 插件兼容；MainWindow 组装 JointPanel、TCPPanel、TeachPanel、RobotView、WorkspacePanel。joint_panel 的 slider/spin/stepper 会直接调用控制器；teach_panel 同时读取 points 和 playback_state；workspace_view 读取 joints/materials/material_task_state；main_window 菜单快捷键也调用控制器，不能只禁用按钮。

| UI 实际入口/属性 | Fake 模式映射/行为 |
|---|---|
| set_joint(axis,value) | 滑块请求先在 bridge 按轴覆盖，50ms 周期提交 backend.set_axis |
| nudge_joint(axis,direction,multiplier) | backend.jog，step 来自 bridge 明确的 UI 配置 1.0 × multiplier |
| home_all | backend.home，清除尚未受理的滑块请求 |
| set_speed | bridge 合并后 backend.set_speed |
| emergency_stop | 清除未受理请求并提交 disconnect；只是模拟停止，不是硬件急停 |
| state_snapshot / joints / speed | RobotController 缓存，六轴平铺为 J1–J6，speed_percent 映射 speed |
| tcp / tcp_for / active_tcp_side | get_tcp_pose，字段转为大写，附 available/reason；None 保留 |
| set_active_tcp_side | 纯显示选择，发送 TCP/state 信号，不触发运动 |
| select_axis / _selected_axis | 纯 UI 高亮，不触发运动 |
| points / playback_state | 空列表 / unavailable，绝不填入 Mock 示教点 |
| record_point / rename_point / delete_point / clear_points | 明确提示待接入，面板禁用；快捷键同样提示 |
| start_playback / pause_playback / stop_playback | 明确提示待接入，无运动定时器 |
| save_program / load_program | 明确提示待接入，不写入 Fake 正式程序 |
| materials | 从 UI 演示工位构造的静态 pending 列表，只画地图 |
| material_task_state / active_material_id(s) | unavailable / 空，未开始任务 |
| start_material_task / stop_material_task / reset_material_task | 待接入，无 Mock 自动搬运定时器 |
| close | 停止 Qt timer，清除未受理请求，等待 controller worker 断开并退出 |

| Qt Signal | Fake 来源 |
|---|---|
| state_changed(dict) | 50ms Qt 主线程读取后端缓存，附 connected/motion_status/source |
| tcp_changed(dict) | 缓存 TCP 或显示侧切换 |
| speed_changed(float) | 后端真实倍率，不将 0 截断为 5 |
| event_raised(str,str) | 同步拒绝和后端 error 转 danger，未实现转 warning |
| points_changed(list) | 保留接口，本阶段不伪造记录 |
| playback_state_changed(str) / playback_progress_changed(int,int) | 保留接口，静态 unavailable，无进度 |
| materials_changed(list) | 保留静态物料，无抓取更新 |
| material_task_state_changed(str,list) / material_task_progress_changed(int,int) / material_task_step_changed(int,str) | 保留接口，无任务或虚假进度 |

## 线程和命令

RobotController 不导入 Qt，使用一个非 daemon worker 串行访问 Adapter。get_state 深复制缓存，poll_events 非阻塞。命令受理生成 command_id，每条已受理命令仅一个 command_completed/error 终态；后台异常记录 logging 并发送错误，连接错误显示断开。close 拒绝新命令，处理完已受理队列后断开并 join，超时明确抛错。

Bridge 的 50ms QTimer 在 Qt 主线程刷新。每轮最多保留每轴一个尚未受理的值；等待上一批终态后再提交下一批，滑块不会无限塞入后端。合并发生在受理前，因此不取消已受理 command_id。JointRow._syncing 与速度 blockSignals 阻止反馈回路。显示以已执行缓存为准，错误后下一次刷新恢复正确值。点动按 worker 最新状态计算，避免连续点动丢失。慢 API 在途无法强制中断，本阶段 Fake 操作为即时操作。

## 演示参数

fake_manifest.json 和原有147项测试不变。新增 ui_demo_manifest.json：DEMO_ONLY，J1/J3/J4 -180～180 deg，J2 0～420 mm，J5/J6 0～80 mm。所有 home_value 为演示配置回零值 0，不是实际机械零位。Fake 默认从配置 home 启动；原 Mock 演示初始姿态仍为 J2=285、J5/J6=55，未自动当作 home。夹爪 Frame 比例仍仅为演示占位，不用于几何仿真。UI 行范围和单位来自当前 Manifest，点动步长明确 UI 配置为 1.0 单位。Fake 速度控件支持 0～100，Mock 保留 5～100；设置说明修正夹爪百分比残留。

## 启动

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt -r requirements-ui.txt
.\.venv\Scripts\python main.py --mode mock
.\.venv\Scripts\python main.py --mode fake
```

纯后端测试无需装 Qt：`python -m pytest -q --ignore=tests/qt`。Qt 测试无 PySide6 时跳过。自动化：`QT_QPA_PLATFORM=offscreen`（PowerShell 用 `$env:QT_QPA_PLATFORM='offscreen'`）后执行 pytest 或 main.py --mode fake --screenshot _tmp/fake.png。默认模式 mock；Fake 失败明确报错，不回退 Mock。

## 已完成与未完成

已接通六轴、点动、倍率、配置 home、二维机构及作业地图状态刷新、数据源和连接状态。TCP unavailable 时字段禁用并显示 N/A，应用位姿禁用。未实现真实正/逆解、轨迹、示教存取、自动搬运、RoboDK 三维模型、碰撞或硬件通信。

UI 旧点格式 id/name/joints/tcp/created_at/status 对应未来后端 TeachPoint.name/axis_values/recorded_at；id 仅 UI 稳定选择键，name 是后端唯一标识。后续 bridge 维护 id↔name 映射，重命名需团队明确 API（V1 尚无 rename）。UI 程序 schema_version=1 但含 name/speed/current_joints/points，不能仅凭版本视为后端 Trajectory 格式。未来显式导入转换并严格校验完整六轴/单位；统一正式保存为后端格式，不维持第二套正式播放器。旧无时区时间须明确转换规则，不能静默猜测；Mock TCP 不能导入为真实 TCP。

Mock 的 start_material_task 以 1–2/3–4/5 分组，_mission_joint_targets 根据组中心 atan2 计算演示角度，使用升降330和夹爪55/48等演示量，_material_timer 独立插值并变更物料状态。stop/reset 还直接修改演示状态和关节，故 Fake 不调用。未来独立 MaterialTaskManager 生成受校验的阶段目标，复用 MotionEngine 的串行更新、暂停停止和事件；不建立第二套运动引擎。实际取放位置、两爪同步可达性、行程、夹持开口和安全高度需成员 A 验证。

未来 RoboDKAdapter 仍由 RobotController 同一个 worker 管理，bridge 无须调用 RoboDK；TCP 由 Station 返回绝对位姿后转换，同一不可用协议继续适用。

## 验证与限制

Windows Python 3.11.9 + PySide6 6.9.3；沿用 main.py 中文目录 Qt 平台插件 ASCII 临时目录兼容逻辑。两个模式均完成 offscreen 启动及截图，未出现插件加载错误；未搬迁项目目录。字体仍沿用成员 C 设置，offscreen 字符显示不代表所有桌面字体环境一致。

自动化涵盖原后端回归、异步受理及终态、慢 adapter 缓存非阻塞、线程串行/清理、Qt 六轴/范围单位/反馈/限位恢复/TCP/Mock 保存与任务入口。桌面人工交互验收尚未执行；真实 RoboDK 集成尚未执行。二维绘图只是 UI 预览。

## Phase 3 增量结果

原 bridge 现已接入后端示教记录/删除/清空、正式 JSON 保存加载、播放暂停继续停止。name 同时作为 UI id，axis_values 转 joints，recorded_at 转 created_at；不导入 Mock TCP。桥接在 Qt 主线程启用原示教面板，不改成员 C 的面板业务逻辑。rename 继续明确拒绝（冻结 V1.0 无该接口）；自动搬运仍待 MaterialTaskManager。原先“示教禁用”的 Phase 2.5 描述是阶段历史状态，当前 Fake 模式已启用。

后端 MotionEngine 是纯插值对象，Controller 原 worker 驱动；不创建第二套 Adapter 线程。motion_progress 转 Qt playback_progress_changed，缓存状态映射 idle/playing/paused。程序保存只使用后端正式格式，旧 Mock 文件必须显式转换后再导入。详见 README_backend.md 的 Phase 3 章节。

## 成员 A Station 参数衔接

远程 A 的 Station 已快进合并，本地基线 b65cd4e。保留原演示模式，新增按 A 的 Manifest 运行 Fake 参数联调：

```powershell
.\.venv\Scripts\python main.py --mode fake --manifest teach_pendant/station/station_manifest.json
```

这仍是 FakeAdapter 内存模拟，顶部明确显示“Station参数 · 非RoboDK连接”。轴范围、单位、home 直接来自 A 的配置，不修改 A 的模型/Manifest。J1=-135～135 deg，J2=0～100 mm，J3/J4=0～180 deg，J5/J6=56～76 mm、home=76。ui_demo_manifest 的夹爪范围已同步为 56～76 mm；J2=285、J3负角、夹爪48等旧示教值不适用于 A 的模型，导入时明确拒绝，不截断、不自动映射。

A 的两个 TCP Frame 名称不能让 FakeAdapter计算坐标，因此仍显示 N/A（simulation_pose_unavailable）。Station 文件按 Manifest 所在目录解释为 robot_station.rdk。已添加交付文件存在性、Schema/运行时配置、六轴边界/home、旧程序超限拒绝及 Qt 范围/home 联调测试。下一步需开发真实 RoboDKAdapter，连接本机 RoboDK 仿真会话，读取机制关节和 TCP，并验证模型层级；本次未执行真实 RoboDK 控制。A 文档中的机械参数及自测结论是其交付说明，不等同于本机复验通过。

## 手动 / 程序自动与蓝牙预留（UI 精简）

- 顶部“手动运行 / 程序自动”切换实际控制 `TeachPanel` 显示：手动模式直接操作六轴和作业地图；程序自动模式记录并运行程序步骤。
- `--run-mode manual|program` 可用于启动时指定模式。
- 顶部“蓝牙连接”打开经典蓝牙 SPP 配置窗口，默认 9600 波特率，可枚举并打开已配对串口。
- 实际传输位于 `backend/adapters/bluetooth_adapter.py` 的 `ClassicSppTransport`，使用 pyserial 与手机可读的 UTF-8 JSON/CRLF 文本帧；协议见 `docs/contracts/BLUETOOTH_INTERFACE.md`。
