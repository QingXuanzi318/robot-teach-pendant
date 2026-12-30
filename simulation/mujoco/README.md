# MuJoCo 仿真后端

## 启动

在仓库根目录执行以下命令。

```powershell
.\.venv\Scripts\python -m pip install -r requirements-ui.txt -r requirements-mujoco.txt
.\.venv\Scripts\python main.py --mode mujoco
```

示教器内嵌三维视图，支持拖动旋转、滚轮缩放和视角切换。RobotController 负责点动、回零、示教和回放。渲染线程用独立模型显示控制器快照，界面 TCP 取自后端的 MuJoCo site。

## 双腕安装与坐标

[工作站资产](../../teach_pendant/station/assets/)中的九组 STEP 对应 meshes 下的九个 OBJ。两端共用同一份 `wrist_extension.stl`，顶面中心为局部原点，大孔端朝上，单位 mm。两个加长件固定在横梁转接件下方，随 J1 转动、随 J2 升降。舵机支架、腕轴、手爪和 TCP 均下移 90 mm。

以底板底面为 Z = 0。J2 从回零位置向上伸出 0～100 mm。

| 部位 | 回零高度 (mm) | 升至最高 (mm) |
| --- | ---: | ---: |
| 加长件上端面 | 295 | 395 |
| 加长件下端面 | 205 | 305 |
| 腕轴原点 | 153 | 253 |
| 双爪夹持中心 TCP | 65 | 165 |
| 指尖最低点 | 56 | 156 |

初始左、右 TCP 的 XY 分别为 (−398.385, −0.605)、(363.175, −0.605) mm，偏航均为 45°。J3、J4 各自转动本侧腕部。J5、J6 在 56～76 mm 之间调节，双指沿工具 ±X 各移动开口变化量的一半。`mapping.json` 把六个逻辑轴映射到八个关节，并将角度、毫米转换成弧度、米。

## 验证与重建

- 运行 `python -m examples.mujoco_smoke_test` 检查示教与回放，附加 `--viewer` 可打开独立窗口。
- 运行 `python -m pytest -q` 检查同步升降、独立转腕、指尖高度、限位与界面显示等行为。
- 更新 STEP 后，安装 `requirements-model-tools.txt`，移除对应的旧 OBJ，再运行 `python simulation/mujoco/tools/build_model.py`。脚本复用已有 OBJ，重新生成 robot.xml 和 mapping.json。腕部与手指网格保留原建模坐标，加长偏移在腕部挂载位置应用一次。

当前模型使用 `mj_forward` 计算位姿，网格关闭碰撞接触。实际抓取需另行核对工作面标高、夹持和避障。
