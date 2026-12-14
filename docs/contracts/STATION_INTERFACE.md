# Station 接口 V1.0：成员 A 交接

交付 robot_station.rdk、已确认 station_manifest.json、参数来源/版本和人工验收记录。当前 example 是不能通过校验的待填写模板；fake_manifest 全部为 DEMO_ONLY，不能用作真实参数。

机构必须为 Base → J1 → J2 → Crossbeam；左分支 J3/J5，右分支 J4/J6。禁止串联六轴。J1 中央旋转 deg；J2 共享升降 mm；J3 左旋转 deg；J4 右旋转 deg；J5/J6 左右夹爪 mm 或 percent。每轴提供 min/max/home、零位实物定义、正方向、旋转中心、局部轴方向。

Frame 使用唯一、稳定、非空名称；必须与 manifest 完全一致。建议每个驱动使用专属 Reference Frame，局部 Z 对齐运动轴。父子树负责共享运动传递。不得重复驱动同一自由度。Mechanism 必须支持关节操作，提供零起始 joint_index 与实际关节单位；不能假定 Item 都是 Robot。

frame_pose：control 包含 mode、reference_value、reference_pose_rule="explicit"、非空 targets。每个 target 包含 item_name、motion_type(rotation/translation)、axis_local(x/y/z)、direction(±1)、scale(正数)、reference_pose([x,y,z,rx,ry,rz])。reference_pose 是固定相对父 Frame 的基准，位置 mm、姿态 degree，R=Rz Ry Rx。目标为 baseline * 局部变换((value-reference_value)*direction*scale)。重连仍使用配置基准，不重新采样当前位姿为零位。

mechanism_joint：control 包含 mode、item_name、joint_index、direction、scale、reference_value；映射关节值=(逻辑值-reference_value)*direction*scale。基准关节零值必须在模型定义中确认。

percent 到 mm 的比例必须由机械设计确认填写 scale。两个夹爪指爪可配置两个 targets，方向相反，各自独立基准。不得使用演示比例。TCP 使用 left/right 名称或 null；null 明确表示不可用。TCP 绝对坐标相对 Station 世界坐标，Frame 原点位于各夹爪约定工具点，方向需提供图示。

真实配置 purpose=REAL，simulation_only=true，station.file 指向 Station。相对路径后续按 manifest 所在目录解析。校验入口 load_manifest(path, for_real=True)。Python 校验包含跨字段约束；JSON Schema 为编辑器结构提示，不能代替 Python 严格校验。名称无法仅凭 JSON 证明存在，后续连接必须检查 Item 与类型。

验收时仅仿真：逐轴 home→小正值→小负值/合法最小值→home，核对方向、量纲、限位、旋转中心；J1/J2 带动两分支，J3/J5 不影响右侧，J4/J6 不影响左侧；夹爪对称联动；记录 TCP 世界坐标；断开重连后同值位姿不漂移。未提供 Station 前不能声明实际集成通过。

## 固定基准计算规则

V1.0 仅允许 reference_pose_rule="explicit"：每个 target 必须填写固定的相对父 Frame 位姿。该 Frame 原点就是旋转中心，局部 x/y/z 是运动轴；旋转中心不在原点时由成员 A 调整层级和 Frame，后端不猜偏心变换。

```text
delta = (target_value - reference_value) * direction * scale
旋转：T_target = T_reference @ R_local(delta)
平移：T_target = T_reference @ Translation_local(delta)
```

Adapter 内将旋转 degree 转 radian，将映射后的平移解释为 mm。scale 约定为正的非零幅值，符号统一由 direction 表达。reference_value 是基准位姿对应的逻辑读数，不必等于 home_value。不得基于当前位姿累加；连接或重连不得采样当前位姿作为真实零位。实际零位未确认必须保留 TODO 标记并拒绝运行。Mechanism 的物理关节输出为 delta（角度 deg 或位移 mm），要求模型的物理零值已经确认；joint_index 从 0 开始。

同一 Frame 不允许被多个 target 重复驱动；同一机构的同一 joint_index 不允许被多个逻辑轴占用，不同 joint_index 可共享机构 Item。frame_pose 和 mechanism_joint 的字段不能混用。真实类型与层级由后续连接阶段验证。

## 完整配置示例（全部为 DEMO_ONLY）

以下与 config/fake_manifest.json 相同，所有名称、范围、比例和姿态仅为演示，不是已确认机械参数。成员 A 应从 station_manifest.example.json 的 TODO 模板填写实际配置，不能把此示例改个 purpose 后用于实机模型。

