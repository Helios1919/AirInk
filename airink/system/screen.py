"""屏幕/显示器信息（Windows 多显示器 + 测试环境回退）."""

from __future__ import annotations

import ctypes
import os
import sys
from dataclasses import dataclass

from ..core.calibration import ScreenRect


@dataclass(frozen=True)
class MonitorInfo:
    name: str
    rect: ScreenRect
    primary: bool


def _env_rect() -> ScreenRect | None:
    spec = os.environ.get("AIRINK_SCREEN")
    if not spec:
        return None
    try:
        width, height = [int(v) for v in spec.lower().split("x")]
        left = int(os.environ.get("AIRINK_SCREEN_LEFT", "0"))
        top = int(os.environ.get("AIRINK_SCREEN_TOP", "0"))
        return ScreenRect(left, top, width, height)
    except (ValueError, TypeError):
        return None


def list_monitors() -> list[MonitorInfo]:
    env = _env_rect()
    if env is not None:
        return [MonitorInfo("env", env, True)]
    if sys.platform.startswith("win"):
        from ctypes import wintypes

        user32 = ctypes.windll.user32

        class RECT(ctypes.Structure):
            _fields_ = [
                ("left", wintypes.LONG),
                ("top", wintypes.LONG),
                ("right", wintypes.LONG),
                ("bottom", wintypes.LONG),
            ]

        class MONITORINFOEXW(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("rcMonitor", RECT),
                ("rcWork", RECT),
                ("dwFlags", wintypes.DWORD),
                ("szDevice", wintypes.WCHAR * 32),
            ]

        monitors: list[MonitorInfo] = []

        MONITORENUMPROC = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HANDLE, wintypes.HDC, ctypes.POINTER(RECT), wintypes.LPARAM
        )

        def _callback(hmonitor, hdc, lprect, lparam):  # type: ignore[no-untyped-def]
            info = MONITORINFOEXW()
            info.cbSize = ctypes.sizeof(MONITORINFOEXW)
            if user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
                rect = ScreenRect(
                    int(info.rcMonitor.left),
                    int(info.rcMonitor.top),
                    int(info.rcMonitor.right - info.rcMonitor.left),
                    int(info.rcMonitor.bottom - info.rcMonitor.top),
                )
                monitors.append(
                    MonitorInfo(str(info.szDevice), rect, bool(info.dwFlags & 1))
                )
            return True

        try:
            user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(_callback), 0)
        except OSError:
            pass
        if monitors:
            return monitors
    return [MonitorInfo("primary", ScreenRect(0, 0, 1920, 1080), True)]


def virtual_screen() -> ScreenRect:
    env = _env_rect()
    if env is not None:
        return env
    if sys.platform.startswith("win"):
        user32 = ctypes.windll.user32
        try:
            left = user32.GetSystemMetrics(76)
            top = user32.GetSystemMetrics(77)
            width = user32.GetSystemMetrics(78)
            height = user32.GetSystemMetrics(79)
            if width > 0 and height > 0:
                return ScreenRect(int(left), int(top), int(width), int(height))
        except OSError:
            pass
    monitors = list_monitors()
    left = min(m.rect.left for m in monitors)
    top = min(m.rect.top for m in monitors)
    right = max(m.rect.right for m in monitors)
    bottom = max(m.rect.bottom for m in monitors)
    return ScreenRect(left, top, right - left, bottom - top)


def primary_monitor() -> MonitorInfo:
    monitors = list_monitors()
    for m in monitors:
        if m.primary:
            return m
    return monitors[0]


def resolve_mapping_rect(spec: str = "primary") -> ScreenRect:
    """mapping.monitor：primary / all / index:N."""
    spec = (spec or "primary").strip().lower()
    if spec == "all":
        return virtual_screen()
    monitors = list_monitors()
    if spec.startswith("index:"):
        try:
            idx = int(spec.split(":", 1)[1]) - 1
            if 0 <= idx < len(monitors):
                return monitors[idx].rect
        except ValueError:
            pass
    for m in monitors:
        if m.primary:
            return m.rect
    return monitors[0].rect
