"""输入后端：Windows SendInput 与测试用记录后端."""

from __future__ import annotations

import ctypes
import sys
from dataclasses import dataclass, field

from ..core.calibration import ScreenRect


@dataclass
class InputCall:
    kind: str
    x: float = 0.0
    y: float = 0.0
    value: float = 0.0


class RecordingBackend:
    """测试/回放后端：只记录调用."""

    def __init__(self) -> None:
        self.calls: list[InputCall] = []

    def move(self, x: float, y: float) -> None:
        self.calls.append(InputCall("move", x, y))

    def left_down(self) -> None:
        self.calls.append(InputCall("left_down"))

    def left_up(self) -> None:
        self.calls.append(InputCall("left_up"))

    def click(self, x: float, y: float) -> None:
        self.calls.append(InputCall("click", x, y))

    def right_click(self, x: float, y: float) -> None:
        self.calls.append(InputCall("right_click", x, y))

    def wheel(self, delta: float) -> None:
        self.calls.append(InputCall("wheel", value=delta))

    def hwheel(self, delta: float) -> None:
        self.calls.append(InputCall("hwheel", value=delta))

    def release_all(self) -> None:
        self.calls.append(InputCall("release_all"))

    def clear(self) -> None:
        self.calls.clear()


class NullBackend:
    def move(self, x: float, y: float) -> None: ...
    def left_down(self) -> None: ...
    def left_up(self) -> None: ...
    def click(self, x: float, y: float) -> None: ...
    def right_click(self, x: float, y: float) -> None: ...
    def wheel(self, delta: float) -> None: ...
    def hwheel(self, delta: float) -> None: ...
    def release_all(self) -> None: ...


class WindowsInputBackend:
    """基于 SendInput 的 Windows 输入注入后端."""

    MOVE = 0x0001
    LEFTDOWN = 0x0002
    LEFTUP = 0x0004
    RIGHTDOWN = 0x0008
    RIGHTUP = 0x0010
    WHEEL = 0x0800
    HWHEEL = 0x1000
    ABSOLUTE = 0x8000
    VIRTUALDESK = 0x4000

    def __init__(self, virtual_screen: ScreenRect | None = None) -> None:
        if not sys.platform.startswith("win"):
            raise RuntimeError("WindowsInputBackend 仅在 Windows 上可用")
        from ctypes import wintypes

        self.user32 = ctypes.windll.user32
        self.screen = virtual_screen or self._detect_screen()
        self._left_pressed = False
        self._right_pressed = False
        self._failures = 0
        self.last_error: str = ""

        class MOUSEINPUT(ctypes.Structure):
            _fields_ = [
                ("dx", wintypes.LONG),
                ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [
                ("wVk", wintypes.WORD),
                ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.c_size_t),
            ]

        class HARDWAREINPUT(ctypes.Structure):
            _fields_ = [
                ("uMsg", wintypes.DWORD),
                ("wParamL", wintypes.WORD),
                ("wParamH", wintypes.WORD),
            ]

        class _INPUTUNION(ctypes.Union):
            _fields_ = [
                ("mi", MOUSEINPUT),
                ("ki", KEYBDINPUT),
                ("hi", HARDWAREINPUT),
            ]

        class INPUT(ctypes.Structure):
            _anonymous_ = ("u",)
            _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]

        self.MOUSEINPUT = MOUSEINPUT  # type: ignore[attr-defined]
        self.INPUT = INPUT  # type: ignore[attr-defined]
        self.user32.SendInput.argtypes = [
            wintypes.UINT,
            ctypes.POINTER(INPUT),
            ctypes.c_int,
        ]
        self.user32.SendInput.restype = wintypes.UINT

    @staticmethod
    def _detect_screen() -> ScreenRect:
        from ..system.screen import virtual_screen

        return virtual_screen()

    def _mouse_input(self, flags: int, x: int = 0, y: int = 0, data: int = 0):
        mi = self.MOUSEINPUT(x, y, data, flags, 0, 0)
        return self.INPUT(type=0, mi=mi)

    def _norm(self, x: float, y: float) -> tuple[int, int]:
        width = max(1, self.screen.width - 1)
        height = max(1, self.screen.height - 1)
        nx = int(round((float(x) - self.screen.left) * 65535.0 / width))
        ny = int(round((float(y) - self.screen.top) * 65535.0 / height))
        return (
            max(0, min(65535, nx)),
            max(0, min(65535, ny)),
        )

    def _send(self, inputs: list) -> None:
        if not inputs:
            return
        array = (self.INPUT * len(inputs))(*inputs)
        sent = self.user32.SendInput(len(inputs), array, ctypes.sizeof(self.INPUT))
        if sent != len(inputs):
            self._failures += 1
            self.last_error = f"SendInput 仅发送 {sent}/{len(inputs)} 个事件（可能被 UIPI 拦截）"

    def move(self, x: float, y: float) -> None:
        nx, ny = self._norm(x, y)
        self._send(
            [
                self._mouse_input(
                    self.MOVE | self.ABSOLUTE | self.VIRTUALDESK, nx, ny
                )
            ]
        )

    def click(self, x: float, y: float) -> None:
        nx, ny = self._norm(x, y)
        self._send(
            [
                self._mouse_input(self.MOVE | self.ABSOLUTE | self.VIRTUALDESK, nx, ny),
                self._mouse_input(self.LEFTDOWN),
                self._mouse_input(self.LEFTUP),
            ]
        )

    def left_down(self) -> None:
        self._send([self._mouse_input(self.LEFTDOWN)])
        self._left_pressed = True

    def left_up(self) -> None:
        self._send([self._mouse_input(self.LEFTUP)])
        self._left_pressed = False

    def right_click(self, x: float, y: float) -> None:
        nx, ny = self._norm(x, y)
        self._send(
            [
                self._mouse_input(self.MOVE | self.ABSOLUTE | self.VIRTUALDESK, nx, ny),
                self._mouse_input(self.RIGHTDOWN),
                self._mouse_input(self.RIGHTUP),
            ]
        )

    def wheel(self, delta: float) -> None:
        value = int(round(delta))
        if value == 0:
            return
        self._send([self._mouse_input(self.WHEEL, data=value & 0xFFFFFFFF)])

    def hwheel(self, delta: float) -> None:
        value = int(round(delta))
        if value == 0:
            return
        self._send([self._mouse_input(self.HWHEEL, data=value & 0xFFFFFFFF)])

    def release_all(self) -> None:
        """急停/退出时补齐 up，防止按键卡住."""
        inputs = []
        if self._left_pressed:
            inputs.append(self._mouse_input(self.LEFTUP))
            self._left_pressed = False
        if self._right_pressed:
            inputs.append(self._mouse_input(self.RIGHTUP))
            self._right_pressed = False
        if inputs:
            self._send(inputs)

    @property
    def failures(self) -> int:
        return self._failures
