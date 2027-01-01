"""悬浮 HUD：全屏透明、置顶、鼠标穿透的反馈层."""

from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from .theme import ACCENT, ACCENT_WARM, DANGER, SUCCESS, WARNING
from .ui_coords import logical_union, physical_to_logical


class Hud(QWidget):
    def __init__(self, runtime, cfg, parent=None):
        super().__init__(parent)
        self.runtime = runtime
        self.cfg = cfg
        self._packet = None
        self._scale = float(cfg.ui.hud_scale)
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.Tool
            | Qt.WindowStaysOnTopHint
            | Qt.WindowTransparentForInput
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setWindowOpacity(float(cfg.ui.hud_opacity))
        self._apply_geometry()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._on_tick)
        self._timer.start(33)
        runtime.frame_ready.connect(self._on_frame)

    def _apply_geometry(self) -> None:
        rect = logical_union()
        if rect.isNull():
            rect = QRectF(0, 0, 1920, 1080)
        self.setGeometry(rect.toRect())

    def apply_settings(self, cfg) -> None:
        self.cfg = cfg
        self._scale = float(cfg.ui.hud_scale)
        self.setWindowOpacity(float(cfg.ui.hud_opacity))
        self.setVisible(bool(cfg.ui.hud) and self.runtime.running)

    def _on_frame(self, packet) -> None:
        self._packet = packet

    def _on_tick(self) -> None:
        if self.isVisible():
            self.update()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if sys.platform.startswith("win"):
            try:
                hwnd = int(self.winId())
                user32 = ctypes.windll.user32
                user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
                user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
                user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
                user32.SetWindowLongPtrW.argtypes = [
                    ctypes.c_void_p,
                    ctypes.c_int,
                    ctypes.c_ssize_t,
                ]
                GWL_EXSTYLE = -20
                ex = int(user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE))
                WS_EX_LAYERED = 0x00080000
                WS_EX_TRANSPARENT = 0x00000020
                WS_EX_NOACTIVATE = 0x08000000
                WS_EX_TOOLWINDOW = 0x00000080
                ex |= WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
                user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex)
            except Exception:
                pass

    # ------------------------------------------------------------------ 绘制
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        packet = self._packet
        if packet is None:
            painter.end()
            return
        s = self._scale
        geo = self.geometry()
        status = packet.status
        mode = packet.mode
        base_color = QColor(ACCENT if mode == "mouse" else ACCENT_WARM)
        suspended = bool(getattr(status, "suspended", False))
        paused = bool(status.paused)
        lost = bool(status.lost)

        # 全屏边框：暂停/急停
        if paused:
            reason = status.pause_reason
            edge = QColor(DANGER if reason in ("emergency", "open_palm") else WARNING)
            if reason != "start":
                pen = QPen(edge, 4)
                painter.setPen(pen)
                painter.setBrush(Qt.NoBrush)
                painter.drawRect(self.rect().adjusted(2, 2, -2, -2))
            self._draw_pause_badge(painter, reason, s)
        elif suspended:
            self._draw_top_badge(painter, "窗口聚焦 · 注入暂停", QColor(WARNING), s)

        if paused and status.pause_reason == "start":
            self._draw_mode_badge(painter, packet, base_color, s)
            painter.end()
            return

        # 光标环（物理→逻辑→窗口本地）
        lx, ly = physical_to_logical(packet.cursor[0], packet.cursor[1])
        cx = lx - geo.left()
        cy = ly - geo.top()
        cursor_color = base_color
        if paused:
            cursor_color = QColor("#94a3b8")
        elif lost:
            cursor_color = QColor("#64748b")

        radius = 23.0 * s
        # 半透明底提高对比度
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(4, 9, 14, 95))
        painter.drawEllipse(QPointF(cx, cy), radius + 7 * s, radius + 7 * s)
        # 外圈阴影 + 主环
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(0, 0, 0, 130), 5 * s))
        painter.drawEllipse(QPointF(cx, cy), radius, radius)
        painter.setPen(QPen(cursor_color, 2.6 * s))
        painter.drawEllipse(QPointF(cx, cy), radius, radius)
        # 中心点
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255, 255, 255, 225))
        painter.drawEllipse(QPointF(cx, cy), 3.0 * s, 3.0 * s)

        # 进度环：右键确认 / 手掌暂停 / 滚动准备 / 捏合
        progress = 0.0
        progress_color = cursor_color
        if status.v_progress > 0 and not status.v_progress >= 1.0:
            progress = status.v_progress
            progress_color = QColor(WARNING)
        elif status.palm_progress > 0:
            progress = status.palm_progress
            progress_color = QColor(DANGER)
        elif status.pinch_progress > 0 and status.state == "PINCH_ARMED":
            progress = status.pinch_progress
            progress_color = QColor(ACCENT)
        if progress > 0:
            r = radius + 9 * s
            rect = QRectF(cx - r, cy - r, 2 * r, 2 * r)
            pen = QPen(QColor(30, 45, 60, 180), 4 * s)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawArc(rect, 90 * 16, int(-360 * 16))
            pen = QPen(progress_color, 4 * s)
            pen.setCapStyle(Qt.RoundCap)
            painter.setPen(pen)
            painter.drawArc(rect, 90 * 16, int(-360 * progress * 16))

        # 绘画模式：笔压弧
        if mode == "draw":
            pressure = max(0.0, min(1.0, status.pressure))
            r = radius - 7 * s
            rect = QRectF(cx - r, cy - r, 2 * r, 2 * r)
            painter.setPen(QPen(QColor(80, 45, 20, 170), 3 * s, Qt.SolidLine, Qt.RoundCap))
            painter.drawArc(rect, 90 * 16, int(-360 * 16))
            pen = QPen(QColor(ACCENT_WARM), 3 * s, Qt.SolidLine, Qt.RoundCap)
            painter.setPen(pen)
            painter.drawArc(rect, 90 * 16, int(-360 * pressure * 16))
            if status.pen_down:
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(ACCENT_WARM))
                painter.drawEllipse(QPointF(cx, cy), 5.5 * s, 5.5 * s)

        # 光标旁的状态文字
        gesture_text = status.gesture
        if progress > 0 or status.state in ("DRAG", "SCROLL", "PEN_PENDING", "LOST"):
            if status.state == "DRAG":
                gesture_text = "拖拽中"
            elif status.state == "SCROLL":
                gesture_text = "滚轮滚动"
            elif status.state == "LOST":
                gesture_text = "手部丢失 · 光标冻结"
            elif status.palm_progress > 0:
                gesture_text = "张开手掌暂停中…"
            elif status.v_progress > 0 and status.v_progress < 1:
                gesture_text = f"右键确认 {int(status.v_progress * 100)}%"
            elif status.pinch_progress > 0 and status.state == "PINCH_ARMED":
                gesture_text = "捏合确认…"
            self._draw_cursor_label(painter, cx, cy + radius + 26 * s, gesture_text, s)

        # 模式徽标（右下角）
        self._draw_mode_badge(painter, packet, base_color, s)
        painter.end()

    def _draw_pause_badge(self, painter: QPainter, reason: str, s: float) -> None:
        texts = {
            "start": ("尚未启用", "点击主窗口“启用输入”或按 Ctrl+Alt+P"),
            "emergency": ("已急停", "按 Ctrl+Alt+P 或托盘“恢复输入”手动恢复"),
            "open_palm": ("已暂停", "张开手掌触发；按 Ctrl+Alt+P 或托盘恢复"),
            "user": ("已暂停", "按 Ctrl+Alt+P 或托盘恢复"),
            "hotkey": ("已暂停", "按 Ctrl+Alt+P 或托盘恢复"),
        }
        title, sub = texts.get(reason, texts["user"])
        width = 420 * s
        height = 74 * s
        rect = QRectF((self.width() - width) / 2, 26 * s, width, height)
        painter.setPen(QPen(QColor(DANGER if reason in ("emergency", "open_palm") else WARNING), 1.5))
        painter.setBrush(QColor(10, 8, 8, 220))
        painter.drawRoundedRect(rect, 14, 14)
        font = painter.font()
        font.setPixelSize(int(20 * s))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#fecaca" if reason in ("emergency", "open_palm") else "#fde68a"))
        painter.drawText(rect.adjusted(0, 7 * s, 0, -height / 2 + 3 * s), Qt.AlignCenter, title)
        font.setPixelSize(int(12 * s))
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor("#cbd5e1"))
        painter.drawText(rect.adjusted(0, height / 2 - 2 * s, 0, -8 * s), Qt.AlignCenter, sub)

    def _draw_top_badge(self, painter: QPainter, text: str, color: QColor, s: float) -> None:
        metrics = painter.fontMetrics()
        font = painter.font()
        font.setPixelSize(int(13 * s))
        painter.setFont(font)
        metrics = painter.fontMetrics()
        w = metrics.horizontalAdvance(text) + 34 * s
        rect = QRectF((self.width() - w) / 2, 26 * s, w, 34 * s)
        painter.setPen(QPen(color, 1.2))
        painter.setBrush(QColor(10, 12, 16, 210))
        painter.drawRoundedRect(rect, 11, 11)
        painter.setPen(color)
        painter.drawText(rect, Qt.AlignCenter, text)

    def _draw_cursor_label(self, painter: QPainter, cx: float, y: float, text: str, s: float) -> None:
        font = painter.font()
        font.setPixelSize(int(12 * s))
        font.setBold(True)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        w = metrics.horizontalAdvance(text) + 22 * s
        rect = QRectF(cx - w / 2, y, w, 26 * s)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(5, 10, 15, 205))
        painter.drawRoundedRect(rect, 8, 8)
        painter.setPen(QColor("#e2e8f0"))
        painter.drawText(rect, Qt.AlignCenter, text)

    def _draw_mode_badge(self, painter: QPainter, packet, color: QColor, s: float) -> None:
        width = 236 * s
        height = 88 * s
        margin = 22 * s
        rect = QRectF(self.width() - width - margin, self.height() - height - margin, width, height)
        painter.setPen(QPen(QColor(40, 60, 78, 220), 1))
        painter.setBrush(QColor(6, 12, 18, 195))
        painter.drawRoundedRect(rect, 14, 14)
        # 模式点与文字
        font = painter.font()
        font.setPixelSize(int(18 * s))
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#f1f5f9"))
        mode_label = "鼠标模式" if packet.mode == "mouse" else "绘画模式"
        painter.setBrush(color)
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(QPointF(rect.left() + 22 * s, rect.top() + 27 * s), 5 * s, 5 * s)
        painter.setPen(QColor("#f1f5f9"))
        painter.drawText(
            QRectF(rect.left() + 36 * s, rect.top() + 10 * s, width - 46 * s, 34 * s),
            Qt.AlignVCenter | Qt.AlignLeft,
            mode_label,
        )
        # 当前手势
        font.setPixelSize(int(13 * s))
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor("#a9c3d8"))
        painter.drawText(
            QRectF(rect.left() + 18 * s, rect.top() + 40 * s, width - 30 * s, 22 * s),
            Qt.AlignVCenter | Qt.AlignLeft,
            f"手势：{packet.status.gesture}",
        )
        # 性能与提示
        font.setPixelSize(int(11 * s))
        painter.setFont(font)
        painter.setPen(QColor("#6f879b"))
        src = packet.source_label or packet.source_kind
        painter.drawText(
            QRectF(rect.left() + 18 * s, rect.top() + 60 * s, width - 26 * s, 20 * s),
            Qt.AlignVCenter | Qt.AlignLeft,
            f"{packet.fps:.0f} FPS · {src} · Ctrl+Alt+Q 急停",
        )
