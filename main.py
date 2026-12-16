"""Entry point for the member-C teach-pendant UI prototype."""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import sys
import tempfile
from pathlib import Path

# Qt's plugin scanner can fail when the virtual-environment path contains
# non-ASCII characters (common in Chinese project directories). Point Qt at an
# ASCII-only copy of the platform plugins before creating QApplication.
def _prepare_qt_platform_plugins() -> None:
    if os.environ.get("QT_QPA_PLATFORM_PLUGIN_PATH"):
        return
    try:
        import PySide6
    except ImportError:
        return
    source = Path(PySide6.__file__).resolve().parent / "Qt" / "plugins" / "platforms"
    if not source.is_dir() or str(source).isascii():
        return
    temp_root = Path("/tmp") if sys.platform == "darwin" else Path(tempfile.gettempdir())
    target = temp_root / "rbtp_qtplugins" / "platforms"
    target.mkdir(parents=True, exist_ok=True)
    for plugin in source.glob("*"):
        if plugin.is_file():
            destination = target / plugin.name
            try:
                if (
                    not destination.exists()
                    or destination.stat().st_size != plugin.stat().st_size
                    or destination.stat().st_mtime_ns != plugin.stat().st_mtime_ns
                ):
                    shutil.copy2(plugin, destination)
                if hasattr(os, "chflags") and hasattr(stat, "UF_HIDDEN"):
                    flags = destination.stat().st_flags
                    if flags & stat.UF_HIDDEN:
                        os.chflags(destination, flags & ~stat.UF_HIDDEN)
            except OSError:
                pass
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = str(target)


_prepare_qt_platform_plugins()

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtGui import QFont  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from teach_pendant.ui.main_window import MainWindow  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="示教再现机器人上位机 UI")
    parser.add_argument("--screenshot", type=Path, help="渲染窗口截图后退出，供文档/验收使用")
    parser.add_argument("--view", choices=("robot", "workspace"), default="robot", help="启动时显示的视图")
    parser.add_argument("--run-mode", choices=("manual", "program"), default="manual", help="启动时的运行模式")
    parser.add_argument("--mode", choices=("mock", "fake", "robodk", "mujoco", "bluetooth", "serial"), default="mock")
    parser.add_argument("--manifest", type=Path, help="Fake/蓝牙模式配置；可使用成员 A 的 Station Manifest")
    parser.add_argument("--bluetooth-config", type=Path, default=None, help="经典蓝牙 SPP 配置文件")
    parser.add_argument("--port", help="USB转TTL串口，例如 COM3")
    parser.add_argument("--baudrate", type=int, default=9600)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    app = QApplication(sys.argv)
    app.setApplicationName("Robot Teach Pendant")
    app.setOrganizationName("Composite Robot Lab")
    if sys.platform == "win32": QFont.insertSubstitution("PingFang SC", "Microsoft YaHei")
    app.setFont(QFont("Microsoft YaHei" if sys.platform == "win32" else "sans-serif", 10))
    bridge = None
    if args.mode in ("fake", "robodk", "mujoco", "bluetooth", "serial"):
        from backend.manifest import load_manifest
        from backend.adapters.fake_adapter import FakeAdapter
        from backend.robot_controller import RobotController
        from teach_pendant.integration.qt_controller_bridge import QtControllerBridge
        path = args.manifest or (Path(__file__).resolve().parent / ("teach_pendant/station/station_manifest.json" if args.mode in ("robodk", "mujoco", "bluetooth", "serial") else "config/ui_demo_manifest.json"))
        manifest = load_manifest(path)
        adapter = FakeAdapter(manifest)
        if args.mode == "robodk":
            from backend.adapters.robodk_adapter import RoboDKAdapter
            adapter = RoboDKAdapter(path)
        if args.mode == "mujoco":
            from backend.adapters.mujoco_adapter import MuJoCoAdapter
            adapter = MuJoCoAdapter(path, show_viewer=False)
        if args.mode == "bluetooth":
            from backend.adapters.bluetooth_adapter import BluetoothAdapter, BluetoothConfig, ClassicSppTransport
            config_path = args.bluetooth_config or (Path(__file__).resolve().parent / "teach_pendant/programs/bluetooth_config.json")
            try:
                bluetooth_config = BluetoothConfig.from_json(config_path)
            except Exception:
                bluetooth_config = BluetoothConfig()
            adapter = BluetoothAdapter(path, bluetooth_config, ClassicSppTransport())
        if args.mode == "serial":
            from backend.adapters.serial_adapter import SerialAdapter, SerialConfig, WiredSerialTransport
            adapter = SerialAdapter(path, SerialConfig(args.port or "", args.baudrate), WiredSerialTransport())
        controller = RobotController(adapter, path)
        bridge = QtControllerBridge(controller, manifest)
        if args.mode == "robodk": bridge.source_name = "RoboDK · 仿真模式"
        if args.mode == "mujoco":
            bridge.source_name = "MuJoCo · 内嵌3D仿真"
            bridge.render_mapping_path = adapter.mapping_path
        if args.mode == "bluetooth":
            bridge.source_name = "经典蓝牙 SPP · 9600"
        if args.mode == "serial": bridge.source_name = f"USB-TTL · {args.port} · {args.baudrate} · 指令缓存"
        controller.connect()
    try:
        window = MainWindow(mock_controller=bridge)
    except Exception:
        if bridge is not None: bridge.close()
        raise
    if bridge is not None: app.aboutToQuit.connect(bridge.close)
    if args.view == "workspace":
        window._set_view_page(1, show_toast=False)
    window._set_run_mode(args.run_mode, show_toast=False)
    window.show()

    if args.screenshot:
        target = args.screenshot.expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)

        def capture() -> None:
            pixmap = window.grab()
            if not pixmap.save(str(target)):
                print(f"Failed to save screenshot: {target}", file=sys.stderr)
            else:
                print(target)
            window.close()
            app.exit(0)

        QTimer.singleShot(1800 if args.mode == "mujoco" else 700, capture)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
