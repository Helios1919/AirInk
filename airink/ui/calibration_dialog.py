"""五点校准对话框：全屏目标点、稳定保持采集、中心点校验."""

from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QDialog, QLabel, QPushButton

from ..config import save_config
from ..core.calibration import (
    Calibration,
    CalibrationCollector,
    calibration_targets,
)
from .theme import ACCENT, ACCENT_WARM, DANGER, SUCCESS
from .ui_coords import logical_rect_for_physical, physical_to_logical

STEP_NAMES = ("左上", "右上", "右下", "左下", "中心")


class CalibrationDialog(QDialog):
    def __init__(self, runtime, config_path=None, parent=None):
        super().__init__(parent)
        self.runtime = runtime
        self.config_path = config_path
        self._old_calibration: Calibration | None = runtime.calibration
        self._result: Calibration | None = None
        self._result_mode = False
        self._finished = False
        self._accepted = False
        self.setWindowFlags(
            Qt.Dialog | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        )
        self.setModal(True)
        self.screen = runtime.screen_rect()
        rect = logical_rect_for_physical(self.screen)
        self.setGeometry(rect.toRect())
        self.setWindowTitle("AirInk 五点校准")
        self._sx = 1.0
        self._sy = 1.0
        if rect.width() > 0 and self.screen.width > 0:
            self._sx = rect.width() / self.screen.width
            self._sy = rect.height() / self.screen.height
        self._targets = calibration_targets(self.screen)
        self._collector = self._new_collector()
        max_radius = max(64.0, min(self.screen.width, self.screen.height) * 0.055)
        self._radius_phys = max_radius
        self._collector.radius_px = self._radius_phys

        self.cancel_btn = QPushButton("取消校准", self)
        self.retry_btn = QPushButton("重新校准", self)
        self.save_btn = QPushButton("保存并关闭", self)
        self.save_btn.setObjectName("PrimaryButton")
        self.cancel_btn.clicked.connect(self.reject)
        self.retry_btn.clicked.connect(self._retry)
        self.save_btn.clicked.connect(self._accept)
        self.retry_btn.hide()
        self.save_btn.hide()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(30)
        self._start()

    def _new_collector(self) -> CalibrationCollector:
        return CalibrationCollector(
            self.screen,
            hold_s=0.55,
            radius_px=max(64.0, min(self.screen.width, self.screen.height) * 0.055),
            stability_norm=0.025,
        )

    def _start(self) -> None:
        # 用默认映射进行瞄准，避免旧校准影响重新校准
        self.runtime.set_calibration(None)
        self._collector = self._new_collector()
        self._collector.radius_px = self._radius_phys
        self._result_mode = False
        self._finished = False
        self.retry_btn.hide()
        self.save_btn.hide()
        self.cancel_btn.show()
        self.runtime.set_demo_target(self._collector.current_target)
        self.update()

    def _retry(self) -> None:
        self._start()

    def _tick(self) -> None:
        if self._result_mode or self._finished:
            return
        packet = self.runtime.latest_packet
        mapped = self.runtime.latest_mapped
        raw = self.runtime.latest_tip_raw
        if packet is None or mapped is None or raw is None or not packet.status.hand_present:
            self._collector.update(None, None, time.monotonic())
            self.update()
            return
        done = self._collector.update(mapped, raw, time.monotonic())
        if done:
            if self._collector.done:
                self._finish_collection()
            else:
                self.runtime.set_demo_target(self._collector.current_target)
        self.update()

    def _finish_collection(self) -> None:
        try:
            self._result = self._collector.result()
        except Exception:
            self._collector = self._new_collector()
            return
        self._result_mode = True
        self._finished = True
        self.runtime.set_demo_target(None)
        self.cancel_btn.show()
        self.retry_btn.show()
        self.save_btn.show()
        self._layout_buttons()
        self.update()

    def _accept(self) -> None:
        if self._result is None:
            return
        self.runtime.set_calibration(self._result)
        self.runtime.set_demo_target(None)
        try:
            save_config(self.runtime.cfg, self.config_path)
        except Exception:
            pass
        self._accepted = True
        self.accept()

    def reject(self) -> None:  # noqa: D401
        self._close_cleanup()
        self.runtime.set_calibration(self._old_calibration)
        super().reject()

    def accept(self) -> None:  # noqa: D401
        self._close_cleanup()
        super().accept()

    def _close_cleanup(self) -> None:
        self._timer.stop()
        self.runtime.set_demo_target(None)

    def closeEvent(self, event) -> None:  # noqa: N802
        if not self._accepted:
            event.ignore()
            self.reject()
            return
        self._timer.stop()
        super().closeEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._layout_buttons()

    def _layout_buttons(self) -> None:
        w, h = self.width(), self.height()
        self.cancel_btn.setGeometry(int(w / 2 - 55), 104, 110, 34)
        if self._result_mode:
            self.retry_btn.setGeometry(int(w / 2 - 175), int(h / 2 + 42), 160, 40)
            self.save_btn.setGeometry(int(w / 2 + 5), int(h / 2 + 42), 170, 40)

    def _phys_to_local(self, x: float, y: float) -> QPointF:
        lx, ly = physical_to_logical(x, y)
        geo = self.geometry()
        return QPointF(lx - geo.left(), ly - geo.top())

    # ------------------------------------------------------------------ 绘制
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(6, 10, 14, 244))
        # 淡网格
        painter.setPen(QPen(QColor(255, 255, 255, 8), 1))
        step = 80
        for x in range(0, self.width(), step):
            painter.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), step):
            painter.drawLine(0, y, self.width(), y)

        # 标题
        font = painter.font()
        font.setPixelSize(26)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#f0f7fd"))
        painter.drawText(QRectF(0, 26, self.width(), 40), Qt.AlignCenter, "五点校准")
        font.setPixelSize(14)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor("#8fa6b9"))
        if self._result_mode:
            painter.drawText(
                QRectF(0, 66, self.width(), 28),
                Qt.AlignCenter,
                "中心点校验完成",
            )
        else:
            count = min(self._collector.index + 1, 5)
            name = STEP_NAMES[min(self._collector.index, 4)]
            painter.drawText(
                QRectF(0, 66, self.width(), 28),
                Qt.AlignCenter,
                f"第 {count} / 5 点 · {name}",
            )

        if self._result_mode:
            self._paint_result(painter)
            return

        # 五个目标点
        radius = self._radius_phys * self._sx
        for i, target in enumerate(self._targets):
            center = self._phys_to_local(*target)
            if i < self._collector.index:
                painter.setPen(QPen(QColor(SUCCESS), 3))
                painter.setBrush(QColor(16, 60, 44, 90))
                painter.drawEllipse(center, radius * 0.55, radius * 0.55)
                painter.setPen(QColor(SUCCESS))
                painter.drawText(
                    QRectF(center.x() - radius, center.y() - radius, 2 * radius, 2 * radius),
                    Qt.AlignCenter,
                    "✓",
                )
            elif i == self._collector.index:
                painter.setPen(QPen(QColor(0, 0, 0, 150), 7))
                painter.setBrush(QColor(2, 8, 12, 160))
                painter.drawEllipse(center, radius, radius)
                painter.setPen(QPen(QColor(ACCENT_WARM), 4))
                painter.setBrush(Qt.NoBrush)
                painter.drawEllipse(center, radius, radius)
                # 进度弧
                outer = radius + 16
                rect = QRectF(center.x() - outer, center.y() - outer, 2 * outer, 2 * outer)
                painter.setPen(QPen(QColor(50, 46, 36), 6))
                painter.drawArc(rect, 90 * 16, -360 * 16)
                pen = QPen(QColor(SUCCESS), 6)
                pen.setCapStyle(Qt.RoundCap)
                painter.setPen(pen)
                painter.drawArc(rect, 90 * 16, int(-360 * 16 * self._collector.progress))
                # 十字
                painter.setPen(QPen(QColor(ACCENT_WARM), 2))
                painter.drawLine(
                    QPointF(center.x() - 16, center.y()),
                    QPointF(center.x() + 16, center.y()),
                )
                painter.drawLine(
                    QPointF(center.x(), center.y() - 16),
                    QPointF(center.x(), center.y() + 16),
                )
                painter.setPen(QColor("#f0f7fd"))
                font = painter.font()
                font.setPixelSize(18)
                font.setBold(True)
                painter.setFont(font)
                painter.drawText(
                    QRectF(center.x() - radius, center.y() - radius, 2 * radius, 2 * radius),
                    Qt.AlignCenter,
                    str(i + 1),
                )
            else:
                painter.setPen(QPen(QColor(70, 95, 115), 2))
                painter.setBrush(Qt.NoBrush)
                painter.drawEllipse(center, radius * 0.55, radius * 0.55)
                painter.setPen(QColor(80, 105, 125))
                painter.drawText(
                    QRectF(center.x() - radius, center.y() - radius, 2 * radius, 2 * radius),
                    Qt.AlignCenter,
                    str(i + 1),
                )

        # 指尖位置
        mapped = self.runtime.latest_mapped
        if mapped is not None:
            dot = self._phys_to_local(*mapped)
            tx, ty = self._collector.current_target
            tx_l, ty_l = physical_to_logical(tx, ty)
            inside = math.hypot(dot.x() + self.geometry().left() - tx_l, dot.y() + self.geometry().top() - ty_l) <= radius
            color = QColor(SUCCESS) if inside else QColor(ACCENT)
            painter.setPen(QPen(QColor(0, 0, 0, 160), 6))
            painter.setBrush(QColor(0, 0, 0, 100))
            painter.drawEllipse(dot, 13, 13)
            painter.setPen(QPen(color, 3))
            painter.setBrush(QColor(color.red(), color.green(), color.blue(), 80))
            painter.drawEllipse(dot, 9, 9)
            painter.setPen(QColor("#f4f9fe"))
            painter.drawText(
                QRectF(dot.x() - 9, dot.y() - 9, 18, 18), Qt.AlignCenter, "●"
            )
        else:
            font = painter.font()
            font.setPixelSize(15)
            painter.setFont(font)
            painter.setPen(QColor(DANGER))
            painter.drawText(
                QRectF(0, 100, self.width(), 30),
                Qt.AlignCenter,
                "未检测到手部：请将手放在摄像头画面内，保持食指点指。",
            )

        # 底部说明
        font = painter.font()
        font.setPixelSize(13)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor("#93a8bb"))
        painter.drawText(
            QRectF(40, self.height() - 76, self.width() - 80, 26),
            Qt.AlignCenter,
            "将食指点指对准高亮圆环，保持约 0.5 秒；蓝色圆点代表系统当前认为的指尖位置。",
        )
        painter.setPen(QColor("#6c8195"))
        painter.drawText(
            QRectF(40, self.height() - 46, self.width() - 80, 26),
            Qt.AlignCenter,
            "四个角点拟合透视变换，中心点用于校验误差；完成后可随时重新校准。",
        )

    def _paint_result(self, painter: QPainter) -> None:
        result = self._result
        assert result is not None
        w, h = self.width(), self.height()
        card = QRectF(w / 2 - 300, h / 2 - 190, 600, 300)
        painter.setPen(QPen(QColor(45, 70, 90), 1.5))
        painter.setBrush(QColor(10, 18, 26, 240))
        painter.drawRoundedRect(card, 18, 18)
        font = painter.font()
        font.setPixelSize(26)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(SUCCESS))
        painter.drawText(
            QRectF(card.left(), card.top() + 32, card.width(), 44),
            Qt.AlignCenter,
            "校准完成",
        )
        font.setPixelSize(15)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(QColor("#c6d6e5"))
        painter.drawText(
            QRectF(card.left(), card.top() + 96, card.width(), 26),
            Qt.AlignCenter,
            f"中心点校验误差：{result.center_error_px:.1f} px",
        )
        painter.drawText(
            QRectF(card.left(), card.top() + 126, card.width(), 26),
            Qt.AlignCenter,
            f"角点平均误差：{result.error_px:.1f} px",
        )
        threshold = max(80.0, 0.06 * max(self.screen.width, self.screen.height))
        good = result.center_error_px <= threshold
        painter.setPen(QColor(SUCCESS if good else QColor(ACCENT_WARM)))
        painter.drawText(
            QRectF(card.left(), card.top() + 164, card.width(), 26),
            Qt.AlignCenter,
            "误差在可接受范围内，可以直接使用。" if good else "中心误差偏大，建议重新校准或检查手部位置与光照。",
        )
        painter.end()
