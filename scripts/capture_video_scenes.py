"""采集演示视频用的真实界面帧（离屏，合成输入源）.

子命令：
  overview    主窗口概览页，合成鼠标演示       -> docs/video/frames/overview
  canvas      主窗口画板页，合成绘画演示       -> docs/video/frames/canvas
  calibration 五点校准对话框，自动校准演示     -> docs/video/frames/calibration
  mock        1920x1080 模拟桌面 + HUD + 光标  -> docs/video/frames/mock
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _prepare_env() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("AIRINK_SCREEN", "1920x1080")


def _base_cfg():
    from airink.config import load_config

    cfg = load_config(ROOT / "configs" / "default.yaml")
    cfg.tracking.source = "synthetic"
    cfg.camera.preview = False
    cfg.auto_profile = False
    cfg.ui.hud = False
    cfg.security.pause_on_own_window = False
    cfg.security.start_paused = False
    return cfg


def _wait(app, ms: int) -> None:
    from PySide6.QtCore import QEventLoop, QTimer

    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def scene_overview(args) -> int:
    _prepare_env()
    from PySide6.QtWidgets import QApplication

    from airink.actions.backends import RecordingBackend
    from airink.runtime import Runtime
    from airink.ui.main_window import MainWindow
    from airink.ui.theme import apply_theme

    app = QApplication([])
    apply_theme(app)
    cfg = _base_cfg()
    cfg.tracking.scenario = "mouse_demo"
    cfg.mode = "mouse"
    runtime = Runtime(cfg, backend=RecordingBackend())
    window = MainWindow(runtime)
    window.show()
    runtime.start()
    out = ROOT / "docs" / "video" / "frames" / "overview"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("frame_*.png"):
        old.unlink()
    _wait(app, 300)
    n = int(args.seconds * args.fps)
    for i in range(n):
        _wait(app, int(1000 / args.fps))
        window.grab().save(str(out / f"frame_{i:04d}.png"))
        if i % 30 == 0:
            print("overview", i, "/", n)
    runtime.stop()
    print("done overview", n, "frames")
    return 0


def scene_canvas(args) -> int:
    _prepare_env()
    from PySide6.QtWidgets import QApplication

    import airink.runtime as runtime_module
    from airink.actions.backends import RecordingBackend
    from airink.runtime import Runtime
    from airink.ui.main_window import MainWindow
    from airink.ui.theme import apply_theme

    # 让 Runtime 认为本应用窗口在前台；画板页会走 CANVAS 直通模式（不真实注入）
    runtime_module.get_foreground_pid = lambda: os.getpid()
    app = QApplication([])
    apply_theme(app)
    cfg = _base_cfg()
    cfg.tracking.scenario = "draw_demo"
    cfg.mode = "draw"
    cfg.security.pause_on_own_window = True
    runtime = Runtime(cfg, backend=RecordingBackend())
    window = MainWindow(runtime)
    window.show()
    window._go(5)
    app.processEvents()
    window.canvas_page.start_air_mode()
    app.processEvents()
    # 演示录制适配：离屏屏（800x800）与实际 1920x1080 合成坐标不一致，
    # 这里把合成笔尖坐标等比映射到画板内，保证视频中的心形/波浪完整可见。
    canvas_widget = window.canvas_page.canvas
    region_x, region_y, region_w, region_h = 400.0, 250.0, 1100.0, 500.0

    def fit_to_canvas(x_phys: float, y_phys: float):
        from PySide6.QtCore import QPointF

        w = max(1, canvas_widget.width())
        h = max(1, canvas_widget.height())
        margin = 56.0
        scale = min((w - 2 * margin) / region_w, (h - 2 * margin) / region_h)
        offset_x = (w - region_w * scale) / 2.0
        offset_y = (h - region_h * scale) / 2.0
        return QPointF(
            (x_phys - region_x) * scale + offset_x,
            (y_phys - region_y) * scale + offset_y,
        )

    canvas_widget._to_local = fit_to_canvas
    runtime.start()
    out = ROOT / "docs" / "video" / "frames" / "canvas"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("frame_*.png"):
        old.unlink()
    _wait(app, 250)
    n = int(args.seconds * args.fps)
    for i in range(n):
        _wait(app, int(1000 / args.fps))
        window.grab().save(str(out / f"frame_{i:04d}.png"))
        if i % 30 == 0:
            print("canvas", i, "/", n)
    runtime.stop()
    print("done canvas", n, "frames")
    return 0


def scene_calibration(args) -> int:
    _prepare_env()
    from PySide6.QtCore import QRectF
    from PySide6.QtWidgets import QApplication

    import airink.ui.calibration_dialog as cal_module
    from airink.actions.backends import RecordingBackend
    from airink.runtime import Runtime
    from airink.ui.calibration_dialog import CalibrationDialog
    from airink.ui.theme import apply_theme

    # 离屏屏默认 800x800；这里让对话框按 1920x1080 全屏渲染
    cal_module.logical_rect_for_physical = lambda rect: QRectF(0, 0, 1920, 1080)
    cal_module.physical_to_logical = lambda x, y: (float(x), float(y))
    app = QApplication([])
    apply_theme(app)
    cfg = _base_cfg()
    cfg.tracking.scenario = "calibration"
    cfg.security.start_paused = True
    runtime = Runtime(cfg, backend=RecordingBackend())
    runtime.start()
    _wait(app, 400)
    dialog = CalibrationDialog(runtime, None)
    dialog.show()
    out = ROOT / "docs" / "video" / "frames" / "calibration"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("frame_*.png"):
        old.unlink()
    start = time.monotonic()
    i = 0
    while time.monotonic() - start < args.seconds:
        _wait(app, int(1000 / args.fps))
        dialog.grab().save(str(out / f"frame_{i:04d}.png"))
        i += 1
        if i % 30 == 0:
            print("calibration", i)
    dialog.reject()
    runtime.stop()
    print("done calibration", i, "frames")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("scene", choices=["overview", "canvas", "calibration"])
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--fps", type=int, default=12)
    args = parser.parse_args()
    if args.scene == "overview":
        return scene_overview(args)
    if args.scene == "canvas":
        return scene_canvas(args)
    return scene_calibration(args)


if __name__ == "__main__":
    raise SystemExit(main())
