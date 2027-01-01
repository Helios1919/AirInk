"""摄像头归一化坐标 → 屏幕像素的映射与五点校准."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable, Sequence

import numpy as np


@dataclass(frozen=True)
class ScreenRect:
    left: int = 0
    top: int = 0
    width: int = 1920
    height: int = 1080

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height

    @property
    def center(self) -> tuple[float, float]:
        return (self.left + self.width / 2.0, self.top + self.height / 2.0)

    def as_tuple(self) -> tuple[int, int, int, int]:
        return (self.left, self.top, self.width, self.height)

    def contains(self, x: float, y: float) -> bool:
        return self.left <= x < self.right and self.top <= y < self.bottom

    def clamp(self, x: float, y: float) -> tuple[float, float]:
        return (
            min(max(x, self.left), self.right - 1),
            min(max(y, self.top), self.bottom - 1),
        )

    def to_dict(self) -> list[int]:
        return [self.left, self.top, self.width, self.height]

    @staticmethod
    def from_dict(data: Sequence[int] | dict[str, Any]) -> "ScreenRect":
        if isinstance(data, dict):
            return ScreenRect(int(data["left"]), int(data["top"]), int(data["width"]), int(data["height"]))
        left, top, width, height = data
        return ScreenRect(int(left), int(top), int(width), int(height))


def default_map(
    normalized: tuple[float, float] | np.ndarray,
    screen: ScreenRect,
    comfort: float = 0.8,
) -> tuple[float, float]:
    """默认映射：使用画面中央 comfort 区域映射整个屏幕."""
    x = float(normalized[0])
    y = float(normalized[1])
    comfort = max(0.2, min(1.0, comfort))
    u = 0.5 + (x - 0.5) / comfort
    v = 0.5 + (y - 0.5) / comfort
    u = min(1.0, max(0.0, u))
    v = min(1.0, max(0.0, v))
    return (screen.left + u * (screen.width - 1), screen.top + v * (screen.height - 1))


def inverse_default_map(
    pixel: tuple[float, float], screen: ScreenRect, comfort: float = 0.8
) -> tuple[float, float]:
    comfort = max(0.2, min(1.0, comfort))
    u = (float(pixel[0]) - screen.left) / max(1, screen.width - 1)
    v = (float(pixel[1]) - screen.top) / max(1, screen.height - 1)
    return (0.5 + (u - 0.5) * comfort, 0.5 + (v - 0.5) * comfort)


def calibration_targets(screen: ScreenRect) -> list[tuple[float, float]]:
    """返回五个校准目标（像素）：左上、右上、右下、左下、中心."""
    mx = screen.width * 0.07
    my = screen.height * 0.08
    return [
        (screen.left + mx, screen.top + my),
        (screen.left + screen.width - mx, screen.top + my),
        (screen.left + screen.width - mx, screen.top + screen.height - my),
        (screen.left + mx, screen.top + screen.height - my),
        (screen.left + screen.width / 2.0, screen.top + screen.height / 2.0),
    ]


def _normalize_points(points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    center = points.mean(axis=0)
    mean_dist = np.mean(np.linalg.norm(points - center, axis=1))
    scale = np.sqrt(2.0) / max(mean_dist, 1e-9)
    matrix = np.array(
        [[scale, 0, -scale * center[0]], [0, scale, -scale * center[1]], [0, 0, 1.0]]
    )
    normalized = (points - center) * scale
    return normalized, matrix


def compute_homography(src: Sequence[Sequence[float]], dst: Sequence[Sequence[float]]) -> np.ndarray:
    """用归一化 DLT 估计单应矩阵（src → dst），至少 4 点."""
    src_arr = np.asarray(src, dtype=float)
    dst_arr = np.asarray(dst, dtype=float)
    if src_arr.shape != dst_arr.shape or src_arr.ndim != 2 or src_arr.shape[1] != 2:
        raise ValueError("源点和目标点必须是 N×2 数组")
    if len(src_arr) < 4:
        raise ValueError("单应矩阵至少需要 4 个点")
    src_n, t_src = _normalize_points(src_arr)
    dst_n, t_dst = _normalize_points(dst_arr)
    rows = []
    for (x, y), (u, v) in zip(src_n, dst_n):
        rows.append([-x, -y, -1, 0, 0, 0, u * x, u * y, u])
        rows.append([0, 0, 0, -x, -y, -1, v * x, v * y, v])
    matrix = np.asarray(rows, dtype=float)
    _, _, vt = np.linalg.svd(matrix)
    h_norm = vt[-1].reshape(3, 3)
    h = np.linalg.inv(t_dst) @ h_norm @ t_src
    if abs(h[2, 2]) > 1e-12:
        h = h / h[2, 2]
    return h


def apply_homography(h: np.ndarray, point: Sequence[float]) -> tuple[float, float]:
    vec = h @ np.array([float(point[0]), float(point[1]), 1.0])
    w = vec[2] if abs(vec[2]) > 1e-12 else 1e-12
    return (float(vec[0] / w), float(vec[1] / w))


@dataclass
class Calibration:
    homography: np.ndarray
    screen: ScreenRect
    error_px: float = 0.0
    center_error_px: float = 0.0
    samples: list[tuple[tuple[float, float], tuple[float, float]]] = field(default_factory=list)

    def map(self, normalized: Sequence[float]) -> tuple[float, float]:
        x, y = apply_homography(self.homography, normalized)
        return self.screen.clamp(x, y)

    @staticmethod
    def fit(samples: Sequence[tuple[Sequence[float], Sequence[float]]], screen: ScreenRect) -> "Calibration":
        """用前 4 个角点拟合，第 5 个中心点用于校验."""
        if len(samples) < 4:
            raise ValueError("校准至少需要 4 个采样点")
        src = np.asarray([s[0] for s in samples], dtype=float)
        dst = np.asarray([s[1] for s in samples], dtype=float)
        h = compute_homography(src[:4], dst[:4])
        errors = [float(np.hypot(*(np.array(apply_homography(h, s[0])) - np.array(s[1])))) for s in samples]
        center_error = errors[4] if len(errors) >= 5 else 0.0
        return Calibration(
            homography=h,
            screen=screen,
            error_px=float(np.mean(errors[:4])),
            center_error_px=center_error,
            samples=[(tuple(map(float, s[0])), tuple(map(float, s[1]))) for s in samples],
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "homography": self.homography.tolist(),
            "screen": self.screen.to_dict(),
            "error_px": self.error_px,
            "center_error_px": self.center_error_px,
            "samples": [[list(s[0]), list(s[1])] for s in self.samples],
        }

    @staticmethod
    def from_dict(data: dict[str, Any]) -> "Calibration":
        return Calibration(
            homography=np.asarray(data["homography"], dtype=float),
            screen=ScreenRect.from_dict(data.get("screen", [0, 0, 1920, 1080])),
            error_px=float(data.get("error_px", 0.0)),
            center_error_px=float(data.get("center_error_px", 0.0)),
            samples=[
                (tuple(map(float, s[0])), tuple(map(float, s[1])))
                for s in data.get("samples", [])
            ],
        )

    def validate(self) -> bool:
        return self.homography.shape == (3, 3) and np.all(np.isfinite(self.homography))


class CalibrationCollector:
    """逐帧收集校准点：食指点在目标圆内并保持稳定 hold_s 秒."""

    def __init__(
        self,
        screen: ScreenRect,
        hold_s: float = 0.5,
        radius_px: float = 100.0,
        stability_norm: float = 0.02,
    ) -> None:
        self.screen = screen
        self.targets = calibration_targets(screen)
        self.hold_s = max(float(hold_s), 1e-3)
        self.radius_px = float(radius_px)
        self.stability_norm = float(stability_norm)
        self.index = 0
        self.samples: list[tuple[tuple[float, float], tuple[float, float]]] = []
        self._hold_start: float | None = None
        self._anchor: np.ndarray | None = None
        self.progress = 0.0
        self.inside = False

    @property
    def current_target(self) -> tuple[float, float]:
        return self.targets[min(self.index, len(self.targets) - 1)]

    @property
    def done(self) -> bool:
        return self.index >= len(self.targets)

    def reset(self) -> None:
        self.__init__(self.screen, self.hold_s, self.radius_px, self.stability_norm)

    def update(
        self,
        mapped_xy: tuple[float, float] | None,
        raw_xy: tuple[float, float] | None,
        t: float,
    ) -> bool:
        """返回 True 表示刚完成一个采样点."""
        if self.done or mapped_xy is None or raw_xy is None:
            self._hold_start = None
            self._anchor = None
            self.progress = 0.0
            self.inside = False
            return False
        tx, ty = self.current_target
        dist = float(np.hypot(mapped_xy[0] - tx, mapped_xy[1] - ty))
        self.inside = dist <= self.radius_px
        if not self.inside:
            self._hold_start = None
            self._anchor = None
            self.progress = 0.0
            return False
        raw = np.asarray(raw_xy, dtype=float)
        if self._hold_start is None:
            self._hold_start = t
            self._anchor = raw.copy()
        elif self._anchor is not None and float(np.linalg.norm(raw - self._anchor)) > self.stability_norm:
            self._hold_start = t
            self._anchor = raw.copy()
        elapsed = t - self._hold_start
        self.progress = min(1.0, max(0.0, elapsed / self.hold_s))
        if elapsed >= self.hold_s:
            self.samples.append(((float(raw[0]), float(raw[1])), (float(tx), float(ty))))
            self.index += 1
            self._hold_start = None
            self._anchor = None
            self.progress = 0.0
            return True
        return False

    def result(self) -> Calibration:
        if len(self.samples) < 5:
            raise ValueError("尚未完成全部五点采样")
        return Calibration.fit(self.samples, self.screen)


class CursorMapper:
    """将归一化食指尖坐标映射到屏幕像素."""

    def __init__(self, screen: ScreenRect, comfort: float = 0.8, calibration: Calibration | None = None) -> None:
        self.screen = screen
        self.comfort = float(comfort)
        self.calibration = calibration

    def map(self, normalized: Sequence[float]) -> tuple[float, float]:
        if self.calibration is not None and self.calibration.validate():
            return self.calibration.map(normalized)
        return default_map(normalized, self.screen, self.comfort)

    def map_many(self, points: Iterable[Sequence[float]]) -> list[tuple[float, float]]:
        return [self.map(p) for p in points]
