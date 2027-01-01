"""合成手部关键点与演示剧情（用于回放演示、单元测试与无摄像头环境）.

本模块不依赖 MediaPipe/OpenCV。生成的关键点遵循 21 点手部拓扑，
仅用于驱动状态机与界面演示，不代表真实检测结果。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np

from .calibration import ScreenRect, inverse_default_map

# MediaPipe 手部骨架连线（用于预览绘制）
HAND_CONNECTIONS: tuple[tuple[int, int], ...] = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),
    (5, 9),
    (9, 10),
    (10, 11),
    (11, 12),
    (9, 13),
    (13, 14),
    (14, 15),
    (15, 16),
    (13, 17),
    (17, 18),
    (18, 19),
    (19, 20),
    (0, 17),
)

# 手指 MCP / PIP / DIP / TIP 在“手掌局部坐标系”的伸直位置，y 向上，手掌长度 = 1
_EXTENDED = {
    "index": [(-0.28, 0.95), (-0.30, 1.30), (-0.31, 1.55), (-0.32, 1.85)],
    "middle": [(0.0, 1.00), (0.0, 1.40), (0.0, 1.65), (0.0, 1.95)],
    "ring": [(0.22, 0.95), (0.24, 1.33), (0.26, 1.56), (0.28, 1.80)],
    "pinky": [(0.40, 0.87), (0.44, 1.18), (0.47, 1.36), (0.50, 1.55)],
}
_FOLDED_TOWARD = {"index": 1.0, "middle": 0.0, "ring": -1.0, "pinky": -1.0}
_JOINT_INDEX = {
    "index": (5, 6, 7, 8),
    "middle": (9, 10, 11, 12),
    "ring": (13, 14, 15, 16),
    "pinky": (17, 18, 19, 20),
}


def _folded_finger(mcp: tuple[float, float], toward: float) -> list[tuple[float, float]]:
    x, y = mcp
    return [
        (x, y),
        (x, y + 0.30),
        (x + 0.08 * toward, y + 0.16),
        (x + 0.16 * toward, y + 0.02),
    ]


def local_pose(gesture: str, pinch_ratio: float = 0.12) -> np.ndarray:
    """返回局部手部姿态 (21, 2)，y 向上，手掌长度=1，手腕在原点."""
    pts = np.zeros((21, 2), dtype=float)
    if gesture not in ("point", "pinch", "v_sign", "two_finger", "open_palm", "fist"):
        gesture = "point"

    # 非拇指四指
    extended_set = {
        "point": {"index"},
        "pinch": {"index"},
        "v_sign": {"index", "middle"},
        "two_finger": {"index", "middle"},
        "open_palm": {"index", "middle", "ring", "pinky"},
        "fist": set(),
    }[gesture]
    for finger in ("index", "middle", "ring", "pinky"):
        idx = _JOINT_INDEX[finger]
        mcp = _EXTENDED[finger][0]
        if finger in extended_set:
            if gesture == "v_sign":
                coords = {
                    "index": [(-0.28, 0.95), (-0.40, 1.30), (-0.50, 1.55), (-0.62, 1.80)],
                    "middle": [(0.0, 1.00), (0.10, 1.40), (0.20, 1.66), (0.30, 1.92)],
                }[finger]
            elif gesture == "two_finger":
                coords = {
                    "index": [(-0.28, 0.95), (-0.28, 1.30), (-0.22, 1.60), (-0.12, 1.88)],
                    "middle": [(0.0, 1.00), (0.0, 1.40), (0.03, 1.66), (0.06, 1.92)],
                }[finger]
            elif gesture == "open_palm":
                coords = {
                    "index": [(-0.30, 0.95), (-0.36, 1.30), (-0.40, 1.58), (-0.42, 1.82)],
                    "middle": [(0.0, 1.00), (0.0, 1.42), (0.0, 1.72), (0.0, 1.98)],
                    "ring": [(0.24, 0.95), (0.30, 1.32), (0.34, 1.58), (0.36, 1.82)],
                    "pinky": [(0.41, 0.87), (0.50, 1.16), (0.57, 1.37), (0.62, 1.55)],
                }[finger]
            else:
                coords = _EXTENDED[finger]
            pts[list(idx)] = coords
        else:
            pts[list(idx)] = _folded_finger(mcp, _FOLDED_TOWARD[finger])

    # 拇指
    if gesture == "open_palm":
        pts[1:5] = [(-0.35, 0.30), (-0.55, 0.50), (-0.75, 0.70), (-0.95, 0.90)]
    elif gesture == "pinch":
        index_tip = pts[8]
        direction = np.array([0.8, -0.6])
        thumb_tip = index_tip + direction * float(pinch_ratio)
        cmc = np.array([-0.35, 0.30])
        pts[1] = cmc
        pts[2] = cmc + (thumb_tip - cmc) * 0.45
        pts[3] = cmc + (thumb_tip - cmc) * 0.78
        pts[4] = thumb_tip
    else:
        # 折叠：IP 关节弯曲
        pts[1:5] = [(-0.35, 0.30), (-0.52, 0.44), (-0.38, 0.56), (-0.26, 0.48)]
    return pts


def make_landmarks(
    gesture: str = "point",
    tip_xy: tuple[float, float] = (0.5, 0.5),
    size: float = 0.16,
    pinch_ratio: float = 0.12,
) -> np.ndarray:
    """生成归一化 (21, 3) 关键点，使食指尖位于 tip_xy."""
    local = local_pose(gesture, pinch_ratio)
    local_tip = local[8].copy()
    tip = np.asarray(tip_xy, dtype=float)
    wrist = tip - np.array([local_tip[0] * size, -local_tip[1] * size])
    xy = wrist[None, :] + np.column_stack([local[:, 0] * size, -local[:, 1] * size])
    z = np.zeros((21, 1), dtype=float)
    return np.round(np.hstack([xy, z]), 6)


@dataclass(frozen=True)
class SyntheticFrame:
    landmarks: np.ndarray
    gesture: str
    label: str
    pinch_ratio: float


class Storyboard:
    """一段可循环的合成演示剧情."""

    def __init__(self, name: str, screen: ScreenRect, comfort: float = 0.8) -> None:
        self.name = name
        self.screen = screen
        self.comfort = comfort
        self.calibration_target: tuple[float, float] | None = None
        self._segments: list[tuple[float, float, str, str, Callable[[float], tuple[float, float]], Callable[[float], float]]] = []
        if name == "draw_demo":
            self._build_draw()
        elif name == "calibration":
            self._build_calibration()
        else:
            self.name = "mouse_demo"
            self._build_mouse()
        self.duration = self._segments[-1][1]

    # --- 场景 ---
    def _seg(
        self,
        t0: float,
        t1: float,
        gesture: str,
        label: str,
        path: Callable[[float], tuple[float, float]],
        ratio: Callable[[float], float] | None = None,
        pinch_ratio: float = 0.12,
    ) -> None:
        self._segments.append(
            (t0, t1, gesture, label, path, ratio or (lambda _u: pinch_ratio))
        )

    def _build_mouse(self) -> None:
        hold = lambda p: (lambda _u: p)  # noqa: E731
        line = lambda p0, p1: (  # noqa: E731
            lambda u: (p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u)
        )
        self._seg(0.0, 1.2, "point", "悬停", hold((0.34, 0.46)))
        self._seg(1.2, 2.2, "point", "移动光标", line((0.34, 0.46), (0.60, 0.34)))
        self._seg(2.2, 2.33, "pinch", "单击", hold((0.60, 0.34)))
        self._seg(2.33, 2.47, "point", "松开", hold((0.60, 0.34)))
        self._seg(2.47, 2.60, "pinch", "双击", hold((0.60, 0.34)))
        self._seg(2.60, 3.05, "point", "悬停", hold((0.60, 0.34)))
        self._seg(3.05, 3.25, "pinch", "按住", hold((0.36, 0.58)))
        self._seg(3.25, 4.20, "pinch", "拖拽", line((0.36, 0.58), (0.64, 0.64)))
        self._seg(4.20, 4.55, "point", "释放", hold((0.64, 0.64)))
        self._seg(4.55, 5.45, "v_sign", "V 字右键确认", hold((0.30, 0.48)))
        self._seg(5.45, 6.30, "point", "移动光标", line((0.30, 0.48), (0.52, 0.50)))
        self._seg(6.30, 7.45, "two_finger", "双指滚动（上）", lambda u: (0.52, 0.55 - 0.30 * u))
        self._seg(7.45, 8.60, "two_finger", "双指滚动（下）", lambda u: (0.52, 0.25 + 0.30 * u))
        self._seg(8.60, 9.20, "point", "悬停", line((0.52, 0.55), (0.34, 0.46)))

    def _build_draw(self) -> None:
        def heart(u: float) -> tuple[float, float]:
            t = 2 * np.pi * u
            hx = 16 * np.sin(t) ** 3
            hy = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
            return (0.50 + hx * 0.0135, 0.42 - hy * 0.0135)

        hold = lambda p: (lambda _u: p)  # noqa: E731
        self._seg(0.0, 1.0, "point", "悬停", hold((0.50, 0.30)))
        self._seg(1.0, 5.2, "pinch", "落笔绘制爱心", heart, lambda u: 0.12 + 0.08 * (0.5 + 0.5 * np.sin(2 * np.pi * u * 2)))
        self._seg(5.2, 6.0, "point", "抬笔", hold((0.50, 0.30)))

        def wave(u: float) -> tuple[float, float]:
            return (0.25 + 0.50 * u, 0.52 + 0.06 * np.sin(4 * np.pi * u))

        self._seg(6.0, 8.6, "pinch", "波浪笔迹", wave, lambda u: 0.10 + 0.12 * u)
        self._seg(8.6, 9.4, "point", "悬停", hold((0.50, 0.40)))
        self._seg(9.4, 10.45, "v_sign", "V 字调色菜单", hold((0.35, 0.42)))
        self._seg(10.45, 11.0, "point", "悬停", hold((0.35, 0.42)))

    def _build_calibration(self) -> None:
        def circle(u: float) -> tuple[float, float]:
            a = 2 * np.pi * u
            return (0.5 + 0.05 * np.cos(a), 0.5 + 0.05 * np.sin(a))

        self._seg(0.0, 60.0, "point", "校准演示", circle)

    # --- 采样 ---
    def set_calibration_target(self, pixel: tuple[float, float] | None) -> None:
        self.calibration_target = pixel

    def sample(self, t: float) -> SyntheticFrame:
        u = t % self.duration
        seg = self._segments[-1]
        for item in self._segments:
            if item[0] <= u < item[1]:
                seg = item
                break
        t0, t1, gesture, label, path, ratio_fn = seg
        local_u = 0.0 if t1 <= t0 else (u - t0) / (t1 - t0)
        if self.name == "calibration" and self.calibration_target is not None:
            base = inverse_default_map(self.calibration_target, self.screen, self.comfort)
            # 轻微呼吸，避免完全静止
            x = base[0] + 0.004 * np.cos(2 * np.pi * t * 0.7)
            y = base[1] + 0.004 * np.sin(2 * np.pi * t * 0.7)
        else:
            x, y = path(local_u)
        pinch_ratio = float(ratio_fn(local_u))
        landmarks = make_landmarks(gesture, (x, y), pinch_ratio=pinch_ratio)
        return SyntheticFrame(landmarks, gesture, label, pinch_ratio)


SCENARIOS = ("mouse_demo", "draw_demo", "calibration")
