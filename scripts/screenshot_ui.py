"""生成界面截图（开发/文档用）。

用法：
    set QT_QPA_PLATFORM=offscreen
    python scripts/screenshot_ui.py --out docs/images

默认使用合成输入源 + 记录后端，不触碰真实摄像头/鼠标。
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "docs" / "images"))
    parser.add_argument("--scenario", default="mouse_demo")
    parser.add_argument("--wait-ms", type=int, default=2600)
    args = parser.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("AIRINK_SCREEN", "1920x1080")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    from PySide6.QtCore import QEventLoop, QPointF, QTimer
    from PySide6.QtWidgets import QApplication

    from airink.actions.backends import RecordingBackend
    from airink.config import load_config
    from airink.runtime import Runtime
    from airink.ui.main_window import MainWindow
    from airink.ui.theme import apply_theme

    app = QApplication([])
    apply_theme(app)
    cfg = load_config(ROOT / "configs" / "default.yaml")
    cfg.tracking.source = "synthetic"
    cfg.tracking.scenario = args.scenario
    cfg.auto_profile = False
    cfg.security.pause_on_own_window = False
    cfg.security.start_paused = False
    cfg.camera.preview = False
    cfg.ui.hud = False
    backend = RecordingBackend()
    runtime = Runtime(cfg, backend=backend)
    window = MainWindow(runtime)
    window.set_tray_enabled(False)
    window.show()
    runtime.start()

    def wait(ms: int) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    wait(args.wait_ms)

    names = {
        0: "01_overview",
        1: "02_calibration",
        2: "03_gestures",
        3: "04_modes_profiles",
        4: "05_input",
        5: "06_canvas",
        6: "07_diagnostics",
        7: "08_about",
    }
    for page, name in names.items():
        window._go(page)
        app.processEvents()
        wait(240)
        if page == 5:
            # 画一幅矢量心形与波浪，供文档截图展示笔压效果
            import math

            canvas = window.canvas_page.canvas
            canvas._push_undo()
            w, h = canvas.width(), canvas.height()
            cx, cy = w * 0.42, h * 0.44
            points = []
            for i in range(160):
                t = 2 * math.pi * i / 159
                x = cx + 16 * (math.sin(t) ** 3) * (min(w, h) / 42)
                y = cy - (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) * (min(w, h) / 42)
                points.append(QPointF(x, y))
            for a, b in zip(points, points[1:]):
                canvas._draw_segment(a, b, 0.7)
            canvas._push_undo()
            wave = [
                QPointF(w * 0.62 + w * 0.22 * i / 80, h * 0.62 + h * 0.06 * math.sin(i / 6))
                for i in range(81)
            ]
            for a, b in zip(wave, wave[1:]):
                canvas._draw_segment(a, b, 0.32)
            window.canvas_page.stroke_label.setText("隔空抬笔")
            window.canvas_page.pressure_bar.set_value(0.62)
            window.canvas_page.pressure_label.setText("62%")
            app.processEvents()
        pixmap = window.grab()
        pixmap.save(str(out / f"{name}.png"))
        print("saved", out / f"{name}.png")
    runtime.stop()
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
