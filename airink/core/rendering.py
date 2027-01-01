"""预览渲染：关键点骨架叠加 / 合成演示预览."""

from __future__ import annotations

import numpy as np

from .synthetic import HAND_CONNECTIONS


def _cv2():
    import cv2

    return cv2


def _base_canvas(width: int, height: int) -> np.ndarray:
    cv2 = _cv2()
    canvas = np.zeros((height, width, 3), dtype=np.uint8)
    # 深色纵向渐变
    top = np.array([28, 22, 16], dtype=np.float32)
    bottom = np.array([14, 18, 24], dtype=np.float32)
    ramp = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    canvas[:] = (top[None, None, :] * (1 - ramp) + bottom[None, None, :] * ramp).astype(np.uint8)
    # 淡网格
    for x in range(0, width, 40):
        cv2.line(canvas, (x, 0), (x, height), (32, 36, 42), 1)
    for y in range(0, height, 40):
        cv2.line(canvas, (0, y), (width, y), (32, 36, 42), 1)
    return canvas


def draw_skeleton(
    canvas: np.ndarray,
    landmarks: np.ndarray,
    color: tuple[int, int, int] = (245, 160, 70),
    joint_color: tuple[int, int, int] = (255, 255, 255),
    thickness: int = 2,
) -> None:
    """在 BGR 画布上绘制 21 点骨架."""
    cv2 = _cv2()
    height, width = canvas.shape[:2]
    pts = np.asarray(landmarks, dtype=float)
    if pts.ndim != 2 or pts.shape[0] < 21:
        return
    xy = pts[:, :2].copy()
    xy[:, 0] *= width
    xy[:, 1] *= height
    # 连线在画面外时仍画，但裁剪到合理范围
    for a, b in HAND_CONNECTIONS:
        p1 = (int(xy[a, 0]), int(xy[a, 1]))
        p2 = (int(xy[b, 0]), int(xy[b, 1]))
        cv2.line(canvas, p1, p2, color, thickness, cv2.LINE_AA)
        cv2.circle(canvas, p1, max(2, thickness + 1), joint_color, -1, cv2.LINE_AA)
    # 食指尖 / 拇指尖高亮
    for idx, col in ((8, (90, 220, 255)), (4, (120, 255, 180))):
        center = (int(xy[idx, 0]), int(xy[idx, 1]))
        cv2.circle(canvas, center, 7, col, 2, cv2.LINE_AA)
    cv2.circle(canvas, (int(xy[8, 0]), int(xy[8, 1])), 3, joint_color, -1, cv2.LINE_AA)


def render_synthetic_preview(
    landmarks: np.ndarray | None,
    width: int = 640,
    height: int = 360,
    tag: str = "SYNTHETIC DEMO",
    show_skeleton: bool = True,
    pose: str = "",
) -> np.ndarray:
    cv2 = _cv2()
    canvas = _base_canvas(width, height)
    cv2.putText(
        canvas,
        tag,
        (18, 28),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (120, 140, 160),
        1,
        cv2.LINE_AA,
    )
    if landmarks is not None and show_skeleton:
        draw_skeleton(canvas, landmarks)
    if pose:
        cv2.putText(
            canvas,
            pose.upper().replace("_", " "),
            (18, height - 18),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (200, 220, 235),
            1,
            cv2.LINE_AA,
        )
    return canvas


def prepare_camera_preview(
    frame: np.ndarray,
    landmarks: np.ndarray | None,
    width: int = 640,
    height: int = 360,
    show_skeleton: bool = True,
) -> np.ndarray:
    """裁剪/缩放摄像头画面并可叠加骨架."""
    cv2 = _cv2()
    h, w = frame.shape[:2]
    scale = min(width / max(w, 1), height / max(h, 1))
    new_w, new_h = int(w * scale), int(h * scale)
    resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((height, width, 3), dtype=np.uint8)
    x0 = (width - new_w) // 2
    y0 = (height - new_h) // 2
    canvas[y0 : y0 + new_h, x0 : x0 + new_w] = resized
    if landmarks is not None and show_skeleton:
        adjusted = np.asarray(landmarks, dtype=float).copy()
        adjusted[:, 0] = (x0 + adjusted[:, 0] * new_w) / max(width, 1)
        adjusted[:, 1] = (y0 + adjusted[:, 1] * new_h) / max(height, 1)
        draw_skeleton(canvas, adjusted, color=(90, 200, 255))
    return canvas
