# 示教再现机器人上位机

成员 C 负责的 PySide6 上位机 UI 原型。

- 启动：`python main.py`
- UI 说明与后端接口：[`teach_pendant/ui/README_ui.md`](teach_pendant/ui/README_ui.md)
- 机构视图：[`docs/ui_preview.png`](docs/ui_preview.png)
- 400 × 700 mm 作业地图：[`docs/workspace_preview.png`](docs/workspace_preview.png)

本阶段为本地仿真演示，不连接真实控制器、电机、伺服驱动器或蓝牙。

## 双模式集成启动（Phase 2.5）

安装 UI 可选依赖：`python -m pip install -r requirements-ui.txt`。

- `python main.py --mode mock`：成员 C 原有完整 UI 演示。
- `python main.py --mode fake`：RobotController + FakeAdapter 基础六轴联调，示教/轨迹/搬运待接入。

详见 [集成说明](docs/integration/UI_BACKEND_INTEGRATION.md)。纯后端测试依然不要求 PySide6；Qt 测试独立位于 tests/qt。
