from __future__ import annotations

import numpy as np
import pytest

from airink.config import GestureConfig
from airink.core.synthetic import local_pose, make_landmarks
from airink.vision.features import POSE_LABELS_ZH, extract_features, joint_angle


@pytest.mark.parametrize(
    "pose",
    ["point", "pinch", "v_sign", "two_finger", "open_palm", "fist"],
)
def test_synthetic_poses_are_classified(pose):
    cfg = GestureConfig()
    f = extract_features(make_landmarks(pose, (0.5, 0.5)), cfg)
    assert f.pose == pose, (pose, f.pose, f.angles)
    assert f.angles["index"] >= 0
    assert f.palm_len > 0
    assert f.points.shape == (21, 2)
    assert f.index_tip.shape == (2,)


def test_pinch_requires_index_not_fully_folded():
    cfg = GestureConfig()
    fist = extract_features(make_landmarks("fist"), cfg)
    assert fist.pinch is False
    assert fist.pinch_ratio > cfg.pinch_enter


def test_pressure_rises_when_fingers_close():
    cfg = GestureConfig()
    close = extract_features(make_landmarks("pinch", pinch_ratio=0.08), cfg)
    open_ = extract_features(make_landmarks("pinch", pinch_ratio=0.28), cfg)
    assert close.pressure(cfg) > open_.pressure(cfg)
    assert cfg.pressure_min <= open_.pressure(cfg) <= cfg.pressure_max


def test_gesture_survives_small_landmark_noise():
    cfg = GestureConfig()
    rng = np.random.default_rng(7)
    for pose in ("point", "pinch", "v_sign", "two_finger", "open_palm", "fist"):
        base = make_landmarks(pose)
        for _ in range(5):
            noisy = base + rng.normal(0, 0.0015, base.shape)
            noisy[:, 2] = 0
            assert extract_features(noisy, cfg).pose == pose


def test_joint_angle_bounds_and_invalid_input():
    a, b, c = np.array([0.0, 0.0]), np.array([0.0, 1.0]), np.array([0.0, 2.0])
    assert joint_angle(a, b, c) == pytest.approx(180.0, abs=1e-6)
    a2 = np.array([1.0, 1.0])
    assert joint_angle(a2, b, c) == pytest.approx(90.0, abs=1e-6)
    with pytest.raises(ValueError):
        extract_features(np.zeros((10, 2)), GestureConfig())


def test_pose_labels_cover_all_poses():
    for pose in ("point", "pinch", "v_sign", "two_finger", "open_palm", "fist", "unknown"):
        assert pose in POSE_LABELS_ZH
    assert local_pose("unknown").shape == (21, 2)
