# 成员 C · 上位机 UI（PySide6）

本目录实现文档中成员 C 的独立交付：一个不依赖 MuJoCo 后端、使用 `MockController` 即可启动和演示的示教器界面。

## 启动

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

也可在项目根目录直接运行：

```bash
.venv/bin/python main.py
.venv/bin/python main.py --mode mujoco
.venv/bin/python main.py --mode mock --run-mode program
```

生成验收截图：

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python main.py --screenshot docs/ui_preview.png
QT_QPA_PLATFORM=offscreen .venv/bin/python main.py --view workspace --screenshot docs/workspace_preview.png
```

## 已实现功能

- 精简的深石墨 + 工业橙界面：减少小字注释，仅保留关键状态、数值和操作。
- 顶部提供“手动运行 / 程序自动”模式切换：
  - 手动运行：直接操作六轴、末端 TCP、回零、急停和作业地图。
  - 程序自动：记录程序步骤、保存/加载程序并自动运行、暂停、继续、停止。
- 顶部“蓝牙连接”入口支持经典蓝牙 SPP 串口模块，固定 9600 波特率；数据使用手机可读的 UTF-8 JSON/CRLF 文本行。BLE 仍保留为后续扩展。
- J1–J6 数值输入、滑块、正负点动、限位显示、当前轴高亮。
- 3D 仿真接口已切换为 MuJoCo；UI 不再包含 RoboDK 文案或 API 依赖。
- 按真实拓扑绘制的 2D 机构预览：中央大转台（J1）→ 电动推杆（J2）→ 固定且始终水平的铝型材横梁 → 左右小转台（J3/J4）→ 左右夹爪（J5/J6）。
- 铝型材横梁刚性固定在推杆上，任何 J1 姿态都不倾斜；左右夹爪随横梁同步升降。
- 400 × 700 mm 作业地图：Ø50 × H80 mm 圆柱物料、圆心间距 100 mm，左侧 A1–A5 取料，右侧 B1–B5 轴对称放料。
- 按图示 7 步流程自动搬运：`复位 → 夹 A1–A2 → 放 B1–B2 → 夹 A3–A4 → 放 B3–B4 → 夹 A5 → 放 B5`。
- 每只夹爪按一次夹取两件建模；夹爪行程范围为 56–76 mm（56 mm 夹紧、76 mm 张开），任务步骤栏、物料状态和进度同步显示。
- 提供可直接播放的 2D SVG 矢量动画 [`docs/robot_2d_animation.svg`](../../docs/robot_2d_animation.svg)，可在 3D 视图工具栏或“视图”菜单中打开。
- 双末端 TCP 的 X/Y/Z/RX/RY/RZ 显示与可编辑输入区；由于 UI 不实现 IK，应用按钮仅提交请求并明确提示。
- 速度倍率 5–100%、六轴回零、模拟急停。
- 示教点记录、命名、选择、改名、删除、清空。
- 轨迹播放、暂停/继续、停止、进度和当前示教点联动。
- 示教程序 JSON 保存/加载。
- 内置 4 个示例示教点，方便不接后端时直接演示。
- 键盘：`Ctrl+R` 记录、`Ctrl+S` 保存、`Ctrl+O` 加载、`F5` 播放、`Space` 暂停、`Esc` 停止、`Ctrl+1` 返回 3D、`Ctrl+2` 打开作业地图、`Ctrl+Shift+S` 打开 SVG 动画。

## 文件说明

| 文件 | 作用 |
|---|---|
| `main_window.py` | 主窗口、顶部栏、导航、菜单、整体布局和样式 |
| `joint_panel.py` | J1–J6 控制、点动、回零、急停和速度倍率 |
| `tcp_panel.py` | TCP 位姿显示与输入，保留 IK 后端接口 |
| `teach_panel.py` | 示教点表格、轨迹播放、JSON 保存/加载 |
| `mock_controller.py` | UI 独立开发使用的模拟控制对象 |
| `widgets.py` | 工业风自定义绘制组件与机构预览 |
| `workspace_view.py` | 400 × 700 mm 作业地图、物料状态和自动搬运演示 |
| `connection_dialog.py` | 真实机器人蓝牙连接配置对话框（接口预留） |
| `../../docs/robot_2d_animation.svg` | 可独立打开播放的 2D SVG 机构动画 |

## UI → 后端接口映射

UI 只依赖以下对象。接入成员 B 时，用 `RobotController` 替换 `MockController`，尽量保持方法、信号和数据结构不变。

### 方法

| UI 操作 | 控制接口 |
|---|---|
| 滑块/输入框改变关节 | `set_joint(axis: str, value: float)` |
| 切换左/右 TCP | `set_active_tcp_side(side: str)` |
| 点动按钮 | `nudge_joint(axis: str, direction: int, multiplier: float = 1.0)` |
| 速度倍率 | `set_speed(percent: int)` |
| 六轴回零 | `home_all()` |
| 急停 | `emergency_stop()` |
| 记录示教点 | `record_point(name: str)` |
| 重命名 | `rename_point(point_id: str, name: str)` |
| 删除 | `delete_point(point_id: str)` |
| 播放/继续 | `start_playback()` |
| 暂停 | `pause_playback()` |
| 停止 | `stop_playback()` |
| 保存程序 | `save_program(path)` |
| 加载程序 | `load_program(path)` |
| 开始 5 件物料搬运 | `start_material_task()` |
| 停止物料搬运 | `stop_material_task()` |
| 复位物料工位 | `reset_material_task()` |

### 信号

| 信号 | 载荷 |
|---|---|
| `state_changed` | `{"J1": 0.0, ..., "J6": 0.0, "speed": 55, "playback_state": "idle", "active_point_id": None}` |
| `tcp_changed` | `{"X": 0.0, "Y": 0.0, "Z": 0.0, "RX": 0.0, "RY": 0.0, "RZ": 0.0}` |
| `speed_changed` | `int` |
| `points_changed` | `list[dict]` |
| `playback_state_changed` | `"idle" / "playing" / "paused"` |
| `playback_progress_changed` | `(current_index: int, total: int)` |
| `materials_changed` | `list[dict]`，物料 A/B 工位与 `pending/carrying/placed` 状态 |
| `material_task_state_changed` | `(state: str, active_material_ids: list)` |
| `material_task_progress_changed` | `(completed: int, total: int)` |
| `material_task_step_changed` | `(step_index: int, label: str)` |
| `event_raised` | `(message: str, level: str)`，level 为 `info/success/warning/danger` |

### 示教点结构

```json
{
  "id": "uuid-short",
  "name": "示教点 01",
  "joints": {"J1": 0.0, "J2": 0.0, "J3": 0.0, "J4": 0.0, "J5": 0.0, "J6": 0.0},
  "tcp": {"X": 0.0, "Y": 0.0, "Z": 0.0, "RX": 0.0, "RY": 0.0, "RZ": 0.0},
  "created_at": "2026-12-14 13:20:00",
  "status": "已示教"
}
```

## 演示建议

1. 在顶部选择“手动运行”，拖动 J1 观察横梁整体旋转，拖动 J2 观察铝型材同步升降，J3/J4/J5/J6 分别观察左右小转台和夹爪。
2. 切换到“作业地图”，核对 A1–A5、B1–B5 工位及 Ø50 / H80 / 100 mm 间距；点击“返回 3D”或顶部“3D 机构”可回到仿真视图。
3. 点击“开始 5 件搬运”，观察 `A1–A2 → A3–A4 → A5` 分组、左右夹爪同步升降、横梁方向、步骤栏和进度条联动。
4. 切换到“程序自动”，记录当前位姿为程序步骤，点击“运行程序”自动执行，并可暂停、停止、保存或加载程序。
5. 在 TCP 区切换左爪/右爪，输入坐标并点击“应用位姿”，界面会明确提示该功能等待后端 IK。

## 边界说明

- 二维机构图和作业地图是 UI 预览，不是运动学或碰撞仿真；三维仿真由 MuJoCo 场景提供。
- UI 不直接导入 MuJoCo SDK，也不负责三维物理仿真；后端负责同步六轴状态与轨迹。
- 当前夹爪开合按毫米建模，范围为 56–76 mm；流程采用 76 mm 张开、56 mm 夹紧。
- 真实机器人当前通过 `ClassicSppTransport + pyserial` 使用经典蓝牙 SPP 9600；需先在系统配对模块并选择对应串口。无硬件时会明确报错，不会伪造连接成功。
- 物料搬运演示使用 `MockController` 时序，用于 UI 验收；实际 J1/J2/J3/J4 转角、分段升降、夹持时序和碰撞检查由成员 B 的后端实现。
- 草图中的转动行程参考为：大转台 163.8°，左侧小转台 180°，右侧小转台 163.8°；当前模拟展示步骤顺序，不替代后端精确轨迹。
- 右侧放料点按工作台纵向中心线轴对称：`(x, y) → (-x, y)`，因此 B1–B5 与 A1–A5 一一对应且顺序不反转。
