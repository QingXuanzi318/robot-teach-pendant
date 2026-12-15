> **团队更新：主仿真路线已由 RoboDK 改为 MuJoCo。** RoboDK API 在当前环境受许可证限制；现使用项目内 MuJoCo Python 依赖和内嵌 3D 模型。A 的原 Station/STEP 完整保留，模型已转换为 MJCF + OBJ 并随仓库提供。

## 组员下载与启动（Windows / Python 3.11）

本成果在 `integration/ui-backend` 分支，请下载该分支或执行：

```powershell
git clone --branch integration/ui-backend https://github.com/QingXuanzi318/robot-teach-pendant.git
cd robot-teach-pendant
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-ui.txt -r requirements-mujoco.txt
.\.venv\Scripts\python main.py --mode mujoco
```

启动后示教器内直接显示 MuJoCo 3D，支持关节控制、点动、回零、示教保存加载与轨迹播放/暂停/继续/停止。无需安装 RoboDK、桌面 MuJoCo 2.0 或 CAD 转换工具。九份 OBJ、robot.xml 和 mapping.json 已纳入仓库，直接下载即可使用。

纯 Python 验证：`python -m examples.mujoco_smoke_test`。测试安装 `requirements-dev.txt` 后执行 `python -m pytest -q`。CAD 源模型变化后才需安装 `requirements-model-tools.txt` 并运行转换脚本，详见 [MuJoCo 说明](simulation/mujoco/README.md)。Ubuntu 使用 `.venv/bin/python`，本次实际验证平台为 Windows。

当前是运动学仿真，不是物理抓取/碰撞验收。自动搬运仍待接入。离屏截图存在中文字体方框的已知问题，不能据此宣称桌面字体验收通过。RoboDK 可选旧实现保留，当前两项真实集成测试默认跳过。未修改桌面既有 MuJoCo 项目。

---

# 示教再现机器人上位机

成员 C 负责的 PySide6 上位机 UI 原型。

- 启动：`python main.py`
- UI 说明与后端接口：[`teach_pendant/ui/README_ui.md`](teach_pendant/ui/README_ui.md)
- 机构视图：[`docs/ui_preview.png`](docs/ui_preview.png)
- 400 × 700 mm 作业地图：[`docs/workspace_preview.png`](docs/workspace_preview.png)
- 2D SVG 动画：[`docs/robot_2d_animation.svg`](docs/robot_2d_animation.svg)
- 成员 C 进度与 A/B 接口同步：[`docs/MEMBER_C_PROGRESS.md`](docs/MEMBER_C_PROGRESS.md)
- 真实机器人蓝牙接口预留：[`docs/contracts/BLUETOOTH_INTERFACE.md`](docs/contracts/BLUETOOTH_INTERFACE.md)

本阶段为本地仿真演示；三维仿真由内嵌 MuJoCo 提供，不连接真实控制器、电机、伺服驱动器或蓝牙。

## 双模式集成启动（Phase 2.5）

安装 UI 可选依赖：`python -m pip install -r requirements-ui.txt`。

- `python main.py --mode mock`：成员 C 原有完整 UI 演示。
- `python main.py --mode fake`：RobotController + FakeAdapter 基础六轴联调，示教/轨迹/搬运待接入。

详见 [集成说明](docs/integration/UI_BACKEND_INTEGRATION.md)。纯后端测试依然不要求 PySide6；Qt 测试独立位于 tests/qt。

## 当前推荐：MuJoCo

已改用无需 RoboDK 许可的 MuJoCo 后端。安装 `requirements-mujoco.txt` 和 `requirements-ui.txt` 后运行 `python main.py --mode mujoco`。原 UI、Controller、轨迹服务和 Fake 均保留；详见 [MuJoCo说明](simulation/mujoco/README.md)。RoboDK 模式保留为可选历史实现。
