"""可复用界面组件."""

from __future__ import annotations

from typing import Iterable

import numpy as np
from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .theme import ACCENT, ACCENT_WARM, MUTED


def card(parent: QWidget | None = None, margins=(16, 14, 16, 14), spacing: int = 10) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame(parent)
    frame.setObjectName("Card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    return frame, layout


def card_title(text: str, hint: str = "") -> QWidget:
    holder = QWidget()
    lay = QVBoxLayout(holder)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(2)
    title = QLabel(text)
    title.setObjectName("CardTitle")
    lay.addWidget(title)
    if hint:
        sub = QLabel(hint)
        sub.setObjectName("CardHint")
        sub.setWordWrap(True)
        lay.addWidget(sub)
    return holder


class StatCard(QFrame):
    def __init__(self, title: str, value: str = "—", hint: str = "", color: str = "#f2f7fc", parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setMinimumHeight(92)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(5)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("StatLabel")
        self.value_label = QLabel(value)
        self.value_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.hint_label = QLabel(hint)
        self.hint_label.setObjectName("StatHint")
        lay.addWidget(self.title_label)
        lay.addWidget(self.value_label)
        lay.addWidget(self.hint_label)
        self.set_color(color)

    def set_color(self, color: str) -> None:
        self.value_label.setStyleSheet(
            f"font-size: 19px; font-weight: 700; color: {color};"
        )

    def set_value(self, value: str, hint: str | None = None, color: str | None = None) -> None:
        self.value_label.setText(value)
        if hint is not None:
            self.hint_label.setText(hint)
        if color is not None:
            self.set_color(color)


class Pill(QLabel):
    TONES = {
        "info": ("#9dd7f5", "#10202c", "#1d3a4d"),
        "ok": ("#a7f3d0", "#0e291f", "#1d5b45"),
        "warn": ("#fde68a", "#2b2310", "#5b4a1d"),
        "danger": ("#fecaca", "#321417", "#64252a"),
        "muted": ("#93a4b6", "#101922", "#1c2a37"),
        "warm": ("#fdba74", "#2e1e10", "#5c3c1d"),
    }

    def __init__(self, text: str = "", tone: str = "muted", parent=None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignCenter)
        self.set(tone=tone)

    def set(self, text: str | None = None, tone: str = "muted") -> None:
        if text is not None:
            self.setText(text)
        fg, bg, bd = self.TONES.get(tone, self.TONES["muted"])
        self.setStyleSheet(
            f"color:{fg}; background:{bg}; border:1px solid {bd}; "
            "border-radius:9px; padding:4px 10px; font-size:12px;"
        )


class Chip(QLabel):
    def __init__(self, text: str, parent=None):
        super().__init__(text, parent)
        self.setObjectName("Chip")
        self.setAlignment(Qt.AlignCenter)


class PreviewWidget(QWidget):
    """16:9 预览区：BGR 帧 / 骨架图 / 占位提示."""

    def __init__(self, parent=None, placeholder: str = "等待输入源…"):
        super().__init__(parent)
        self._image: QImage | None = None
        self._placeholder = placeholder
        self._tag = ""
        self._aspect = 16 / 9
        self.setMinimumSize(480, 270)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def sizeHint(self) -> QSize:
        return QSize(640, 360)

    def heightForWidth(self, width: int) -> int:
        return int(width / self._aspect)

    def hasHeightForWidth(self) -> bool:
        return True

    def set_preview(self, preview: np.ndarray | None, tag: str = "") -> None:
        self._tag = tag
        if preview is None:
            self._image = None
        else:
            h, w = preview.shape[:2]
            self._image = QImage(
                preview.data, w, h, 3 * w, QImage.Format_BGR888
            ).copy()
        self.update()

    def set_placeholder(self, text: str) -> None:
        self._placeholder = text
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 12, 12)
        painter.setClipPath(path)
        painter.fillRect(rect, QColor("#060b10"))
        if self._image is not None:
            img = self._image
            iw, ih = img.width(), img.height()
            scale = max(rect.width() / iw, rect.height() / ih)
            dw, dh = iw * scale, ih * scale
            target = QRectF(
                rect.center().x() - dw / 2, rect.center().y() - dh / 2, dw, dh
            )
            painter.drawImage(target, img)
        else:
            painter.setPen(QColor("#33485b"))
            font = painter.font()
            font.setPointSize(11)
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignCenter, self._placeholder)
        if self._tag:
            painter.fillRect(QRectF(rect.left() + 12, rect.top() + 12, 0, 0), QColor(0, 0, 0, 0))
            metrics = painter.fontMetrics()
            tw = metrics.horizontalAdvance(self._tag) + 20
            tag_rect = QRectF(rect.left() + 14, rect.top() + 14, tw, 24)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(5, 12, 18, 190))
            painter.drawRoundedRect(tag_rect, 7, 7)
            painter.setPen(QColor("#9fd6f5"))
            painter.drawText(tag_rect, Qt.AlignCenter, self._tag)
        painter.setClipping(False)
        painter.setPen(QPen(QColor("#1c2c3c"), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(rect, 12, 12)
        painter.end()


class CalibrationDiagram(QWidget):
    """校准页示意图：屏幕 + 五个目标点."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.calibrated = False
        self.error_px = 0.0
        self.setMinimumSize(320, 200)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_state(self, calibrated: bool, error_px: float = 0.0) -> None:
        self.calibrated = calibrated
        self.error_px = error_px
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(10, 10, -10, -10)
        # 屏幕外框
        painter.setPen(QPen(QColor("#2a4055"), 2))
        painter.setBrush(QColor("#0a1219"))
        painter.drawRoundedRect(rect, 12, 12)
        # 支架
        painter.setPen(QPen(QColor("#223548"), 3))
        cx = rect.center().x()
        painter.drawLine(int(cx), int(rect.bottom()), int(cx), int(rect.bottom() + 14))
        painter.drawLine(int(cx - 36), int(rect.bottom() + 14), int(cx + 36), int(rect.bottom() + 14))
        inner = rect.adjusted(16, 14, -16, -16)
        painter.setPen(QPen(QColor("#67d4ff") if self.calibrated else QColor("#1c3448"), 1.5))
        painter.setBrush(QColor("#071018"))
        painter.drawRoundedRect(inner, 6, 6)
        # 五点点阵
        pts = [
            (inner.left() + inner.width() * 0.12, inner.top() + inner.height() * 0.15),
            (inner.left() + inner.width() * 0.88, inner.top() + inner.height() * 0.15),
            (inner.left() + inner.width() * 0.88, inner.top() + inner.height() * 0.85),
            (inner.left() + inner.width() * 0.12, inner.top() + inner.height() * 0.85),
            (inner.center().x(), inner.center().y()),
        ]
        for i, (x, y) in enumerate(pts):
            color = QColor("#34d399") if self.calibrated else QColor("#fb923c")
            painter.setPen(QPen(color, 2))
            painter.setBrush(QColor(0, 0, 0, 0))
            r = 12 if i < 4 else 16
            painter.drawEllipse(QRectF(x - r, y - r, 2 * r, 2 * r))
            painter.setPen(QColor("#f4f9fe"))
            painter.drawText(QRectF(x - r, y - r, 2 * r, 2 * r), Qt.AlignCenter, str(i + 1))
        # 中心十字
        painter.setPen(QPen(QColor("#33506a"), 1))
        painter.drawLine(int(inner.center().x() - 22), int(inner.center().y()), int(inner.center().x() + 22), int(inner.center().y()))
        painter.drawLine(int(inner.center().x()), int(inner.center().y() - 22), int(inner.center().x()), int(inner.center().y() + 22))
        painter.end()


class PressureBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.value = 0.0
        self.setMinimumHeight(18)
        self.setMaximumHeight(18)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_value(self, value: float) -> None:
        value = max(0.0, min(1.0, float(value)))
        if abs(value - self.value) > 0.005:
            self.value = value
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0, 4, 0, -4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#15222e"))
        painter.drawRoundedRect(rect, 5, 5)
        w = rect.width() * self.value
        if w > 0.5:
            painter.setBrush(QColor(ACCENT_WARM))
            painter.drawRoundedRect(QRectF(rect.left(), rect.top(), max(w, 8), rect.height()), 5, 5)
        painter.end()


class GestureTable(QWidget):
    """简洁手势速查表（富文本）."""

    def __init__(self, mode: str = "mouse", parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QLabel
        from PySide6.QtWidgets import QVBoxLayout

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        label = QLabel(_cheat_sheet_html(mode))
        label.setTextFormat(Qt.RichText)
        label.setWordWrap(True)
        label.setObjectName("BodyText")
        lay.addWidget(label)

    def set_mode(self, mode: str) -> None:
        labels = self.findChildren(QLabel)
        if labels:
            labels[0].setText(_cheat_sheet_html(mode))


def _cheat_sheet_html(mode: str) -> str:
    rows = [
        ("食指点指", "移动光标 / 笔尖悬停"),
        ("拇指+食指捏合", "单击；保持 → 拖拽；绘画模式 → 落笔"),
        ("两次快速捏合", "双击（<350ms）"),
        ("V 字保持 0.35s", "右键 / 调色菜单"),
        ("双指并拢上下移动", "滚动"),
        ("张开手掌", "立即暂停并抬起按键"),
        ("握拳", "P1 相对模式离合（规划中）"),
    ]
    html = [
        "<table cellspacing='0' cellpadding='5' width='100%'>",
        "<tr><th align='left' style='color:#7f93a6;font-weight:600'>手势</th>"
        "<th align='left' style='color:#7f93a6;font-weight:600'>动作</th></tr>",
    ]
    for i, (g, a) in enumerate(rows):
        color = "#101c27" if i % 2 == 0 else "transparent"
        html.append(
            f"<tr style='background:{color}'><td style='color:#cfe6f7'>{g}</td>"
            f"<td style='color:#9fb6c9'>{a}</td></tr>"
        )
    html.append("</table>")
    return "".join(html)


class LogList(QListWidget):
    def __init__(self, parent=None, max_items: int = 300):
        super().__init__(parent)
        self.max_items = max_items
        self.setFont(QFont("Cascadia Mono", 9))
        self.setSelectionMode(QListWidget.NoSelection)
        self.setFocusPolicy(Qt.NoFocus)
        self.setAlternatingRowColors(False)
        self.setWordWrap(True)

    def append_lines(self, lines: Iterable[str]) -> None:
        for line in lines:
            item = QListWidgetItem(str(line))
            self.addItem(item)
            self.scrollToBottom()
        while self.count() > self.max_items:
            self.takeItem(0)

    def append_line(self, line: str) -> None:
        self.append_lines([line])
