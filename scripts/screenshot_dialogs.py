"""渲染校准对话框与首次向导截图（离屏，开发/文档用）."""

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
    args = parser.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("AIRINK_SCREEN", "1920x1080")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication

    from airink.actions.backends import RecordingBackend
    from airink.config import load_config
    from airink.runtime import Runtime
    from airink.ui.calibration_dialog import CalibrationDialog
    from airink.ui.theme import apply_theme

    app = QApplication([])
    apply_theme(app)
    cfg = load_config(ROOT / "configs" / "default.yaml")
    cfg.tracking.source = "synthetic"
    cfg.tracking.scenario = "calibration"
    cfg.auto_profile = False
    cfg.security.pause_on_own_window = False
    cfg.security.start_paused = True
    cfg.camera.preview = False
    cfg.ui.hud = False
    runtime = Runtime(cfg, backend=RecordingBackend())
    runtime.start()

    def wait(ms: int) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    wait(500)
    dialog = CalibrationDialog(runtime, None)
    dialog.show()
    wait(1400)
    dialog.grab().save(str(out / "09_calibration_dialog.png"))
    print("saved", out / "09_calibration_dialog.png")
    wait(4200)
    dialog.grab().save(str(out / "10_calibration_result.png"))
    print("saved", out / "10_calibration_result.png")
    dialog.reject()
    runtime.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
