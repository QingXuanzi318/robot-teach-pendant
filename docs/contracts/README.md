# 团队接口 V1.0

Phase 1 数据模型、Adapter 抽象接口和文档协议冻结为 V1.0，Manifest schema_version=1。后续接口变更必须经团队确认并同步代码、Schema、文档及测试。

- 成员 A 阅读 [STATION_INTERFACE.md](STATION_INTERFACE.md)，交付 Station 和已确认参数。
- 成员 C 阅读 [CONTROLLER_API.md](CONTROLLER_API.md)，可先按文档 Mock 联调；RobotController/FakeAdapter 尚未实现。
- config/station_manifest.example.json 是待填写模板，故意不能通过运行校验。
- config/fake_manifest.json 是有效 DEMO_ONLY 演示配置；所有数值均非真实机械参数，不能用于真实 RoboDKAdapter。

在仓库根目录，Python 3.11 虚拟环境安装 requirements-dev.txt，执行 `python -m pytest -q`。运行时只依赖标准库；jsonschema 仅用于测试。

编辑器可使用 config/station_manifest.schema.json（Draft 2020-12）。测试中用 `Draft202012Validator(schema).validate(data)`；实际加载必须用 `load_manifest(path, for_real=True)`。Schema 的结构约束不能取代 Python 的跨字段语义、有限数值及重复键检查，详见成员 A 文档。TCP 使用世界坐标、mm、degree、Rz Ry Rx；不可用显式返回空坐标。

本阶段没有 RoboDKAdapter、真实 Station 集成、运动引擎或 UI；缺少 Station 不阻塞协议验收，实际控制效果仍需后续仿真验证。支持 Windows/Ubuntu 的标准 Python 接口，当前测试执行平台为 Windows，未声称 Ubuntu 实机测试通过。
