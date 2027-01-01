"""MediaPipe 21 点手部关键点的归一化特征与姿态判定.

坐标使用 MediaPipe 输出（图像归一化 x∈[0,1]、y∈[0,1]，y 向下）。
所有距离以“腕到中指根（0→9）的距离”做手掌尺度归一化。
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..config import GestureConfig

WRIST = 0
THUMB = (1, 2, 3, 4)
INDEX = (5, 6, 7, 8)
MIDDLE = (9, 10, 11, 12)
RING = (13, 14, 15, 16)
PINKY = (17, 18, 19, 20)
FINGERS = {
    "thumb": THUMB,
    "index": INDEX,
    "middle": MIDDLE,
    "ring": RING,
    "pinky": PINKY,
}
THUMB_TIP = 4
INDEX_TIP = 8
MIDDLE_TIP = 12


def joint_angle(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> float:
    """b 点处的夹角（度），0~180."""
    v1 = a - b
    v2 = c - b
    n1 = float(np.linalg.norm(v1))
    n2 = float(np.linalg.norm(v2))
    if n1 < 1e-9 or n2 < 1e-9:
        return 0.0
    cos = float(np.dot(v1, v2) / (n1 * n2))
    return math.degrees(math.acos(max(-1.0, min(1.0, cos))))


@dataclass(frozen=True)
class HandFeatures:
    points: np.ndarray  # (21, 2) 图像归一化坐标
    palm_len: float
    pinch_ratio: float
    spread: float  # 食指尖-中指尖距离（手掌归一化）
    angles: dict[str, float]
    extended: dict[str, bool]
    pinch: bool
    point: bool
    v_sign: bool
    two_finger: bool
    open_palm: bool
    fist: bool
    index_tip: np.ndarray
    index_angle: float
    pose: str

    def pressure(self, cfg: GestureConfig) -> float:
        """捏合开度 → 笔压：捏得越紧压力越大."""
        span = max(cfg.pressure_open - cfg.pressure_close, 1e-6)
        closeness = (cfg.pressure_open - self.pinch_ratio) / span
        closeness = max(0.0, min(1.0, closeness))
        return cfg.pressure_min + (cfg.pressure_max - cfg.pressure_min) * closeness


def extract_features(landmarks: np.ndarray | list, cfg: GestureConfig) -> HandFeatures:
    pts = np.asarray(landmarks, dtype=float)
    if pts.ndim != 2 or pts.shape[0] < 21 or pts.shape[1] < 2:
        raise ValueError("landmarks 需要是 (21, 2) 或 (21, 3) 数组")
    points = pts[:21, :2].copy()
    palm_len = float(np.linalg.norm(points[MIDDLE[0]] - points[WRIST]))
    palm_len = max(palm_len, 1e-6)

    angles: dict[str, float] = {}
    extended: dict[str, bool] = {}
    for name, (mcp, pip, dip, tip) in FINGERS.items():
        if name == "thumb":
            ang = joint_angle(points[2], points[3], points[4])
            ref_joint = 3
        else:
            ang = joint_angle(points[mcp], points[pip], points[tip])
            ref_joint = pip
        angles[name] = ang
        # 夹角接近 180° 或指尖明显比参考关节更远离手腕，任一满足即视为伸直
        tip_dist = float(np.linalg.norm(points[tip] - points[WRIST]))
        ref_dist = float(np.linalg.norm(points[ref_joint] - points[WRIST]))
        extended[name] = ang >= cfg.extend_angle or tip_dist > ref_dist * cfg.extend_tip_ratio

    pinch_ratio = float(np.linalg.norm(points[THUMB_TIP] - points[INDEX_TIP]) / palm_len)
    spread = float(np.linalg.norm(points[MIDDLE_TIP] - points[INDEX_TIP]) / palm_len)
    index_angle = angles["index"]
    pinch = pinch_ratio < cfg.pinch_enter and index_angle >= cfg.pinch_min_index_angle
    point = extended["index"] and not any(extended[n] for n in ("middle", "ring", "pinky"))
    v_sign = (
        extended["index"]
        and extended["middle"]
        and not extended["ring"]
        and not extended["pinky"]
        and spread >= cfg.v_min_spread
    )
    two_finger = (
        extended["index"]
        and extended["middle"]
        and not extended["ring"]
        and not extended["pinky"]
        and spread <= cfg.two_finger_max_spread
    )
    extended_count = sum(1 for v in extended.values() if v)
    open_palm = extended_count >= cfg.palm_min_extended
    fist = extended_count <= cfg.fist_max_extended

    if open_palm:
        pose = "open_palm"
    elif v_sign:
        pose = "v_sign"
    elif two_finger:
        pose = "two_finger"
    elif pinch:
        pose = "pinch"
    elif point:
        pose = "point"
    elif fist:
        pose = "fist"
    else:
        pose = "unknown"

    return HandFeatures(
        points=points,
        palm_len=palm_len,
        pinch_ratio=pinch_ratio,
        spread=spread,
        angles=angles,
        extended=extended,
        pinch=pinch,
        point=point,
        v_sign=v_sign,
        two_finger=two_finger,
        open_palm=open_palm,
        fist=fist,
        index_tip=points[INDEX_TIP].copy(),
        index_angle=index_angle,
        pose=pose,
    )


POSE_LABELS_ZH = {
    "open_palm": "张开手掌",
    "fist": "握拳",
    "v_sign": "V 字",
    "two_finger": "双指并拢",
    "pinch": "捏合",
    "point": "食指点指",
    "unknown": "未识别",
}
