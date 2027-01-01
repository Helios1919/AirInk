from __future__ import annotations

import numpy as np
import pytest

from airink.config import GestureConfig
from airink.core.calibration import ScreenRect
from airink.core.synthetic import make_landmarks
from airink.vision.features import extract_features


@pytest.fixture
def gcfg() -> GestureConfig:
    return GestureConfig()


@pytest.fixture
def screen() -> ScreenRect:
    return ScreenRect(0, 0, 1920, 1080)


def feature_at(pose: str, tip=(0.5, 0.4), cfg: GestureConfig | None = None, pinch_ratio: float = 0.12):
    cfg = cfg or GestureConfig()
    lm = make_landmarks(pose, tip, pinch_ratio=pinch_ratio)
    return extract_features(lm, cfg)


def pixel(tip=(0.5, 0.4)) -> tuple[float, float]:
    return (tip[0] * 1920.0, tip[1] * 1080.0)
