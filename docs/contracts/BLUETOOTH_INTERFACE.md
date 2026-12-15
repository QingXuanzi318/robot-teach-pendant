# 真实机器人蓝牙接口预留

UI 和 `RobotController` 不直接依赖蓝牙库，统一通过 `BaseAdapter` 访问机器人。真实控制器到位后，只需实现 `BluetoothTransport` 并注入 `BluetoothAdapter`。

## 适配器

文件：`backend/adapters/bluetooth_adapter.py`

```python
class BluetoothTransport(Protocol):
    def connect(self, config: BluetoothConfig) -> None: ...
    def disconnect(self) -> None: ...
    def is_connected(self) -> bool: ...
    def send(self, payload: bytes) -> None: ...
```

`BluetoothAdapter` 已实现 `connect`、`disconnect`、`set_axis`、`set_all_axes`、`set_speed` 和 `home`，并通过 UTF-8 JSON 帧调用 `transport.send()`。

## 配置字段

界面配置保存在 `teach_pendant/programs/bluetooth_config.json`：

```json
{
  "transport": "ble",
  "device_name": "Robot-Controller",
  "address": "XX:XX:XX:XX:XX:XX",
  "service_uuid": "",
  "write_uuid": "",
  "notify_uuid": "",
  "baudrate": 115200
}
```

- `transport`: `ble` 或 `spp`
- `address`: BLE MAC/UUID 或经典蓝牙串口地址
- `service_uuid` / `write_uuid`: BLE 服务与写入特征
- `notify_uuid`: 后续状态通知特征，可留空
- `baudrate`: 经典蓝牙 SPP 波特率

## 数据帧约定（预留）

```json
{"cmd":"set_axis","axis":"J1","value":10.0}
{"cmd":"set_all_axes","values":{"J1":0,"J2":100,"J3":0,"J4":0,"J5":76,"J6":76}}
{"cmd":"set_speed","percent":50}
{"cmd":"home"}
```

真实设备协议确定后，可在此映射或由实际 `BluetoothTransport` 完成编码转换。当前没有注入传输层时会明确返回“接口已预留”，不会伪造连接成功。
