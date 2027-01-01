"""物理像素（Win32/校准坐标系）与 Qt 逻辑坐标之间的换算.

Windows 在 125%/150%/200% 缩放下，Win32 的屏幕/光标坐标是物理像素，
而 Qt 控件的 geometry / paint 使用设备无关的逻辑像素。
本模块按显示器把物理坐标线性映射到对应 QScreen 的逻辑坐标。
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QRectF
from PySide6.QtGui import QGuiApplication

from ..core.calibration import ScreenRect
from ..system.screen import MonitorInfo, list_monitors


@dataclass
class ScreenPair:
    name: str
    physical: ScreenRect
    logical: QRectF
    dpr: float


def screen_pairs() -> list[ScreenPair]:
    try:
        screens = QGuiApplication.screens()
    except Exception:
        screens = []
    physical = list_monitors()
    pairs: list[ScreenPair] = []
    used: set[int] = set()
    for index, screen in enumerate(screens):
        geo = screen.geometry()
        logical = QRectF(geo.x(), geo.y(), geo.width(), geo.height())
        phys: MonitorInfo | None = None
        name = screen.name()
        for j, mon in enumerate(physical):
            if j in used:
                continue
            if name and mon.name.lower() == name.lower():
                phys = mon
                used.add(j)
                break
        if phys is None and index < len(physical) and index not in used:
            phys = physical[index]
            used.add(index)
        if phys is None:
            phys = MonitorInfo(name or f"screen{index}", ScreenRect(geo.x(), geo.y(), geo.width(), geo.height()), index == 0)
        pairs.append(ScreenPair(phys.name, phys.rect, logical, float(screen.devicePixelRatio())))
    # 物理屏存在而 Qt 没匹配到的，按同比例补一个逻辑矩形
    if pairs and len(pairs) < len(physical):
        base = pairs[0]
        sx = base.logical.width() / max(1, base.physical.width)
        sy = base.logical.height() / max(1, base.physical.height)
        origin_phys = physical[0].rect
        origin_log = base.logical
        for mon in physical:
            if any(p.physical == mon.rect for p in pairs):
                continue
            pairs.append(
                ScreenPair(
                    mon.name,
                    mon.rect,
                    QRectF(
                        origin_log.x() + (mon.rect.left - origin_phys.left) * sx,
                        origin_log.y() + (mon.rect.top - origin_phys.top) * sy,
                        mon.rect.width * sx,
                        mon.rect.height * sy,
                    ),
                    base.dpr,
                )
            )
    return pairs


def physical_to_logical(x: float, y: float) -> tuple[float, float]:
    pairs = screen_pairs()
    for pair in pairs:
        if pair.physical.contains(x, y):
            sx = pair.logical.width() / max(1, pair.physical.width)
            sy = pair.logical.height() / max(1, pair.physical.height)
            return (
                pair.logical.x() + (x - pair.physical.left) * sx,
                pair.logical.y() + (y - pair.physical.top) * sy,
            )
    if pairs:
        pair = pairs[0]
        sx = pair.logical.width() / max(1, pair.physical.width)
        sy = pair.logical.height() / max(1, pair.physical.height)
        return (
            pair.logical.x() + (x - pair.physical.left) * sx,
            pair.logical.y() + (y - pair.physical.top) * sy,
        )
    return (x, y)


def logical_union() -> QRectF:
    rect = QRectF()
    for screen in QGuiApplication.screens():
        geo = screen.geometry()
        r = QRectF(geo.x(), geo.y(), geo.width(), geo.height())
        rect = r if rect.isNull() else rect.united(r)
    return rect


def logical_rect_for_physical(rect: ScreenRect) -> QRectF:
    """把物理矩形（如校准目标屏）映射为 Qt 逻辑矩形."""
    pairs = screen_pairs()
    if not pairs:
        return QRectF(rect.left, rect.top, rect.width, rect.height)
    out = QRectF()
    for pair in pairs:
        left = max(rect.left, pair.physical.left)
        top = max(rect.top, pair.physical.top)
        right = min(rect.right, pair.physical.right)
        bottom = min(rect.bottom, pair.physical.bottom)
        if right <= left or bottom <= top:
            continue
        sx = pair.logical.width() / max(1, pair.physical.width)
        sy = pair.logical.height() / max(1, pair.physical.height)
        r = QRectF(
            pair.logical.x() + (left - pair.physical.left) * sx,
            pair.logical.y() + (top - pair.physical.top) * sy,
            (right - left) * sx,
            (bottom - top) * sy,
        )
        out = r if out.isNull() else out.united(r)
    if out.isNull():
        pair = pairs[0]
        sx = pair.logical.width() / max(1, pair.physical.width)
        sy = pair.logical.height() / max(1, pair.physical.height)
        return QRectF(
            pair.logical.x() + (rect.left - pair.physical.left) * sx,
            pair.logical.y() + (rect.top - pair.physical.top) * sy,
            rect.width * sx,
            rect.height * sy,
        )
    return out


def physical_point_to_logical_size(width: float, height: float) -> tuple[float, float]:
    pairs = screen_pairs()
    if not pairs:
        return (width, height)
    pair = pairs[0]
    return (
        width * pair.logical.width() / max(1, pair.physical.width),
        height * pair.logical.height() / max(1, pair.physical.height),
    )
