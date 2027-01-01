from __future__ import annotations

import numpy as np
import pytest

from airink.core.smoother import OneEuroFilter, Smoother


def test_off_passthrough():
    s = Smoother("off")
    x = np.array([10.0, 20.0])
    np.testing.assert_allclose(s.filter(x, 0.0), x)
    np.testing.assert_allclose(s.filter([30, 40], 0.1), [30, 40])


def test_ema_converges_to_constant_signal():
    s = Smoother("ema", ema_alpha=0.5)
    values = []
    for i in range(20):
        values.append(s.filter([100.0, 50.0], i / 30))
    assert values[0].tolist() == [100.0, 50.0]
    assert abs(values[-1][0] - 100.0) < 0.01


def test_one_euro_first_sample_and_reset():
    f = OneEuroFilter(1.0, 0.02, 1.0)
    first = f.filter([5.0, 7.0], 1.0)
    np.testing.assert_allclose(first, [5.0, 7.0])
    out = f.filter([5.5, 7.2], 1.03)
    assert np.all(np.isfinite(out))
    f.reset()
    again = f.filter([50.0, 60.0], 2.0)
    np.testing.assert_allclose(again, [50.0, 60.0])


def test_one_euro_reduces_static_jitter():
    rng = np.random.default_rng(1)
    raw = 100.0 + rng.normal(0, 2.0, size=(240, 2))
    f = OneEuroFilter(min_cutoff=1.0, beta=0.02, d_cutoff=1.0)
    out = np.array([f.filter(v, i / 60) for i, v in enumerate(raw)])
    # 去掉初始瞬态
    raw_var = float(np.var(raw[60:, 0]))
    out_var = float(np.var(out[60:, 0]))
    assert out_var < raw_var


def test_one_euro_tracks_direction_and_step():
    f = OneEuroFilter(1.0, 0.02, 1.0)
    out = None
    for i in range(60):
        x = 0.0 if i < 20 else 100.0
        out = f.filter([x, x], i / 60)
    assert out is not None
    assert 0.0 < out[0] <= 100.0
    # 若干帧后应接近阶跃值
    for i in range(60, 120):
        out = f.filter([100.0, 100.0], i / 60)
    assert out[0] == pytest.approx(100.0, abs=0.5)
