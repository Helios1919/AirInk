"""全局热键：Windows RegisterHotKey + 线程消息循环."""

from __future__ import annotations

import ctypes
import sys
import threading
from typing import Callable

from PySide6.QtCore import QThread, Signal

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

_KEY_NAMES = {
    "SPACE": 0x20,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "RETURN": 0x0D,
    "BACKSPACE": 0x08,
    "DELETE": 0x2E,
    "DEL": 0x2E,
    "INSERT": 0x2D,
    "HOME": 0x24,
    "END": 0x23,
    "PAGEUP": 0x21,
    "PGUP": 0x21,
    "PAGEDOWN": 0x22,
    "PGDN": 0x22,
    "UP": 0x26,
    "DOWN": 0x28,
    "LEFT": 0x25,
    "RIGHT": 0x27,
    "PLUS": 0xBB,
    "MINUS": 0xBD,
}


def parse_hotkey(combo: str) -> tuple[int, int]:
    """解析 'Ctrl+Alt+P' → (modifiers, vk)."""
    if not combo or not isinstance(combo, str):
        raise ValueError("热键为空")
    parts = [p.strip().upper() for p in combo.split("+") if p.strip()]
    if not parts:
        raise ValueError("热键为空")
    mods = 0
    key = parts[-1]
    for part in parts[:-1]:
        if part in ("CTRL", "CONTROL"):
            mods |= MOD_CONTROL
        elif part == "ALT":
            mods |= MOD_ALT
        elif part == "SHIFT":
            mods |= MOD_SHIFT
        elif part in ("WIN", "WINDOWS", "META"):
            mods |= MOD_WIN
        else:
            raise ValueError(f"未知修饰键: {part}")
    if key in _KEY_NAMES:
        vk = _KEY_NAMES[key]
    elif len(key) == 1 and (key.isalpha() or key.isdigit()):
        vk = ord(key)
    elif key.startswith("F") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x70 + int(key[1:]) - 1
    else:
        raise ValueError(f"未知按键: {key}")
    return mods, vk


class HotkeyThread(QThread):
    triggered = Signal(str)
    failed = Signal(str, str)

    def __init__(self, bindings: dict[str, str], parent=None) -> None:
        super().__init__(parent)
        self.bindings = dict(bindings)
        self._ready = threading.Event()
        self._thread_id: int | None = None
        self._registered: dict[int, str] = {}

    def run(self) -> None:  # noqa: D401
        if not sys.platform.startswith("win"):
            self._ready.set()
            return
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = int(kernel32.GetCurrentThreadId())
        for offset, (name, combo) in enumerate(self.bindings.items()):
            try:
                mods, vk = parse_hotkey(combo)
            except ValueError as exc:
                self.failed.emit(name, str(exc))
                continue
            hk_id = 0x4A00 + offset
            if user32.RegisterHotKey(None, hk_id, mods | MOD_NOREPEAT, vk):
                self._registered[hk_id] = name
            else:
                self.failed.emit(name, f"注册失败（{combo} 可能已被占用）")
        self._ready.set()

        msg = wintypes.MSG()
        WM_HOTKEY = 0x0312
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if int(msg.message) == WM_HOTKEY:
                name = self._registered.get(int(msg.wParam))
                if name:
                    self.triggered.emit(name)
        for hk_id in list(self._registered):
            user32.UnregisterHotKey(None, hk_id)
        self._registered.clear()

    def stop(self) -> None:
        self._ready.wait(timeout=1.0)
        if sys.platform.startswith("win") and self._thread_id:
            try:
                ctypes.windll.user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)
            except OSError:
                pass
        self.quit()
        self.wait(1500)


class HotkeyManager:
    """可复用的热键管理器封装（线程 + 回调）."""

    def __init__(self, bindings: dict[str, str], on_trigger: Callable[[str], None], on_error: Callable[[str, str], None] | None = None) -> None:
        self._thread = HotkeyThread(bindings)
        self._thread.triggered.connect(on_trigger)
        if on_error is not None:
            self._thread.failed.connect(on_error)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._thread.stop()
