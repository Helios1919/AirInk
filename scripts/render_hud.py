"""渲染悬浮 HUD 示意图（离屏；开发/文档用）."""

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
    os.environ.setdefault("AIRINK_SCREEN", "1560x1040")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    from PySide6.QtCore import QEventLoop, QObject, QRectF, QTimer, Signal
    from PySide6.QtWidgets import QApplication

    import airink.ui.hud as hud_module
    from airink.config import AppConfig
    from airink.runtime import FramePacket
    from airink.ui.hud import Hud
    from airink.ui.theme import apply_theme
    from airink.vision.gesture_fsm import FSMStatus

    class DummyRuntime(QObject):
        frame_ready = Signal(object)

        def __init__(self):
            super().__init__()
            self.running = True

    app = QApplication([])
    apply_theme(app)
    # 让 HUD 在离屏环境中按 1560x1040 逻辑屏渲染
    hud_module.logical_union = lambda: QRectF(0, 0, 1560, 1040)
    hud_module.physical_to_logical = lambda x, y: (float(x), float(y))

    cfg = AppConfig()
    cfg.ui.hud_scale = 1.0
    cfg.ui.hud_opacity = 1.0

    def wait(ms: int) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def render(name: str, status: FSMStatus, mode: str, cursor=(920.0, 520.0)):
        runtime = DummyRuntime()
        hud = Hud(runtime, cfg)
        packet = FramePacket(
            seq=1,
            preview=None,
            status=status,
            cursor=cursor,
            fps=30.0,
            mode=mode,
            source_kind="synthetic",
            source_label="合成演示",
            ui_mode="external",
        )
        hud._packet = packet
        hud.show()
        app.processEvents()
        wait(80)
        pixmap = hud.grab()
        pixmap.save(str(out / name))
        print("saved", out / name)
        hud.close()

    render(
        "11_hud_mouse.png",
        FSMStatus(
            hand_present=True,
            paused=False,
            state="V_ARMED",
            gesture="右键确认",
            pose="v_sign",
            v_progress=0.55,
            cursor=(920.0, 520.0),
        ),
        "mouse",
    )
    render(
        "12_hud_draw.png",
        FSMStatus(
            hand_present=True,
            paused=False,
            state="PEN_DOWN",
            gesture="落笔 · 笔压 72%",
            pose="pinch",
            pressure=0.72,
            pen_down=True,
            cursor=(780.0, 590.0),
        ),
        "draw",
        cursor=(780.0, 590.0),
    )
    render(
        "13_hud_paused.png",
        FSMStatus(
            hand_present=True,
            paused=True,
            pause_reason="open_palm",
            state="PAUSED",
            gesture="已暂停",
            pose="open_palm",
            cursor=(920.0, 520.0),
        ),
        "mouse",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
