"""系统托盘图标与菜单."""

from __future__ import annotations

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from ..config import resource_path


class TrayController(QObject):
    def __init__(self, main_window, app):
        super().__init__(app)
        self.main_window = main_window
        self.app = app
        icon_path = resource_path("assets", "icon.png")
        icon = QIcon(str(icon_path)) if icon_path.exists() else app.windowIcon()
        self.tray = QSystemTrayIcon(icon, self)
        self.menu = QMenu()
        self.act_show = self.menu.addAction("显示主窗口")
        self.act_show.triggered.connect(self._show_window)
        self.act_toggle = self.menu.addAction("暂停输入")
        self.act_toggle.triggered.connect(self.main_window.toggle_input)
        self.menu.addSeparator()
        self.act_mouse = self.menu.addAction("鼠标模式")
        self.act_mouse.triggered.connect(lambda: self.main_window.set_mode("mouse", "托盘"))
        self.act_draw = self.menu.addAction("绘画模式")
        self.act_draw.triggered.connect(lambda: self.main_window.set_mode("draw", "托盘"))
        self.act_canvas = self.menu.addAction("打开画板")
        self.act_canvas.triggered.connect(self._open_canvas)
        self.act_hud = self.menu.addAction("显示 / 隐藏 HUD")
        self.act_hud.triggered.connect(self._toggle_hud)
        self.menu.addSeparator()
        self.act_quit = self.menu.addAction("退出 AirInk")
        self.act_quit.triggered.connect(self.main_window.quit_app)
        self.tray.setContextMenu(self.menu)
        self.tray.setToolTip("AirInk 隔空绘控")
        self.tray.activated.connect(self._on_activated)
        self.tray.show()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh)
        self._timer.start(400)
        self._refresh()

    def _refresh(self) -> None:
        fsm = self.main_window.runtime.fsm
        paused = True if fsm is None else fsm.paused
        self.act_toggle.setText("恢复输入" if paused else "暂停输入")

    def _show_window(self) -> None:
        self.main_window.show()
        self.main_window.raise_()
        self.main_window.activateWindow()

    def _open_canvas(self) -> None:
        self._show_window()
        self.main_window._go(5)

    def _toggle_hud(self) -> None:
        cfg = self.main_window.runtime.cfg
        cfg.ui.hud = not cfg.ui.hud
        self.main_window._save_current_config()

    def _on_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if self.main_window.isVisible() and not self.main_window.isMinimized():
                self.main_window.hide()
            else:
                self._show_window()

    def notify(self, title: str, message: str) -> None:
        try:
            self.tray.showMessage(title, message, QSystemTrayIcon.Information, 3000)
        except Exception:
            pass

    def stop(self) -> None:
        self._timer.stop()
        self.tray.hide()
