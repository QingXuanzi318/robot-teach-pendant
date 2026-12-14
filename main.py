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
    parser.add_argument("--mode", choices=("mock", "fake"), default="mock")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    app = QApplication(sys.argv)
    app.setApplicationName("Robot Teach Pendant")
    app.setOrganizationName("Composite Robot Lab")
    app.setFont(QFont("PingFang SC", 10))
    bridge = None
    if args.mode == "fake":
        from backend.manifest import load_manifest
        from backend.adapters.fake_adapter import FakeAdapter
        from backend.robot_controller import RobotController
        from teach_pendant.integration.qt_controller_bridge import QtControllerBridge
        path = Path(__file__).resolve().parent / "config/ui_demo_manifest.json"
        manifest = load_manifest(path)
        controller = RobotController(FakeAdapter(manifest), path)
        bridge = QtControllerBridge(controller, manifest)
        controller.connect()
    try:
        window = MainWindow(mock_controller=bridge)
    except Exception:
        if bridge is not None: bridge.close()
        raise
    if bridge is not None: app.aboutToQuit.connect(bridge.close)
    if args.view == "workspace":
        window._set_view_page(1, show_toast=False)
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
            app.quit()

        QTimer.singleShot(700, capture)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
