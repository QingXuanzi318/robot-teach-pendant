# MuJoCo 仿真后端

当前主仿真路线改为 MuJoCo，RoboDK 文件和已有代码保留，不再以 RoboDK 许可证作为演示前提。桌面旧 MuJoCo 2.0 项目未修改；项目 .venv 使用 mujoco 4.1.0。

## 启动

```powershell
.\.venv\Scripts\python -m pip install -r requirements-ui.txt -r requirements-mujoco.txt
.\.venv\Scripts\python main.py --mode mujoco
```

打开两个窗口：原 PySide6 示教器 + MuJoCo 三维模型。六轴、点动、速度、home、记录、删除、保存加载和播放暂停停止沿用 RobotController。TCP 来自 MuJoCo site 正运动学，不再使用 Mock 坐标。自动搬运仍待实现，重命名仍遵循 V1.0 的限制。

无界面验收：`python -m examples.mujoco_smoke_test`；带三维窗口验收加 `--viewer`。完整测试 `python -m pytest -q`；缺少可选 MuJoCo 时专项测试跳过。

## 模型来源和单位

robot.xml 为分支 MJCF，meshes 中九个 OBJ 由成员 A 的 STEP 转换。保留 A 的源文件，模型挂载位置来自其 build_station.py。J1/J2 为共享轴；J3/J5 左支，J4/J6 右支。六个逻辑轴对应八个物理关节，夹爪双指各一个 slide。mapping.json 独立描述 MuJoCo joint/site 映射，不修改已冻结的 RoboDK Manifest 格式。

界面旋转 deg、线性 mm；MuJoCo 使用 rad/m。夹爪76mm装配姿态为物理零偏移，56～76mm开口变化由双指各半沿 ±X 运动，比例来源于 A 的构建脚本，不是自行推测。TCP site 位置和初始45°朝向来自 A 的配置说明。

MJCF 中的惯量/质量仅为使模型可编译的占位值。当前使用 qpos + mj_forward 的运动学显示，不运行 mj_step，不声称动力学、碰撞、重力、抓取或实际硬件控制通过。网格纯视觉，关闭接触。viewer 为显示窗口，机器人位置权威来源仍是 Controller；不要在 viewer 内用鼠标拉机器人当控制命令。

## 重建

仅模型维护人员需安装 requirements-model-tools.txt，然后执行：

```powershell
.\.venv\Scripts\python simulation/mujoco/tools/build_model.py
```

已有 OBJ 不重复转换；源 STEP 改变时需明确移除对应生成 OBJ 后重建。CAD 工具不属于运行时依赖。首次转换发现当前 OCP 8 的 TopoDS.Face 与其他静态 API 命名不同，脚本已按当前固定版本验证。

## 验证结果

Windows Python 3.11.9。MuJoCo 三维窗口实际启动成功；九组网格离屏渲染检查完成。初始 TCP：左(-398.38481605,-0.60481605,155)mm，右(363.17518395,-0.60481605,155)mm，偏航45°。测试验证共享升降、左右分支隔离、旋转、夹爪对称、单位/限位、断连重连、状态隔离；独立程序完成记录/保存/加载/播放/暂停/继续/停止。Qt 模式真实 TCP 显示测试通过。

当前完整结果189 passed、2 skipped；两个跳过项是受许可限制的 RoboDK 真实集成测试，不能描述为 MuJoCo 测试跳过。没有以此替代实际机械结构或抓取可达性验证。三维外观已查看，仍建议老师演示前由人检查完整桌面操作。

## 内嵌三维视图

`main.py --mode mujoco` 现在直接在示教器“机构视图”区域显示 MuJoCo 3D，不再自动弹出第二个模型窗口。拖动旋转、滚轮/按钮缩放，支持透视/正视/侧视。渲染线程持有独立的只读显示模型，按 Controller 缓存快照更新；不访问 Adapter，不构成第二个控制源。请求按最新状态合并；关闭时清理渲染器及线程。新增测试验证首帧、轴值变化后的图像变化和线程退出；完整结果189 passed、2 skipped（RoboDK）。
