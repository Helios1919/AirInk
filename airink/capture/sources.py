"""帧源实现.

所有源都提供 read() → SourceFrame | None（None 表示本帧无新数据）。
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from ..config import AppConfig, resource_path
from ..core.calibration import ScreenRect
from ..core.synthetic import Storyboard


@dataclass
class SourceFrame:
    timestamp: float
    bgr: np.ndarray | None = None
    landmarks: np.ndarray | None = None
    label: str = ""
    pose_hint: str = ""
    handedness: str = "Right"
    score: float = 1.0


class CameraSource:
    kind = "camera"

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self._cap: Any = None
        self._opened = False

    def open(self) -> None:
        try:
            import cv2
        except ImportError as exc:
            raise RuntimeError("未安装 opencv-python，无法使用摄像头") from exc
        cam = self.cfg.camera
        backend = cv2.CAP_DSHOW if hasattr(cv2, "CAP_DSHOW") else 0
        cap = cv2.VideoCapture(int(cam.index), backend)
        if not cap.isOpened():
            cap.release()
            cap = cv2.VideoCapture(int(cam.index))
        if not cap.isOpened():
            raise RuntimeError(
                f"无法打开摄像头 {cam.index}。请检查摄像头权限、是否被其他程序占用，或在设置中换一个摄像头编号。"
            )
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, float(cam.width))
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, float(cam.height))
        cap.set(cv2.CAP_PROP_FPS, float(cam.fps))
        self._cap = cap
        self._opened = True

    def read(self) -> SourceFrame | None:
        import cv2

        if not self._opened or self._cap is None:
            return None
        ok, frame = self._cap.read()
        if not ok or frame is None:
            return None
        if self.cfg.camera.mirror:
            frame = cv2.flip(frame, 1)
        return SourceFrame(timestamp=time.monotonic(), bgr=frame, label="camera")

    def close(self) -> None:
        if self._cap is not None:
            try:
                self._cap.release()
            except Exception:
                pass
        self._opened = False


class SyntheticSource:
    kind = "synthetic"

    def __init__(self, cfg: AppConfig, screen: ScreenRect, scenario: str | None = None) -> None:
        self.cfg = cfg
        self.screen = screen
        self.fps = max(10, int(cfg.camera.fps))
        self.storyboard = Storyboard(
            scenario or cfg.tracking.scenario, screen, cfg.mapping.comfort
        )
        self._start = time.monotonic()
        self._next = self._start

    def set_calibration_target(self, pixel: tuple[float, float] | None) -> None:
        self.storyboard.set_calibration_target(pixel)

    def open(self) -> None:
        self._start = time.monotonic()
        self._next = self._start

    def read(self) -> SourceFrame | None:
        now = time.monotonic()
        if now < self._next:
            time.sleep(min(0.01, self._next - now))
            if time.monotonic() < self._next:
                return None
        t = now - self._start
        self._next += 1.0 / self.fps
        if self._next < now - 0.25:
            self._next = now + 1.0 / self.fps
        sample = self.storyboard.sample(t)
        return SourceFrame(
            timestamp=time.monotonic(),
            landmarks=sample.landmarks,
            label=sample.label,
            pose_hint=sample.gesture,
            handedness="Right",
            score=1.0,
        )

    def close(self) -> None:
        pass


class ReplaySource:
    kind = "replay"

    def __init__(self, cfg: AppConfig) -> None:
        self.cfg = cfg
        self.fps = max(10, int(cfg.camera.fps))
        self.frames: list[dict[str, Any]] = []
        self._start = 0.0
        self._next = 0.0
        self._index = 0
        self.loop = True
        self._load()

    def _load(self) -> None:
        raw = self.cfg.tracking.replay_file
        if not raw:
            raise RuntimeError("回放源未配置 tracking.replay_file")
        path = Path(raw)
        if not path.is_absolute():
            path = resource_path(raw)
        if not path.exists():
            raise RuntimeError(f"找不到回放文件: {path}")
        frames = []
        with path.open("r", encoding="utf-8") as fh:
            for line_no, line in enumerate(fh, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                    landmarks = np.asarray(item["landmarks"], dtype=float)
                    if landmarks.shape[0] < 21:
                        raise ValueError("landmarks 少于 21 点")
                    frames.append(
                        {
                            "t": float(item.get("t", 0.0)),
                            "landmarks": landmarks[:21, :2],
                            "label": str(item.get("label", "")),
                            "pose": str(item.get("pose", "")),
                        }
                    )
                except (ValueError, KeyError, TypeError) as exc:
                    raise RuntimeError(f"回放文件第 {line_no} 行格式错误: {exc}") from exc
        if not frames:
            raise RuntimeError("回放文件为空")
        frames.sort(key=lambda f: f["t"])
        self.frames = frames

    def open(self) -> None:
        self._start = time.monotonic()
        self._next = self._start
        self._index = 0

    def read(self) -> SourceFrame | None:
        now = time.monotonic()
        if now < self._next:
            return None
        if self._index >= len(self.frames):
            if not self.loop:
                return None
            self._index = 0
            self._start = now
            self._next = now
        item = self.frames[self._index]
        self._index += 1
        # 回放节奏：按录制时间戳
        target = self._start + float(item["t"])
        self._next = max(now + 1.0 / self.fps, target)
        return SourceFrame(
            timestamp=now,
            landmarks=item["landmarks"],
            label=item["label"],
            pose_hint=item["pose"],
            score=1.0,
        )

    def close(self) -> None:
        pass
