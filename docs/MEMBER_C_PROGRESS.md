# 成员 C · 上位机 UI 进度同步

更新日期：2026-12-14

## 当前进度

成员 C 的 PySide6 上位机原型已完成，可脱离 RoboDK 使用 `MockController` 独立运行和演示。

### 已完成

- 工业风主界面、菜单、状态栏和整体布局。
- J1–J6 关节控制：滑块、数值输入、点动、限位、回零和模拟急停。
- 机构预览已按当前机械结构修正：
  - J1：中央大转台，驱动整套上部机构旋转。
  - J2：中央电动推杆，驱动铝型材横梁和左右执行端同步升降。
  - 铝型材横梁刚性固定在推杆上，始终保持水平，无倾斜自由度。
  - J3/J4：左右小转台旋转。
  - J5/J6：左右夹爪开合，工艺值采用张开 55 mm、夹紧 48 mm。
- 400 × 700 mm 作业地图：
  - 物料 Ø50 × H80 mm，圆心间距 100 mm。
  - 左侧 A1–A5，右侧 B1–B5。
  - 右侧按工作台纵向中心线轴对称，`(x, y) → (-x, y)`。
- 按图示工艺完成 7 步自动搬运演示：
  1. 复位
  2. 夹 A1–A2
  3. 放 B1–B2
  4. 夹 A3–A4
  5. 放 B3–B4
  6. 夹 A5
  7. 放 B5
- 双末端 TCP 显示/输入，可切换左爪、右爪。
- 示教点记录、命名、删除、轨迹播放、暂停、停止、JSON 保存/加载。
- 示例程序、运行截图和接口说明。

## 运行方式

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

当前依赖：`PySide6>=6.9,<6.10`。

## 给成员 A（模型/RoboDK）的接口需求

请提供并确认：

- `robot_station.rdk`
- `station_manifest.json`
- 六个轴对应的 RoboDK 对象/关节名称
- 各轴零位、正方向、限位和单位
- 工作台坐标系原点，以及 400 × 700 mm 平面相对中央大转台的位置
- 左右小转台中心距、夹爪 TCP 坐标和横梁安装高度

UI 当前明确假设：

- 铝型材横梁在 J1 旋转和 J2 升降过程中始终水平。
- 左右执行端与横梁同步升降，不存在左右独立 Z 轴。
- 右侧放料位与左侧同一 Y 坐标，仅 X 坐标取反，不是绕平台中心旋转 180°。

## 给成员 B（控制/仿真后端）的接口需求

接入时建议直接替换 `MockController`，保持以下接口与信号不变：

- `set_joint`、`nudge_joint`、`set_speed`、`home_all`、`emergency_stop`
- `record_point`、`rename_point`、`delete_point`
- `start_playback`、`pause_playback`、`stop_playback`
- `save_program`、`load_program`
- `set_active_tcp_side`
- `start_material_task`、`stop_material_task`、`reset_material_task`

信号：

- `state_changed`
- `tcp_changed`
- `speed_changed`
- `points_changed`
- `playback_state_changed`
- `playback_progress_changed`
- `materials_changed`
- `material_task_state_changed`
- `material_task_progress_changed`
- `material_task_step_changed`
- `event_raised`

详细字段说明见 `teach_pendant/ui/README_ui.md`。

## 待联调确认

- 将 UI 中的任务动画替换为后端真实轨迹。
- 按草图标定大转台 163.8°、左侧小转台 180°、右侧小转台 163.8°的实际分段角度和方向。
- 确认 A1–A5、B1–B5 在 RoboDK 工作台坐标系中的精确坐标。
- 确认双件夹爪中心与两件物料中心距的对应关系。
- 验证暂停、停止、回零和急停在真实仿真流程中的线程安全与状态一致性。
