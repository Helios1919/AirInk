from __future__ import annotations

import numpy as np
import pytest

from airink.core.calibration import (
    Calibration,
    CalibrationCollector,
    CursorMapper,
    ScreenRect,
    apply_homography,
    calibration_targets,
    compute_homography,
    default_map,
    inverse_default_map,
)


def test_default_map_and_inverse_roundtrip():
    screen = ScreenRect(0, 0, 1920, 1080)
    for n in ((0.5, 0.5), (0.2, 0.8), (0.9, 0.1)):
        p = default_map(n, screen, 0.8)
        back = inverse_default_map(p, screen, 0.8)
        assert back[0] == pytest.approx(n[0], abs=1e-6)
        assert back[1] == pytest.approx(n[1], abs=1e-6)
    assert default_map((0.0, 0.0), screen, 0.8) == (screen.left, screen.top)
    assert default_map((1.0, 1.0), screen, 0.8) == (screen.right - 1, screen.bottom - 1)


def test_homography_recovers_perspective_transform():
    src = np.array([[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9], [0.5, 0.5], [0.3, 0.7]])
    scale = np.array([[400.0, 50.0, 30.0], [20.0, 450.0, 15.0], [0.1, 0.05, 1.0]])
    dst = np.array([apply_homography(scale, p) for p in src])
    h = compute_homography(src[:4], dst[:4])
    for p, expected in zip(src, dst):
        got = apply_homography(h, p)
        assert got[0] == pytest.approx(expected[0], abs=1e-4)
        assert got[1] == pytest.approx(expected[1], abs=1e-4)


def test_calibration_fit_center_error_near_zero_for_consistent_samples():
    screen = ScreenRect(0, 0, 1920, 1080)
    targets = calibration_targets(screen)
    samples = []
    for tx, ty in targets:
        n = inverse_default_map((tx, ty), screen, 0.8)
        samples.append((n, (tx, ty)))
    cal = Calibration.fit(samples, screen)
    assert cal.error_px < 1e-3
    assert cal.center_error_px < 1e-3
    for n, target in samples:
        got = cal.map(n)
        assert got[0] == pytest.approx(target[0], abs=1.5)
        assert got[1] == pytest.approx(target[1], abs=1.5)
    d = cal.to_dict()
    restored = Calibration.from_dict(d)
    assert restored.map(samples[0][0]) == pytest.approx(cal.map(samples[0][0]))
    assert restored.validate()


def test_collector_requires_hold_and_five_points():
    screen = ScreenRect(0, 0, 1920, 1080)
    collector = CalibrationCollector(screen, hold_s=0.5, radius_px=100.0, stability_norm=0.02)
    t = 0.0
    for i in range(5):
        target = collector.current_target
        raw = inverse_default_map(target, screen, 0.8)
        mapped = default_map(raw, screen, 0.8)
        # 仅在圆内保持才会采集
        assert collector.update(mapped, raw, t) is False
        t += 0.25
        assert collector.update(mapped, raw, t) is False
        t += 0.30
        assert collector.update(mapped, raw, t) is True
        t += 0.10
    assert collector.done
    cal = collector.result()
    assert cal.error_px < 1.0
    assert cal.center_error_px < 1.0


def test_collector_resets_when_moving_or_outside():
    screen = ScreenRect(0, 0, 1920, 1080)
    collector = CalibrationCollector(screen, hold_s=0.5, radius_px=80.0)
    target = collector.current_target
    raw = inverse_default_map(target, screen, 0.8)
    mapped = default_map(raw, screen, 0.8)
    assert collector.update(mapped, raw, 0.0) is False
    assert collector.update((0, 0), raw, 0.2) is False
    assert collector.progress == 0.0
    assert collector.update(mapped, raw, 0.5) is False
    # 抖动超过稳定阈值重新计时
    assert collector.update(mapped, (raw[0] + 0.1, raw[1]), 0.7) is False
    assert collector.update(mapped, (raw[0] + 0.1, raw[1]), 0.9) is False
    assert collector.update(mapped, (raw[0] + 0.1, raw[1]), 1.21) is True


def test_cursor_mapper_uses_calibration():
    screen = ScreenRect(0, 0, 1000, 500)
    cal = Calibration(
        homography=np.array([[1000, 0, 0], [0, 500, 0], [0, 0, 1.0]]),
        screen=screen,
    )
    mapper = CursorMapper(screen, 0.8, cal)
    assert mapper.map((0.2, 0.3)) == pytest.approx((200.0, 150.0))
    mapper2 = CursorMapper(screen, 0.8, None)
    assert mapper2.map((0.5, 0.5)) == pytest.approx((499.5, 249.5))


def test_homography_needs_four_points():
    with pytest.raises(ValueError):
        compute_homography([[0, 0], [1, 0], [0, 1]], [[0, 0], [1, 0], [0, 1]])
