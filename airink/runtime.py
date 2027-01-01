"""运行时：采集/推理/映射/状态机/注入的装配与线程循环."""

from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np
from PySide6.QtCore import QObject, Signal

from .actions.backends import NullBackend, RecordingBackend, WindowsInputBackend
from .actions.executor import InputExecutor
from .capture.sources import CameraSource, ReplaySource, SourceFrame, SyntheticSource
from .config import AppConfig, match_profile
from .core.calibration import Calibration, CursorMapper, ScreenRect
from .core.events import EventKind, PointerEvent
from .core.rendering import (
    prepare_camera_preview,
    render_synthetic_preview,
)
from .core.smoother import Smoother
from .system.foreground import get_foreground_pid, get_foreground_process
from .system.screen import resolve_mapping_rect, virtual_screen
from .vision.features import HandFeatures, extract_features
from .vision.gesture_fsm import DRAW, FSMStatus, GestureFSM
from .vision.tracker import HandTracker

logger = logging.getLogger("airink.runtime")

EXTERNAL = "external"
BLOCKED = "blocked"
CANVAS = "canvas"


@dataclass
class FramePacket:
    seq: int = 0
    timestamp: float = 0.0
    preview: np.ndarray | None = None
    landmarks: np.ndarray | None = None
    features: HandFeatures | None = None
    status: FSMStatus = field(default_factory=FSMStatus)
    events: list[PointerEvent] = field(default_factory=list)
    cursor: tuple[float, float] = (0.0, 0.0)
    fps: float = 0.0
    infer_ms: float = 0.0
    latency_ms: float = 0.0
    ui_mode: str = EXTERNAL
    source_kind: str = ""
    source_label: str = ""
    mode: str = "mouse"
    calibration_active: bool = False
    dropped: int = 0


def _make_backend() -> Any:
    import sys

    if not sys.platform.startswith("win"):
        return NullBackend()
    try:
        return WindowsInputBackend()
    except Exception as exc:  # pragma: no cover - 仅 Windows
        logger.error("Windows 输入后端初始化失败: %s", exc)
        return NullBackend()