```json
{
  "schema_version": 1,
  "purpose": "DEMO_ONLY",
  "station": {
    "file": null,
    "simulation_only": true
  },
  "axes": {
    "J1": {
      "label": "中央底座旋转 DEMO_ONLY",
      "motion_type": "revolute",
      "unit": "deg",
      "min_value": -180,
      "max_value": 180,
      "home_value": 0,
      "control": {
        "mode": "frame_pose",
        "reference_value": 0,
        "reference_pose_rule": "explicit",
        "targets": [
          {
            "item_name": "DEMO_ONLY_J1",
            "motion_type": "rotation",
            "axis_local": "z",
            "direction": 1,
            "scale": 1,
            "reference_pose": [
              0,
              0,
              0,
              0,
              0,
              0
            ]
          }
        ]
      }
    },
    "J2": {
      "label": "中央电动推杆升降 DEMO_ONLY",
      "motion_type": "prismatic",
      "unit": "mm",
      "min_value": 0,
      "max_value": 100,
      "home_value": 0,
      "control": {
        "mode": "frame_pose",
        "reference_value": 0,
        "reference_pose_rule": "explicit",
        "targets": [
          {
            "item_name": "DEMO_ONLY_J2",
            "motion_type": "translation",
            "axis_local": "z",
            "direction": 1,
            "scale": 1,
            "reference_pose": [
              0,
              0,
              0,
              0,
              0,
              0
            ]
          }
        ]
      }
    },
    "J3": {
      "label": "左侧旋转 DEMO_ONLY",
      "motion_type": "revolute",
      "unit": "deg",
      "min_value": -180,
      "max_value": 180,
      "home_value": 0,
      "control": {
        "mode": "frame_pose",
        "reference_value": 0,
        "reference_pose_rule": "explicit",
        "targets": [
          {
            "item_name": "DEMO_ONLY_J3",
            "motion_type": "rotation",
            "axis_local": "z",
            "direction": 1,
            "scale": 1,
            "reference_pose": [
              0,
              0,
              0,
              0,
              0,
              0
            ]
          }
        ]
      }
    },
    "J4": {
      "label": "右侧旋转 DEMO_ONLY",
      "motion_type": "revolute",
      "unit": "deg",
      "min_value": -180,
      "max_value": 180,
      "home_value": 0,
      "control": {
        "mode": "frame_pose",
        "reference_value": 0,
        "reference_pose_rule": "explicit",
        "targets": [
          {
            "item_name": "DEMO_ONLY_J4",
            "motion_type": "rotation",
            "axis_local": "z",
            "direction": 1,
            "scale": 1,
            "reference_pose": [
              0,
              0,
              0,
              0,
              0,
              0
            ]
          }
        ]
      }
    },
    "J5": {
      "label": "左侧夹爪 DEMO_ONLY",
      "motion_type": "gripper",
      "unit": "percent",
      "min_value": 0,
      "max_value": 100,
      "home_value": 0,
      "control": {
        "mode": "frame_pose",
        "reference_value": 0,
        "reference_pose_rule": "explicit",
        "targets": [
          {
            "item_name": "DEMO_ONLY_J5_Finger_A",
            "motion_type": "translation",
            "axis_local": "z",
            "direction": 1,
            "scale": 1,
            "reference_pose": [
              0,
              0,
              0,
              0,
              0,
              0
            ]
          },
          {
            "item_name": "DEMO_ONLY_J5_Finger_B",
            "motion_type": "translation",
            "axis_local": "z",
            "direction": -1,
            "scale": 1,
            "reference_pose": [
              0,
              0,
              0,
              0,
              0,
              0
            ]
          }
        ]
      }
    },
    "J6": {
      "label": "右侧夹爪 DEMO_ONLY",
      "motion_type": "gripper",
      "unit": "percent",
      "min_value": 0,
      "max_value": 100,
      "home_value": 0,
      "control": {
        "mode": "frame_pose",
        "reference_value": 0,
        "reference_pose_rule": "explicit",
        "targets": [
          {
            "item_name": "DEMO_ONLY_J6_Finger_A",
            "motion_type": "translation",
            "axis_local": "z",
            "direction": 1,
            "scale": 1,
            "reference_pose": [
              0,
              0,
              0,
              0,
              0,
              0
            ]
          },
          {
            "item_name": "DEMO_ONLY_J6_Finger_B",
            "motion_type": "translation",
            "axis_local": "z",
            "direction": -1,
            "scale": 1,
            "reference_pose": [
              0,
              0,
              0,
              0,
              0,
              0
            ]
          }
        ]
      }
    }
  },
  "tcp_frames": {
    "left": null,
    "right": null
  }
}
```

mechanism_joint 替换 control 的演示片段（不要保留 targets/reference_pose_rule）：

```json
{"mode":"mechanism_joint","item_name":"DEMO_ONLY_Mechanism","joint_index":0,"direction":1,"scale":1,"reference_value":0}
```

## Schema 与运行时校验职责

Schema Draft 2020-12 检查字段、六轴类型及单位、模式互斥、数组长度、局部轴、方向、比例、百分比范围和真实配置标记。Python 额外拒绝重复 JSON 字段、NaN/Infinity、严格整数表示、min>=max、home 越界以及重复物理控制目标。标准 JSON 不允许 NaN/Infinity；不要用允许非标准数值的解析器绕过此限制。真实配置必须调用 load_manifest(..., for_real=True)，不能只做 Schema 验证。文件存在性、Item 存在性/类型和机构父子关系留待连接验证，JSON 无法证明机械参数真实性。
