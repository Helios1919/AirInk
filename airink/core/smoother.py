"""光标平滑：One Euro Filter / EMA / 关闭."""

from __future__ import annotations

import math

import numpy as np


def _alpha(cutoff: float, dt: float) -> float:
    tau = 1.0 / (2.0 * math.pi * max(cutoff, 1e-6))
    return 1.0 / (1.0 + tau / max(dt, 1e-6))


class _LowPass:
    def __init__(self) -> None:
        self.y: np.ndarray | None = None

    def __call__(self, x: np.ndarray, alpha: float) -> np.ndarray:
        if self.y is None:
            self.y = x.copy()
        else:
            self.y = alpha * x + (1.0 - alpha) * self.y
        return self.y

    def reset(self) -> None:
        self.y = None


class OneEuroFilter:
    """Casiez 等 (2012) One Euro Filter 的二维实现.

    时间戳驱动，速度越快截止频率越高（低延迟），静止时低截止频率（抗抖）。
    """

    def __init__(self, min_cutoff: float = 1.0, beta: float = 0.02, d_cutoff: float = 1.0) -> None:
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.d_cutoff = float(d_cutoff)
        self._x = _LowPass()
        self._dx = _LowPass()
        self._prev_x: np.ndarray | None = None
        self._prev_t: float | None = None

    def reset(self) -> None:
        self._x.reset()
        self._dx.reset()
        self._prev_x = None
        self._prev_t = None

    def filter(self, x: np.ndarray | list[float] | tuple[float, ...], t: float) -> np.ndarray:
        value = np.asarray(x, dtype=float).reshape(-1)
        if self._prev_x is None or self._prev_t is None:
            self._prev_x = value.copy()
            self._prev_t = t
            self._x.y = value.copy()
            self._dx.y = np.zeros_like(value)
            return value.copy()
        dt = max(t - self._prev_t, 1e-3)
        derivative = (value - self._prev_x) / dt
        alpha_d = _alpha(self.d_cutoff, dt)
        edx = self._dx(derivative, alpha_d)
        cutoff = self.min_cutoff + self.beta * np.abs(edx)
        alpha = np.array([_alpha(float(c), dt) for c in np.atleast_1d(cutoff)])
        if alpha.size == 1 and value.size > 1:
            alpha = np.full(value.size, float(alpha[0]))
        out = self._x(value, alpha)
        self._prev_x = value.copy()
        self._prev_t = t
        return out.copy()


class Smoother:
    """按配置选择平滑器."""

    def __init__(
        self,
        mode: str = "one_euro",
        min_cutoff: float = 1.0,
        beta: float = 0.02,
        d_cutoff: float = 1.0,
        ema_alpha: float = 0.35,
    ) -> None:
        self.mode = mode
        self.ema_alpha = float(ema_alpha)
        self._one_euro = OneEuroFilter(min_cutoff, beta, d_cutoff)
        self._ema: np.ndarray | None = None

    def reset(self) -> None:
        self._one_euro.reset()
        self._ema = None

    def filter(self, x: np.ndarray | list[float] | tuple[float, ...], t: float) -> np.ndarray:
        value = np.asarray(x, dtype=float).reshape(-1)
        if self.mode == "off":
            return value.copy()
        if self.mode == "ema":
            if self._ema is None:
                self._ema = value.copy()
            else:
                self._ema = self.ema_alpha * value + (1 - self.ema_alpha) * self._ema
            return self._ema.copy()
        return self._one_euro.filter(value, t)
