from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("AIRINK_SCREEN", "1920x1080")

import pytest
from PySide6.QtWidgets import QApplication

from airink.actions.backends import RecordingBackend
from airink.config import default_config_path, load_config
from airink.runtime import Runtime
from airink.ui.main_window import MainWindow
from airink.ui.theme import apply_theme


@pytest.fixture(scope="module")
def qt_app():
    app = QApplication.instance() or QApplication([])
    apply_theme(app)
    yield app


def test_main_window_builds_and_pages_switch(qt_app):
    cfg = load_config(default_config_path())
    cfg.tracking.source = "synthetic"
    cfg.tracking.scenario = "mouse_demo"
    cfg.auto_profile = False
    cfg.security.pause_on_own_window = False
    cfg.camera.preview = False
    cfg.ui.show_skeleton = False
    runtime = Runtime(cfg, backend=RecordingBackend())
    window = MainWindow(runtime)
    try:
        assert window.stack.count() == 8
        for page in range(window.stack.count()):
            window._go(page)
            qt_app.processEvents()
            assert window.stack.currentIndex() == page
        # 画板页面可以接收矢量笔画与撤销/重做
        window._go(5)
        qt_app.processEvents()
        canvas = window.canvas_page.canvas
        canvas.undo()
        canvas.redo()
    finally:
        runtime.stop()
        window._force_quit = True
        window.hide()


def test_theme_assets_exist():
    from airink.config import resource_path

    for name in ("icon.png", "chevron_down.png", "chevron_up.png"):
        assert resource_path("assets", name).exists()
