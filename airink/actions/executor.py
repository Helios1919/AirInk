"""把 PointerEvent 分发给平台输入后端；维护按下状态."""

from __future__ import annotations

from typing import Iterable

from ..core.events import EventKind, PointerEvent
from .backends import NullBackend, RecordingBackend, WindowsInputBackend


def make_backend(simulate: bool = False):
    """创建输入后端：真实 Windows 或测试用后端."""
    import sys

    if simulate or not sys.platform.startswith("win"):
        return RecordingBackend() if simulate else NullBackend()
    try:
        return WindowsInputBackend()
    except Exception:
        return NullBackend()


class InputExecutor:
    def __init__(self, backend) -> None:
        self.backend = backend
        self.executed = 0
        self.last_kind = ""

    def apply(self, event: PointerEvent) -> None:
        kind = event.kind
        if kind == EventKind.MOVE:
            self.backend.move(event.x, event.y)
        elif kind == EventKind.LEFT_DOWN:
            self.backend.left_down()
        elif kind == EventKind.LEFT_UP:
            self.backend.left_up()
        elif kind == EventKind.CLICK:
            self.backend.click(event.x, event.y)
        elif kind == EventKind.RIGHT_CLICK:
            self.backend.right_click(event.x, event.y)
        elif kind == EventKind.WHEEL:
            self.backend.wheel(event.value)
        elif kind == EventKind.PEN_DOWN:
            self.backend.left_down()
        elif kind == EventKind.PEN_UP:
            self.backend.left_up()
        else:
            return
        self.executed += 1
        self.last_kind = kind

    def apply_many(self, events: Iterable[PointerEvent]) -> None:
        for event in events:
            self.apply(event)

    def release_all(self) -> None:
        self.backend.release_all()
