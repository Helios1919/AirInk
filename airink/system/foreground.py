"""前景窗口与进程识别."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path


def get_foreground_hwnd() -> int:
    if not sys.platform.startswith("win"):
        return 0


def get_foreground_pid() -> int:
    if not sys.platform.startswith("win"):
        return 0
    try:
        hwnd = ctypes.windll.user32.GetForegroundWindow()
        if not hwnd:
            return 0
        from ctypes import wintypes

        pid = wintypes.DWORD(0)
        ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return int(pid.value)
    except OSError:
        return 0
    try:
        return int(ctypes.windll.user32.GetForegroundWindow())
    except OSError:
        return 0


def _process_name_from_pid(pid: int) -> str:
    if not sys.platform.startswith("win"):
        return ""
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(1024)
        kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
            ctypes.POINTER(wintypes.DWORD),
        ]
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return Path(buf.value).name
    finally:
        kernel32.CloseHandle(handle)
    return ""


def get_foreground_process() -> tuple[int, int, str, str]:
    """返回 (hwnd, pid, 进程名, 窗口标题)."""
    if not sys.platform.startswith("win"):
        return (0, 0, "", "")
    hwnd = get_foreground_hwnd()
    if not hwnd:
        return (0, 0, "", "")
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    title = ctypes.create_unicode_buffer(512)
    user32.GetWindowTextW(hwnd, title, 512)
    return (int(hwnd), int(pid.value), _process_name_from_pid(int(pid.value)), title.value)


def enable_dpi_awareness() -> None:
    """声明 Per-Monitor V2 DPI 感知，避免 125%/150% 缩放坐标错位."""
    if not sys.platform.startswith("win"):
        return
    try:
        user32 = ctypes.windll.user32
        if hasattr(user32, "SetProcessDpiAwarenessContext"):
            user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
            return
    except OSError:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except OSError:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except OSError:
            pass
