# 真实机器人经典蓝牙 SPP 接口

当前真实机器人链路采用**经典蓝牙 SPP 串口模块**，固定波特率 **9600**。

## 连接方式

1. 先在操作系统中与 SPP 模块配对（例如 HC-05 / HC-06）。
2. 配对后系统会生成串口：Windows 常见为 `COM5`，macOS 常见为 `/dev/cu.*`。
3. 安装 `requirements-bluetooth.txt`（`pyserial>=3.5`）。
4. 在界面点击“蓝牙连接”，选择 SPP、串口端口和 9600 波特率后连接；或启动：

```bash
python main.py --mode bluetooth --bluetooth-config teach_pendant/programs/bluetooth_config.json
```

界面只使用后端统一接口，不直接操作蓝牙库。

## 配置文件

示例：`teach_pendant/programs/bluetooth_config.example.json`

```json
{
  "transport": "spp",
  "device_name": "Robot-Controller",
  "port": "COM5",
  "address": "",
  "service_uuid": "",
  "write_uuid": "",
  "notify_uuid": "",
  "baudrate": 9600
}
```

## 手机可读的数据格式

SPP 是透明串口，本项目使用 **UTF-8 文本 + JSON 单行 + CRLF (`\r\n`)**，不发送二进制帧。手机端使用任意“蓝牙串口终端”应用即可接收和查看。

发送示例：

```json
{"cmd":"set_axis","axis":"J1","value":10.0}\r\n
{"cmd":"set_all_axes","values":{"J1":0,"J2":100,"J3":0,"J4":0,"J5":76,"J6":76}}\r\n
{"cmd":"set_speed","percent":50}\r\n
{"cmd":"home"}\r\n
{"type":"robot_status","message":"手动运行"}\r\n
```

`ClassicSppTransport.read_line()` 按 CRLF/LF 读取 UTF-8 文本，并容忍无法解码的字节。`BluetoothAdapter.send_status_text()` 提供发送手机可读状态文本的接口。

## 代码结构

- `BluetoothConfig`：串口、波特率和连接方式校验；SPP 固定 9600。
- `ClassicSppTransport`：基于 `pyserial` 打开/关闭串口、写入 CRLF 文本行、读取文本行。
- `BluetoothTransport`：统一传输协议，后续 BLE 实现可复用同一层。
- `BluetoothAdapter`：把六轴、速度、回零等 Controller 命令映射为手机可读 JSON 行。

当前没有实际 SPP 硬件或手机在开发机连接时，界面会明确显示连接失败原因，不会伪造连接成功。
