"""MediaPipe HandLandmarker 封装（VIDEO 模式，本地模型）."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..config import TrackingConfig, resource_path


@dataclass
class HandObservation:
    landmarks: np.ndarray  # (21, 3) 图像归一化坐标
    handedness: str = "Right"
    score: float = 1.0


def resolve_model_path(model_path: str) -> Path:
    path = Path(model_path)
    if path.is_absolute():
        return path
    return resource_path(model_path)


class HandTracker:
    """延迟导入 MediaPipe（未安装时给出清晰错误）."""

    def __init__(self, cfg: TrackingConfig, model_path: str | Path | None = None) -> None:
        self.cfg = cfg
        self.model_path = Path(model_path) if model_path is not None else resolve_model_path(cfg.model_path)
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"找不到手部模型文件: {self.model_path}\n"
                "请运行 python scripts/download_model.py，或从 MediaPipe 官方模型库下载后放到 models/。"
            )
        try:
            import mediapipe as mp
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python import vision
        except ImportError as exc:
            raise ImportError(
                "未安装 mediapipe。请执行 pip install -r requirements.txt（需要 Python 3.10~3.12）。"
            ) from exc
        self._mp = mp
        self._vision = vision
        base_options = mp_python.BaseOptions(model_asset_path=str(self.model_path))
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_hands=int(cfg.max_hands),
            min_hand_detection_confidence=float(cfg.min_hand_detection_confidence),
            min_hand_presence_confidence=float(cfg.min_hand_presence_confidence),
            min_tracking_confidence=float(cfg.min_tracking_confidence),
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._last_ts_ms = -1

    def detect(self, bgr: np.ndarray, timestamp_s: float) -> HandObservation | None:
        import cv2

        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        mp_image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        ts_ms = int(float(timestamp_s) * 1000.0)
        if ts_ms <= self._last_ts_ms:
            ts_ms = self._last_ts_ms + 1
        self._last_ts_ms = ts_ms
        result = self._landmarker.detect_for_video(mp_image, ts_ms)
        if not result.hand_landmarks:
            return None
        first = result.hand_landmarks[0]
        landmarks = np.array([[lm.x, lm.y, lm.z] for lm in first], dtype=float)
        handedness = "Right"
        score = 1.0
        try:
            if result.handedness and result.handedness[0]:
                handedness = str(result.handedness[0][0].category_name)
                score = float(result.handedness[0][0].score)
        except (AttributeError, IndexError, TypeError):
            pass
        return HandObservation(landmarks=landmarks, handedness=handedness, score=score)

    def close(self) -> None:
        try:
            self._landmarker.close()
        except Exception:
            pass