class Runtime(QObject):
    frame_ready = Signal(object)
    event_logged = Signal(str)
    canvas_event = Signal(object)
    error = Signal(str)
    mode_changed = Signal(str)
    profile_changed = Signal(str)
    state_changed = Signal(str)

    def __init__(
        self,
        cfg: AppConfig,
        config_path: str | Path | None = None,
        backend: Any | None = None,
        tracker_factory: Callable[..., HandTracker] | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.config_path = Path(config_path) if config_path is not None else None
        self._backend = backend if backend is not None else _make_backend()
        self._tracker_factory = tracker_factory or HandTracker
        self._lock = threading.RLock()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._running = False
        self._ui_mode = EXTERNAL
        self._ui_hwnds: set[int] = set()
        self._canvas_input = False
        self._demo_target: tuple[float, float] | None = None
        self._source_error = ""

        self.source: Any = None
        self.tracker: Any = None

        self.screen: ScreenRect = ScreenRect()
        self.virtual_screen: ScreenRect = ScreenRect()
        self.calibration: Calibration | None = None
        self.mapper: CursorMapper | None = None
        self.smoother: Smoother | None = None
        self.fsm: GestureFSM | None = None
        self.executor: InputExecutor = InputExecutor(self._backend)

        self._seq = 0
        self._last_frame_t: float | None = None
        self._fps_ema = 0.0
        self._infer_ema = 0.0
        self._last_process_wall = 0.0
        self._dropped = 0
        self._prev_state = "INIT"
        self._last_profile_check = 0.0
        self._last_foreground = ""
        self._last_wheel_log = 0.0
        self._last_wheel_units = 0.0
        self._last_packets: list[PointerEvent] = []
        self._latest_packet: FramePacket | None = None
        self._latest_tip_raw: np.ndarray | None = None
        self._latest_mapped: tuple[float, float] | None = None
        self._latest_canvas_events: list[PointerEvent] = []
        self._source_label = ""
        self.counters: dict[str, int] = {
            "clicks": 0,
            "double_clicks": 0,
            "right_clicks": 0,
            "drag_starts": 0,
            "wheel_units": 0,
            "pen_strokes": 0,
            "pauses": 0,
            "mode_switches": 0,
            "lost_events": 0,
            "profiles_switched": 0,
        }
        self._rebuild_engine()

    # ------------------------------------------------------------------ 生命周期
    def _rebuild_engine(self) -> None:
        with self._lock:
            self.screen = resolve_mapping_rect(self.cfg.mapping.monitor)
            self.virtual_screen = virtual_screen()
            calibration = None
            if self.cfg.mapping.calibration:
                try:
                    calibration = Calibration.from_dict(self.cfg.mapping.calibration)
                    if not calibration.validate():
                        calibration = None
                except Exception as exc:
                    logger.warning("校准数据无效，已忽略: %s", exc)
            self.calibration = calibration
            self.mapper = CursorMapper(self.screen, self.cfg.mapping.comfort, calibration)
            me = self.cfg.mapping.one_euro
            self.smoother = Smoother(
                mode=self.cfg.mapping.smoothing,
                min_cutoff=me.min_cutoff,
                beta=me.beta,
                d_cutoff=me.d_cutoff,
                ema_alpha=self.cfg.mapping.ema_alpha,
            )
            self.fsm = GestureFSM(
                self.cfg.gestures,
                mode=self.cfg.mode,
                start_paused=self.cfg.security.start_paused,
            )
            self._ui_mode = EXTERNAL
            self._prev_state = "INIT"

    def _open_source(self) -> None:
        self._close_source()
        cfg = self.cfg
        kind = cfg.tracking.source
        if kind == "camera":
            source = CameraSource(cfg)
            source.open()
            self.source = source
            self.tracker = self._tracker_factory(cfg.tracking)
            self._source_label = "摄像头"
        elif kind == "replay":
            source = ReplaySource(cfg)
            source.open()
            self.source = source
            self._source_label = "关键点回放"
        else:
            scenario = cfg.tracking.scenario
            source = SyntheticSource(cfg, self.screen, scenario)
            source.open()
            self.source = source
            self._source_label = "合成演示" + (" · 校准" if scenario == "calibration" else "")
        if self._demo_target is not None and hasattr(self.source, "set_calibration_target"):
            self.source.set_calibration_target(self._demo_target)

    def _close_source(self) -> None:
        if self.tracker is not None:
            try:
                self.tracker.close()
            except Exception:
                pass
            self.tracker = None
        if self.source is not None:
            try:
                self.source.close()
            except Exception:
                pass
            self.source = None

    def start(self) -> bool:
        with self._lock:
            if self._running:
                return True
            try:
                self._open_source()
            except Exception as exc:
                self._source_error = str(exc)
                logger.error("输入源启动失败: %s", exc)
                self.error.emit(str(exc))
                self._close_source()
                return False
            self._stop.clear()
            self._running = True
            self._last_frame_t = None
            self._fps_ema = 0.0
            self._last_process_wall = 0.0
            self._thread = threading.Thread(
                target=self._loop, name="airink-pipeline", daemon=True
            )
            self._thread.start()
            return True

    def stop(self) -> None:
        thread = self._thread
        with self._lock:
            self._running = False
            self._stop.set()
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2.5)
        with self._lock:
            try:
                self.executor.release_all()
            except Exception:
                pass
            self._close_source()
            self._thread = None

    def shutdown(self) -> None:
        self.stop()

    def restart(self) -> bool:
        self.stop()
        with self._lock:
            self._rebuild_engine()
        return self.start()

    def reload_config(self, cfg: AppConfig) -> bool:
        """应用新的配置并重启管线（会回到安全暂停状态）."""
        was_running = self._running
        self.stop()
        with self._lock:
            self.cfg = cfg
            self._rebuild_engine()
        ok = True
        if was_running or True:
            ok = self.start()
        self.state_changed.emit("config")
        return ok

    # ------------------------------------------------------------------ UI 集成
    def set_ui_windows(self, hwnds: list[int] | set[int]) -> None:
        self._ui_hwnds = {int(h) for h in hwnds if h}

    def set_canvas_input(self, enabled: bool) -> None:
        self._canvas_input = bool(enabled)

    def set_demo_target(self, pixel: tuple[float, float] | None) -> None:
        self._demo_target = pixel
        source = self.source
        if source is not None and hasattr(source, "set_calibration_target"):
            try:
                source.set_calibration_target(pixel)
            except Exception:
                pass

    def set_calibration(self, calibration: Calibration | None) -> None:
        with self._lock:
            self.calibration = calibration
            if self.mapper is not None:
                self.mapper.calibration = calibration
            if self.smoother is not None:
                self.smoother.reset()
            self.cfg.mapping.calibration = calibration.to_dict() if calibration else None
            if self.fsm is not None:
                self.fsm.reset_gestures(time.monotonic())

    def set_thresholds(self, gestures: Any) -> None:
        with self._lock:
            self.cfg.gestures = gestures
            if self.fsm is not None:
                self.fsm.cfg = gestures

    def set_mode(self, mode: str, source: str = "user") -> None:
        if mode not in ("mouse", "draw"):
            return
        now = time.monotonic()
        changed = False
        with self._lock:
            if self.fsm is None:
                return
            if self.fsm.mode != mode:
                events = self.fsm.set_mode(mode, now)
                self.cfg.mode = mode
                for event in events:
                    if event.kind in (
                        EventKind.LEFT_DOWN,
                        EventKind.LEFT_UP,
                        EventKind.PEN_DOWN,
                        EventKind.PEN_UP,
                    ):
                        self.executor.apply(event)
                self.executor.release_all()
                changed = True
                self.counters["mode_switches"] += 1
        if changed:
            label = "鼠标模式" if mode == "mouse" else "绘画模式"
            self._emit_log(f"切换到{label}（{source}）")
            self.mode_changed.emit(mode)
            self.state_changed.emit("mode")

    def request_pause(self, reason: str = "user") -> None:
        now = time.monotonic()
        with self._lock:
            if self.fsm is None or self.fsm.paused:
                return
            events = self.fsm.pause(now, reason)
            self.executor.apply_many(events)
            self.executor.release_all()
            self.counters["pauses"] += 1
        labels = {
            "emergency": "急停",
            "open_palm": "张开手掌暂停",
            "user": "手动暂停",
            "hotkey": "热键暂停",
        }
        self._emit_log(f"已暂停：{labels.get(reason, reason)}（按 Ctrl+Alt+P / 托盘可恢复）")
        self.state_changed.emit("paused")

    def request_resume(self) -> None:
        now = time.monotonic()
        with self._lock:
            if self.fsm is None or not self.fsm.paused:
                return
            self.fsm.resume(now)
        self._emit_log("已启用输入")
        self.state_changed.emit("resumed")

    def toggle_pause(self) -> None:
        if self.fsm is not None and self.fsm.paused:
            self.request_resume()
        else:
            self.request_pause("hotkey")

    def _emit_log(self, message: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        line = f"[{stamp}] {message}"
        logger.info(message)
        self.event_logged.emit(line)

    # ------------------------------------------------------------------ 主循环
    def _loop(self) -> None:
        logger.info("管线线程启动")
        while not self._stop.is_set():
            source = self.source
            if source is None:
                time.sleep(0.05)
                continue
            try:
                frame = source.read()
            except Exception as exc:
                logger.exception("读取帧失败")
                self.error.emit(f"读取帧失败: {exc}")
                time.sleep(0.2)
                continue
            if frame is None:
                if getattr(source, "kind", "") == "camera":
                    # 摄像头读帧失败：按手部丢失处理
                    now = time.monotonic()
                    if now - self._last_process_wall >= 0.05:
                        self._dropped += 1
                        self._process(None, None, now)
                else:
                    time.sleep(0.004)
                continue
            try:
                self._process(frame, None, frame.timestamp)
            except Exception as exc:  # 保证线程不因单帧异常退出
                logger.exception("处理帧失败")
                self.error.emit(f"处理帧失败: {exc}")
                time.sleep(0.02)
        logger.info("管线线程退出")

    def _process(self, frame: SourceFrame | None, _unused: Any, now: float) -> None:
        cfg = self.cfg
        t = frame.timestamp if frame is not None else now
        infer_ms = 0.0
        lands: np.ndarray | None = None
        bgr: np.ndarray | None = None
        label = ""
        pose_hint = ""
        handedness = "Right"
        kind = getattr(self.source, "kind", "")
        if frame is not None:
            bgr = frame.bgr
            lands = frame.landmarks
            label = frame.label
            pose_hint = frame.pose_hint
            handedness = frame.handedness
            if kind == "camera" and lands is None and self.tracker is not None and bgr is not None:
                t0 = time.perf_counter()
                try:
                    obs = self.tracker.detect(bgr, t)
                except Exception as exc:
                    logger.exception("MediaPipe 推理失败")
                    self.error.emit(f"MediaPipe 推理失败: {exc}")
                    obs = None
                infer_ms = (time.perf_counter() - t0) * 1000.0
                if obs is not None:
                    lands = obs.landmarks
                    handedness = obs.handedness

        features: HandFeatures | None = None
        if lands is not None:
            try:
                features = extract_features(lands, cfg.gestures)
            except Exception as exc:
                logger.warning("特征提取失败: %s", exc)
                features = None

        log_items: list[str] = []
        new_state_changes: list[str] = []
        canvas_events: list[PointerEvent] = []
        preview: np.ndarray | None = None
        status = FSMStatus()
        events: list[PointerEvent] = []
        raw_tip: np.ndarray | None = features.index_tip if features is not None else None

        with self._lock:
            fsm = self.fsm
            mapper = self.mapper
            smoother = self.smoother
            assert fsm is not None and mapper is not None and smoother is not None
            self._update_ui_mode_locked(t)
            pos: tuple[float, float] | None = None
            if features is not None:
                mapped = mapper.map(features.index_tip)
                smoothed = smoother.filter(np.asarray(mapped, dtype=float), t)
                pos = (float(smoothed[0]), float(smoothed[1]))
                self._latest_mapped = pos
            else:
                smoother.reset()
                self._latest_mapped = None

            events, status = fsm.update(features, pos, t)
            injection_ok = (
                self._ui_mode == EXTERNAL
                and not fsm.paused
                and not fsm.suspended
            )
            if injection_ok:
                self.executor.apply_many(events)
            elif self._ui_mode == CANVAS:
                canvas_events = list(events)

            # 前景应用 profile（低频）
            if cfg.auto_profile and self._ui_mode == EXTERNAL:
                self._maybe_switch_profile_locked(t, log_items, new_state_changes)

            if features is not None:
                self._latest_tip_raw = features.index_tip.copy()
            else:
                self._latest_tip_raw = None

            # 事件计数与日志
            self._account_events_locked(events, status, log_items)
            if self._prev_state != status.state:
                if status.state == "SCROLL" and self._prev_state != "SCROLL":
                    log_items.append("开始双指滚动")
                if self._prev_state == "SCROLL" and status.state != "SCROLL":
                    log_items.append("结束双指滚动")
                if status.state == "LOST" and self._prev_state != "LOST":
                    self.counters["lost_events"] += 1
                    log_items.append("手部丢失，已抬起按键并冻结光标")
                if self._prev_state == "LOST" and status.state != "LOST":
                    log_items.append("手部恢复")
                self._prev_state = status.state

            # 预览
            if cfg.ui.show_skeleton is not None:
                if kind == "camera":
                    if bgr is not None and cfg.camera.preview:
                        preview = prepare_camera_preview(
                            bgr,
                            lands,
                            640,
                            360,
                            show_skeleton=cfg.ui.show_skeleton,
                        )
                elif lands is not None:
                    tag = "SYNTHETIC DEMO" if kind == "synthetic" else "REPLAY DATA"
                    preview = render_synthetic_preview(
                        lands,
                        640,
                        360,
                        tag=tag,
                        show_skeleton=cfg.ui.show_skeleton,
                        pose=pose_hint or (features.pose if features else ""),
                    )

            fps = 0.0
            if self._last_frame_t is not None:
                dt = max(t - self._last_frame_t, 1e-3)
                inst = 1.0 / dt
                self._fps_ema = inst if self._fps_ema <= 0 else 0.9 * self._fps_ema + 0.1 * inst
            else:
                self._fps_ema = 0.0
            self._last_frame_t = t
            self._infer_ema = (
                infer_ms if self._infer_ema <= 0 else 0.9 * self._infer_ema + 0.1 * infer_ms
            )
            self._last_process_wall = time.monotonic()
            self._seq += 1
            self._latest_packet = FramePacket(
                seq=self._seq,
                timestamp=t,
                preview=preview,
                landmarks=lands,
                features=features,
                status=status,
                events=events,
                cursor=status.cursor,
                fps=self._fps_ema,
                infer_ms=self._infer_ema,
                latency_ms=(time.monotonic() - t) * 1000.0,
                ui_mode=self._ui_mode,
                source_kind=kind,
                source_label=self._source_label,
                mode=fsm.mode,
                calibration_active=self.calibration is not None,
                dropped=self._dropped,
            )
            if self._ui_mode == CANVAS:
                self._latest_canvas_events = canvas_events

        for line in log_items:
            self._emit_log(line)
        for item in new_state_changes:
            self.state_changed.emit(item)
        if canvas_events:
            self.canvas_event.emit(canvas_events)
        if self._latest_packet is not None:
            self.frame_ready.emit(self._latest_packet)

    def _account_events_locked(
        self, events: list[PointerEvent], status: FSMStatus, log_items: list[str]
    ) -> None:
        for event in events:
            if event.kind == EventKind.CLICK:
                self.counters["clicks"] += 1
                if event.meta.get("double"):
                    self.counters["double_clicks"] += 1
                    log_items.append(f"双击 ({event.x:.0f}, {event.y:.0f})")
                else:
                    log_items.append(f"左键单击 ({event.x:.0f}, {event.y:.0f})")
            elif event.kind == EventKind.RIGHT_CLICK:
                self.counters["right_clicks"] += 1
                log_items.append(f"右键单击 ({event.x:.0f}, {event.y:.0f})")
            elif event.kind == EventKind.LEFT_DOWN:
                self.counters["drag_starts"] += 1
                log_items.append("开始拖拽")
            elif event.kind == EventKind.LEFT_UP:
                log_items.append("结束拖拽")
            elif event.kind == EventKind.PEN_DOWN:
                self.counters["pen_strokes"] += 1
                log_items.append(f"落笔（笔压 {event.value:.0%}）")
            elif event.kind == EventKind.PEN_UP:
                log_items.append("抬笔")
            elif event.kind == EventKind.WHEEL:
                self.counters["wheel_units"] += int(round(event.value))
            elif event.kind == EventKind.PAUSE:
                self.counters["pauses"] += 1
                reason = event.meta.get("reason", "")
                if reason == "open_palm":
                    log_items.append("张开手掌：已暂停并抬起按键")
            elif event.kind == EventKind.MODE:
                pass

    def _update_ui_mode_locked(self, now: float) -> None:
        """决定外部注入 / 本窗口聚焦暂停 / 画板直通模式."""
        cfg = self.cfg
        desired = EXTERNAL
        if cfg.security.pause_on_own_window:
            pid = get_foreground_pid()
            if pid and pid == os.getpid():
                if self._canvas_input and self.fsm is not None and self.fsm.mode == DRAW:
                    desired = CANVAS
                else:
                    desired = BLOCKED
        if desired == self._ui_mode:
            return
        fsm = self.fsm
        assert fsm is not None
        if desired == BLOCKED:
            if not fsm.suspended:
                fsm.suspend(now)
                self.executor.release_all()
                if not fsm.paused:
                    self._emit_log("本应用窗口聚焦：系统输入注入已暂停")
        elif desired == CANVAS:
            if fsm.suspended:
                fsm.unsuspend(now)
            else:
                fsm.reset_gestures(now)
            self.executor.release_all()
            self._emit_log("画板聚焦：事件直接送入画板，不注入系统")
        elif desired == EXTERNAL:
            if fsm.suspended:
                fsm.unsuspend(now)
                if not fsm.paused:
                    self._emit_log("离开本应用窗口：系统输入恢复")
            else:
                fsm.reset_gestures(now)
                self.executor.release_all()
        self._ui_mode = desired

    def _maybe_switch_profile_locked(
        self, now: float, log_items: list[str], state_changes: list[str]
    ) -> None:
        if now - self._last_profile_check < 0.6:
            return
        self._last_profile_check = now
        hwnd, pid, proc, title = get_foreground_process()
        if not proc:
            return
        match = match_profile(self.cfg, proc, title)
        if match is None:
            return
        name, prof = match
        if self.fsm is None or self.fsm.mode == prof.mode:
            return
        self.fsm.set_mode(prof.mode, now)
        self.cfg.mode = prof.mode
        self.executor.release_all()
        self.counters["profiles_switched"] += 1
        label = "鼠标模式" if prof.mode == "mouse" else "绘画模式"
        log_items.append(f"Profile 识别：{proc} → {label}（{name}）")
        state_changes.append("profile")
        self.profile_changed.emit(name)
        self.mode_changed.emit(prof.mode)

    # ------------------------------------------------------------------ 查询
    @property
    def latest_packet(self) -> FramePacket | None:
        return self._latest_packet

    @property
    def latest_tip_raw(self) -> np.ndarray | None:
        return self._latest_tip_raw

    @property
    def latest_mapped(self) -> tuple[float, float] | None:
        return self._latest_mapped

    @property
    def ui_mode(self) -> str:
        return self._ui_mode

    @property
    def source_label(self) -> str:
        return self._source_label

    @property
    def running(self) -> bool:
        return self._running

    def screen_rect(self) -> ScreenRect:
        return self.screen

    def reset_counters(self) -> None:
        with self._lock:
            for key in self.counters:
                self.counters[key] = 0
