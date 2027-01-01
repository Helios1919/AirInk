"""指针/画笔事件定义."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class EventKind:
    MOVE = "move"
    LEFT_DOWN = "left_down"
    LEFT_UP = "left_up"
    CLICK = "click"
    RIGHT_CLICK = "right_click"
    WHEEL = "wheel"
    PEN_DOWN = "pen_down"
    PEN_UP = "pen_up"
    PRESSURE = "pressure"
    PAUSE = "pause"
    RESUME = "resume"
    MODE = "mode"

    ALL = {MOVE, LEFT_DOWN, LEFT_UP, CLICK, RIGHT_CLICK, WHEEL, PEN_DOWN, PEN_UP, PRESSURE, PAUSE, RESUME, MODE}


@dataclass(frozen=True)
class PointerEvent:
    kind: str
    x: float = 0.0
    y: float = 0.0
    value: float = 0.0
    timestamp: float = 0.0
    meta: dict[str, Any] = field(default_factory=dict)

    def describe(self) -> str:
        if self.kind == EventKind.MOVE:
            return f"MOVE ({self.x:.0f}, {self.y:.0f})"
        if self.kind == EventKind.WHEEL:
            return f"WHEEL {self.value:+.0f}"
        if self.kind in (EventKind.CLICK, EventKind.RIGHT_CLICK):
            extra = " (double)" if self.meta.get("double") else ""
            return f"{self.kind.upper()} ({self.x:.0f}, {self.y:.0f}){extra}"
        if self.kind == EventKind.PRESSURE:
            return f"PRESSURE {self.value:.2f}"
        if self.kind in (EventKind.PEN_DOWN, EventKind.PEN_UP, EventKind.LEFT_DOWN, EventKind.LEFT_UP):
            return f"{self.kind.upper()} ({self.x:.0f}, {self.y:.0f}) p={self.value:.2f}"
        return self.kind.upper()
