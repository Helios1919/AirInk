from __future__ import annotations

from airink.actions.backends import RecordingBackend
from airink.capture.sources import SourceFrame
from airink.config import load_config, default_config_path
from airink.core.calibration import ScreenRect
from airink.core.synthetic import Storyboard
from airink.runtime import Runtime


class _FakeSource:
    kind = "synthetic"


def test_runtime_pipeline_drives_backend_with_synthetic_frames():
    cfg = load_config(default_config_path())
    cfg.tracking.source = "synthetic"
    cfg.tracking.scenario = "mouse_demo"
    cfg.auto_profile = False
    cfg.security.start_paused = False
    cfg.security.pause_on_own_window = False
    cfg.camera.preview = False
    cfg.ui.show_skeleton = False
    backend = RecordingBackend()
    runtime = Runtime(cfg, backend=backend)
    runtime.source = _FakeSource()
    board = Storyboard("mouse_demo", ScreenRect(0, 0, 1920, 1080), 0.8)
    try:
        for i in range(int(2.6 * 30)):
            t = i / 30.0
            sample = board.sample(t)
            runtime._process(
                SourceFrame(
                    timestamp=t,
                    landmarks=sample.landmarks,
                    label=sample.label,
                    pose_hint=sample.gesture,
                ),
                None,
                t,
            )
    finally:
        runtime.stop()
    kinds = [call.kind for call in backend.calls]
    assert "move" in kinds
    assert "click" in kinds
    assert runtime.counters["clicks"] >= 1
    assert runtime.latest_packet is not None
    assert runtime.latest_packet.fps > 0


def test_runtime_paused_start_defaults_to_safe():
    cfg = load_config(default_config_path())
    cfg.tracking.source = "synthetic"
    cfg.auto_profile = False
    runtime = Runtime(cfg, backend=RecordingBackend())
    try:
        assert runtime.fsm is not None
        assert runtime.fsm.paused is True
        events, status = runtime.fsm.update(None, None, 0.0)
        assert events == []
        assert status.paused is True
    finally:
        runtime.stop()
