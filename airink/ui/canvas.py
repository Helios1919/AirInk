"""自有画板：QPainter 绘制、笔压、撤销/重做、导出 PNG."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from ..core.events import EventKind
from .ui_coords import physical_to_logical
from .widgets import PressureBar, card, card_title


class CanvasWidget(QWidget):
    pressure_changed = Signal(float)
    stroke_state_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(360, 240)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._image = QImage(QSize(1200, 700), QImage.Format_ARGB32_Premultiplied)
        self._image.fill(QColor("#ffffff"))
        self._size_initialized = False
        self._undo: list[QImage] = []
        self._redo: list[QImage] = []
        self._drawing = False
        self._last: QPointF | None = None
        self._pressure = 0.0
        self._pressure_map = True
        self._mouse_enabled = True
        self._brush_color = QColor("#2563eb")
        self._brush_width = 10
        self._air_down = False
        self._air_last: QPointF | None = None
        self._air_pressure = 0.0
        self._eraser = False
        self._max_undo = 40
        self._down_point: QPointF | None = None
        self.setMouseTracking(True)

    # ------------------------------------------------------------------ 属性
    def set_mouse_enabled(self, enabled: bool) -> None:
        self._mouse_enabled = bool(enabled)
        self.setCursor(Qt.CrossCursor if enabled else Qt.ArrowCursor)

    def set_brush_color(self, color: QColor) -> None:
        self._eraser = False
        self._brush_color = QColor(color)

    def set_eraser(self, enabled: bool) -> None:
        self._eraser = bool(enabled)

    def set_brush_width(self, width: int) -> None:
        self._brush_width = max(1, int(width))

    def set_pressure_map(self, enabled: bool) -> None:
        self._pressure_map = bool(enabled)

    def is_eraser(self) -> bool:
        return self._eraser

    def brush_color(self) -> QColor:
        return self._brush_color

    def brush_width(self) -> int:
        return self._brush_width

    # ------------------------------------------------------------------ 画布
    def resizeEvent(self, event) -> None:  # noqa: N802
        new_size = event.size()
        if new_size.width() < 1 or new_size.height() < 1:
            return
        if not self._size_initialized:
            self._image = QImage(new_size, QImage.Format_ARGB32_Premultiplied)
            self._image.fill(QColor("#ffffff"))
            self._size_initialized = True
            return
        if new_size == self._image.size():
            return
        old = self._image
        self._image = QImage(new_size, QImage.Format_ARGB32_Premultiplied)
        self._image.fill(QColor("#ffffff"))
        painter = QPainter(self._image)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.drawImage(self._image.rect(), old)
        painter.end()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        painter.drawImage(self.rect(), self._image)
        painter.end()

    def _push_undo(self) -> None:
        self._undo.append(self._image.copy())
        if len(self._undo) > self._max_undo:
            self._undo.pop(0)
        self._redo.clear()

    def undo(self) -> None:
        if not self._undo:
            return
        self._redo.append(self._image.copy())
        self._image = self._undo.pop()
        self.update()

    def redo(self) -> None:
        if not self._redo:
            return
        self._undo.append(self._image.copy())
        self._image = self._redo.pop()
        self.update()

    def clear_canvas(self) -> None:
        self._push_undo()
        self._image.fill(QColor("#ffffff"))
        self.update()

    def export_png(self, path: str | Path) -> bool:
        return bool(self._image.save(str(path), "PNG"))

    def _pen(self, pressure: float, mouse: bool = False) -> QPen:
        if self._eraser:
            color = QColor("#ffffff")
        else:
            color = QColor(self._brush_color)
        if mouse:
            width = float(self._brush_width)
        elif self._pressure_map:
            width = self._brush_width * (0.22 + 0.78 * max(0.0, min(1.0, pressure)))
        else:
            width = float(self._brush_width)
        pen = QPen(color, max(1.0, width))
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        return pen

    def _draw_segment(self, start: QPointF, end: QPointF, pressure: float, mouse: bool = False) -> None:
        painter = QPainter(self._image)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setPen(self._pen(pressure, mouse))
        # 小幅抖动也让线条连续
        if (end - start).manhattanLength() < 0.3:
            painter.drawPoint(end)
        else:
            painter.drawLine(start, end)
        painter.end()
        self.update()

    # ------------------------------------------------------------------ 鼠标绘制
    def mousePressEvent(self, event) -> None:  # noqa: N802
        if not self._mouse_enabled or event.button() != Qt.LeftButton:
            return super().mousePressEvent(event)
        point = event.position()
        self._push_undo()
        self._drawing = True
        self._last = point
        self._down_point = point
        self._draw_segment(point, point, 1.0, mouse=True)
        self.stroke_state_changed.emit("鼠标落笔")
        self.pressure_changed.emit(1.0)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if not self._drawing or self._last is None:
            return
        point = event.position()
        self._draw_segment(self._last, point, 1.0, mouse=True)
        self._last = point

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.LeftButton:
            return
        if self._drawing:
            self._drawing = False
            self._last = None
            self.stroke_state_changed.emit("鼠标抬笔")

    # ------------------------------------------------------------------ 隔空绘制
    def _to_local(self, x: float, y: float) -> QPointF:
        lx, ly = physical_to_logical(x, y)
        origin = self.mapToGlobal(self.rect().topLeft())
        return QPointF(lx - origin.x(), ly - origin.y())

    def air_event(self, kind: str, x: float, y: float, pressure: float = 0.0) -> None:
        if kind == EventKind.PEN_DOWN:
            local = self._to_local(x, y)
            self._air_down = True
            self._air_pressure = pressure
            self._air_last = local if self.rect().contains(local.toPoint()) else None
            self._down_point = local
            self._push_undo()
            if self._air_last is not None:
                self._draw_segment(local, local, pressure)
                self.stroke_state_changed.emit("隔空落笔")
            self.pressure_changed.emit(pressure)
        elif kind == EventKind.PRESSURE:
            self._air_pressure = pressure
            self.pressure_changed.emit(pressure)
        elif kind == EventKind.MOVE:
            if not self._air_down:
                return
            local = self._to_local(x, y)
            inside = self.rect().contains(local.toPoint())
            if not inside:
                self._air_last = None
                return
            if self._air_last is None:
                self._air_last = local
                self._draw_segment(local, local, pressure or self._air_pressure)
            else:
                self._draw_segment(
                    self._air_last, local, pressure or self._air_pressure
                )
                self._air_last = local
        elif kind == EventKind.PEN_UP:
            if self._air_down:
                self._air_down = False
                self._air_last = None
                self.stroke_state_changed.emit("隔空抬笔")
            self.pressure_changed.emit(0.0)

    def air_down(self) -> bool:
        return self._air_down


class CanvasPage(QWidget):
    air_mode_changed = Signal(bool)

    COLORS = ("#111827", "#dc2626", "#ea580c", "#eab308", "#16a34a", "#0d9488", "#2563eb", "#7c3aed", "#db2777")

    def __init__(self, runtime, parent=None):
        super().__init__(parent)
        self.runtime = runtime
        self.canvas = CanvasWidget(self)
        self._color_buttons: list[QPushButton] = []
        self._color_group = QButtonGroup(self)
        self._color_group.setExclusive(True)
        self._air_mode = False
        self._build()
        self.canvas.pressure_changed.connect(self._on_pressure)
        self.canvas.stroke_state_changed.connect(self._on_stroke_state)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(14)

        toolbar_card, toolbar_layout = card()
        row = QHBoxLayout()
        row.setSpacing(8)
        self.air_btn = QPushButton("隔空绘制")
        self.air_btn.setCheckable(True)
        self.air_btn.setObjectName("PrimaryButton")
        self.air_btn.setToolTip("开启后自动切换为绘画模式；在本窗口内直接绘制，不向系统注入鼠标")
        self.air_btn.toggled.connect(self._on_air_toggled)
        row.addWidget(self.air_btn)
        self.mouse_btn = QPushButton("鼠标绘制")
        self.mouse_btn.setCheckable(True)
        self.mouse_btn.setChecked(True)
        self.mouse_btn.toggled.connect(self._on_mouse_toggled)
        row.addWidget(self.mouse_btn)
        row.addSpacing(12)
        for color in self.COLORS:
            b = QPushButton()
            b.setFixedSize(26, 26)
            b.setObjectName("ColorButton")
            b.setCheckable(True)
            b.setStyleSheet(
                f"QPushButton{{background:{color}; border-radius:9px; border:2px solid #22384a;}}"
                "QPushButton:checked{border:2px solid #f4f9fe;}"
            )
            b.setProperty("color", color)
            self._color_group.addButton(b)
            b.clicked.connect(lambda checked=False, c=color: self._pick_color(c))
            self._color_buttons.append(b)
            row.addWidget(b)
        self._color_buttons[6].setChecked(True)
        self.eraser_btn = QPushButton("橡皮")
        self.eraser_btn.setCheckable(True)
        self.eraser_btn.toggled.connect(self._on_eraser)
        row.addWidget(self.eraser_btn)
        row.addStretch(1)
        toolbar_layout.addLayout(row)
        tools_row = QHBoxLayout()
        tools_row.setSpacing(8)
        tools_row.addWidget(QLabel("笔宽"))
        self.width_slider = QSlider(Qt.Horizontal)
        self.width_slider.setRange(1, 40)
        self.width_slider.setValue(10)
        self.width_slider.setFixedWidth(140)
        self.width_slider.valueChanged.connect(self._on_width)
        tools_row.addWidget(self.width_slider)
        self.width_label = QLabel("10")
        self.width_label.setFixedWidth(24)
        tools_row.addWidget(self.width_label)
        self.pressure_check = QCheckBox("笔压")
        self.pressure_check.setChecked(True)
        self.pressure_check.toggled.connect(self.canvas.set_pressure_map)
        tools_row.addWidget(self.pressure_check)
        tools_row.addStretch(1)
        self.undo_btn = QPushButton("撤销")
        self.undo_btn.clicked.connect(self.canvas.undo)
        self.redo_btn = QPushButton("重做")
        self.redo_btn.clicked.connect(self.canvas.redo)
        self.clear_btn = QPushButton("清空")
        self.clear_btn.clicked.connect(self.canvas.clear_canvas)
        self.export_btn = QPushButton("导出 PNG")
        self.export_btn.clicked.connect(self._export)
        for b in (self.undo_btn, self.redo_btn, self.clear_btn, self.export_btn):
            tools_row.addWidget(b)
        toolbar_layout.addLayout(tools_row)
        root.addWidget(toolbar_card)

        canvas_card, canvas_layout = card(margins=(12, 12, 12, 12))
        self.canvas.setObjectName("Canvas")
        canvas_layout.addWidget(self.canvas)
        root.addWidget(canvas_card, 1)

        footer_card, footer_layout = card(margins=(16, 10, 16, 10))
        row2 = QHBoxLayout()
        row2.setSpacing(14)
        self.hint_label = QLabel("鼠标绘制：在画布上按住左键拖动。隔空绘制：切换到绘画模式，将食指点在画布内并捏合落笔。")
        self.hint_label.setObjectName("CardHint")
        self.hint_label.setWordWrap(True)
        row2.addWidget(self.hint_label, 1)
        row2.addWidget(QLabel("笔压"))
        self.pressure_bar = PressureBar()
        self.pressure_bar.setFixedWidth(150)
        row2.addWidget(self.pressure_bar)
        self.pressure_label = QLabel("0%")
        self.pressure_label.setFixedWidth(40)
        row2.addWidget(self.pressure_label)
        self.stroke_label = QLabel("抬笔")
        self.stroke_label.setObjectName("CardHint")
        self.stroke_label.setFixedWidth(78)
        row2.addWidget(self.stroke_label)
        footer_layout.addLayout(row2)
        root.addWidget(footer_card)

    def _pick_color(self, color: str) -> None:
        self.eraser_btn.setChecked(False)
        self.canvas.set_brush_color(QColor(color))
        for b in self._color_buttons:
            b.setChecked(b.property("color") == color)

    def _on_eraser(self, checked: bool) -> None:
        self.canvas.set_eraser(checked)

    def _on_width(self, value: int) -> None:
        self.canvas.set_brush_width(value)
        self.width_label.setText(str(value))

    def _on_air_toggled(self, checked: bool) -> None:
        if checked:
            self.mouse_btn.setChecked(False)
            self.canvas.set_mouse_enabled(False)
            self._air_mode = True
            self.hint_label.setText("隔空绘制：将食指点入画布，捏合落笔、松开抬笔；笔压控制笔宽。点击画布外或本窗口失去焦点即停止。")
        else:
            self._air_mode = False
            self.canvas.set_mouse_enabled(True)
            self.mouse_btn.setChecked(True)
            self.hint_label.setText("鼠标绘制：在画布上按住左键拖动。")
        self.air_mode_changed.emit(self._air_mode)

    def _on_mouse_toggled(self, checked: bool) -> None:
        if checked:
            if self.air_btn.isChecked():
                self.air_btn.setChecked(False)
            self.canvas.set_mouse_enabled(True)
            self._air_mode = False
            self.hint_label.setText("鼠标绘制：在画布上按住左键拖动。")
            self.air_mode_changed.emit(False)

    def start_air_mode(self) -> None:
        self.air_btn.setChecked(True)

    def stop_air_mode(self) -> None:
        if self.air_btn.isChecked():
            self.air_btn.setChecked(False)

    @property
    def air_mode(self) -> bool:
        return self._air_mode

    def _export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "导出画作",
            str(Path.home() / "AirInk_drawing.png"),
            "PNG 图片 (*.png)",
        )
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        ok = self.canvas.export_png(path)
        self.hint_label.setText(f"已导出：{path}" if ok else "导出失败，请检查路径与权限")

    def _on_pressure(self, pressure: float) -> None:
        self.pressure_bar.set_value(pressure)
        self.pressure_label.setText(f"{int(pressure * 100)}%")

    def _on_stroke_state(self, state: str) -> None:
        self.stroke_label.setText(state)

    def handle_events(self, events) -> None:
        for event in events:
            if event.kind in (
                EventKind.PEN_DOWN,
                EventKind.PEN_UP,
                EventKind.PRESSURE,
                EventKind.MOVE,
            ):
                self.canvas.air_event(event.kind, event.x, event.y, event.value)

    def update_from_packet(self, packet) -> None:
        if self._air_mode:
            self.pressure_bar.set_value(packet.status.pressure)
            self.pressure_label.setText(f"{int(packet.status.pressure * 100)}%")
