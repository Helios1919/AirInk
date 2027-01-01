"""应用入口：解析参数、装配 Runtime/界面/HUD/托盘/热键."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .config import ConfigError, load_config, save_config, user_config_path

logger = logging.getLogger("airink.app")


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="airink",
        description="AirInk 隔空绘控 - 基于 MediaPipe 的隔空鼠标与绘画交互系统",
    )
    parser.add_argument("--config", help="配置文件路径（默认使用 %APPDATA%/AirInk/config.yaml）")
    parser.add_argument("--source", choices=["camera", "synthetic", "replay"], help="临时覆盖输入源")
    parser.add_argument("--scenario", choices=["mouse_demo", "draw_demo", "calibration"], help="合成演示剧情")
    parser.add_argument("--mode", choices=["mouse", "draw"], help="临时覆盖工作模式")
    parser.add_argument("--resume", action="store_true", help="启动后不暂停（仍受“本窗口前台暂停”约束）")
    parser.add_argument("--demo", action="store_true", help="演示模式：合成输入、不按本窗口焦点暂停、启动即运行")
    parser.add_argument("--no-wizard", action="store_true", help="不显示首次使用向导")
    parser.add_argument("--no-tray", action="store_true", help="不创建系统托盘图标")
    parser.add_argument("--simulate-input", action="store_true", help="使用记录后端，不向系统注入真实输入")
    return parser.parse_args(argv)


def run(argv: list[str] | None = None) -> int:
    args = _parse_args(list(sys.argv[1:] if argv is None else argv))

    from PySide6.QtCore import QTimer, Qt
    from PySide6.QtGui import QGuiApplication, QIcon
    from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

    from .actions.backends import RecordingBackend
    from .logging_setup import setup_logging
    from .runtime import Runtime
    from .system.foreground import enable_dpi_awareness
    from .system.hotkeys import HotkeyThread
    from .ui.hud import Hud
    from .ui.main_window import MainWindow
    from .ui.theme import apply_theme
    from .ui.tray import TrayController

    if hasattr(QGuiApplication, "setHighDpiScaleFactorRoundingPolicy"):
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
            Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
        )
    enable_dpi_awareness()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("AirInk")
    app.setOrganizationName("AirInk")
    app.setApplicationDisplayName("AirInk 隔空绘控")
    icon_path = Path(__file__).resolve().parents[1] / "assets" / "icon.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    apply_theme(app)

    first_run = args.config is None and not user_config_path().exists()
    try:
        cfg = load_config(args.config)
    except Exception as exc:
        QMessageBox.critical(None, "AirInk 启动失败", f"配置加载失败：\n{exc}")
        return 1

    # 命令行临时覆盖（不会自动写回用户配置，--demo 模式尤其如此）
    if args.source:
        cfg.tracking.source = args.source
    if args.scenario:
        cfg.tracking.scenario = args.scenario
    if args.mode:
        cfg.mode = args.mode
    if args.resume:
        cfg.security.start_paused = False
    if args.demo:
        if not args.source:
            cfg.tracking.source = "synthetic"
        cfg.auto_profile = False
        cfg.security.pause_on_own_window = False
        cfg.security.start_paused = False
        cfg.camera.preview = False
        cfg.ui.hud = True
    try:
        cfg.validate()
    except ConfigError as exc:
        QMessageBox.critical(None, "AirInk 启动失败", f"配置无效：\n{exc}")
        return 1

    log_path = setup_logging("INFO")
    logger.info("AirInk 启动，日志: %s", log_path)

    backend = RecordingBackend() if args.simulate_input else None
    runtime = Runtime(cfg, config_path=args.config, backend=backend)
    window = MainWindow(runtime, config_path=args.config)

    hud = Hud(runtime, cfg)
    tray: TrayController | None = None
    hotkey_thread: HotkeyThread | None = None

    def on_hidden_to_tray() -> None:
        if tray is not None:
            tray.notify("AirInk 仍在运行", "已最小化到托盘；按 Ctrl+Alt+Q 可急停，托盘菜单可恢复或退出。")

    window.hidden_to_tray.connect(on_hidden_to_tray)

    def restart_hotkeys() -> None:
        nonlocal hotkey_thread
        if hotkey_thread is not None:
            try:
                hotkey_thread.stop()
            except Exception:
                pass
            hotkey_thread = None
        if not sys.platform.startswith("win"):
            window.set_hotkey_status("非 Windows 平台：全局热键不可用")
            return
        bindings = {
            "pause": runtime.cfg.hotkeys.pause,
            "mouse": runtime.cfg.hotkeys.mouse,
            "draw": runtime.cfg.hotkeys.draw,
            "emergency": runtime.cfg.hotkeys.emergency,
            "undo": runtime.cfg.hotkeys.undo,
        }
        thread = HotkeyThread(bindings)
        thread.triggered.connect(window.handle_hotkey)
        thread.failed.connect(window.handle_hotkey_error)
        thread.start()
        hotkey_thread = thread
        window.set_hotkey_status(
            "已请求注册：" + " / ".join(f"{k}={v}" for k, v in bindings.items())
        )

    def on_config_saved() -> None:
        try:
            hud.apply_settings(runtime.cfg)
            hud._apply_geometry()
        except Exception:
            pass
        restart_hotkeys()

    window.config_saved.connect(on_config_saved)

    def start_pipeline() -> None:
        started = runtime.start()
        if started and runtime.cfg.ui.hud:
            hud.apply_settings(runtime.cfg)
            hud.show()
        elif not started:
            window.set_hotkey_status("输入源启动失败，请检查“摄像头与输入”设置")

    if not args.no_tray and QSystemTrayIcon.isSystemTrayAvailable():
        tray = TrayController(window, app)
        window.set_tray_enabled(True)

    def cleanup() -> None:
        nonlocal hotkey_thread
        if hotkey_thread is not None:
            try:
                hotkey_thread.stop()
            except Exception:
                pass
            hotkey_thread = None
        try:
            hud.hide()
        except Exception:
            pass
        if tray is not None:
            tray.stop()
        try:
            runtime.shutdown()
        except Exception:
            pass
        # 演示/临时覆盖配置不回写，避免污染用户配置
        if not args.demo and not args.simulate_input:
            try:
                save_config(runtime.cfg, args.config)
            except Exception as exc:
                logger.warning("退出时保存配置失败: %s", exc)

    app.aboutToQuit.connect(cleanup)
    window.show()
    restart_hotkeys()
    QTimer.singleShot(0, start_pipeline)
    if first_run and not args.no_wizard and not args.demo:
        QTimer.singleShot(450, window.show_wizard)
    return app.exec()
