from __future__ import annotations

import numpy as np
import pytest

from airink.config import GestureConfig
from airink.core.events import EventKind
from airink.core.synthetic import make_landmarks
from airink.vision.features import extract_features
from airink.vision.gesture_fsm import GestureFSM

DT = 1 / 30


class Driver:
    def __init__(self, cfg=None, mode="mouse"):
        self.cfg = cfg or GestureConfig()
        self.fsm = GestureFSM(self.cfg, mode=mode, start_paused=False)
        self.t = 0.0

    def frame(self, pose: str | None, pos=(500.0, 400.0), dt=DT, pinch_ratio=0.12):
        events = []
        features = None
        if pose is not None:
            features = extract_features(
                make_landmarks(pose, (pos[0] / 1000.0, pos[1] / 1000.0), pinch_ratio=pinch_ratio),
                self.cfg,
            )
        events, status = self.fsm.update(features, pos, self.t)
        self.t += dt
        return events, status

    def run(self, pose, seconds, pos=(500.0, 400.0), **kwargs):
        events = []
        n = max(1, int(round(seconds / kwargs.get("dt", DT))))
        for _ in range(n):
            ev, status = self.frame(pose, pos, **kwargs)
            events.extend(ev)
        return events


def kinds(events):
    return [e.kind for e in events]


def test_point_moves_without_click():
    d = Driver()
    events = d.run("point", 0.5)
    assert EventKind.MOVE in kinds(events)
    assert EventKind.CLICK not in kinds(events)
    assert d.fsm.paused is False


def test_single_click_on_quick_pinch_release():
    d = Driver()
    d.run("point", 0.1)
    ev = d.run("pinch", 0.1)
    ev += d.run("point", 0.1)
    assert kinds(ev).count(EventKind.CLICK) == 1
    click = [e for e in ev if e.kind == EventKind.CLICK][0]
    assert click.meta.get("double") is False


def test_single_pinch_frame_does_not_trigger():
    d = Driver()
    d.frame("pinch")
    ev = d.run("point", 0.2)
    assert EventKind.CLICK not in kinds(ev)


def test_double_click_flag_and_cooldown():
    d = Driver()
    d.run("point", 0.05)
    ev = d.run("pinch", 0.1)
    ev += d.run("point", 0.12)
    ev += d.run("pinch", 0.1)
    ev += d.run("point", 0.1)
    clicks = [e for e in ev if e.kind == EventKind.CLICK]
    assert len(clicks) == 2
    assert clicks[0].meta.get("double") is False
    assert clicks[1].meta.get("double") is True
    # 冷却期内新捏合不应再次触发点击
    ev2 = d.run("pinch", 0.08)
    ev2 += d.run("point", 0.08)
    assert len([e for e in ev2 if e.kind == EventKind.CLICK]) == 0


def test_hold_starts_drag_and_release_ends():
    d = Driver()
    d.run("point", 0.05)
    ev = d.run("pinch", 0.4)
    assert kinds(ev).count(EventKind.LEFT_DOWN) == 1
    assert kinds(ev).count(EventKind.LEFT_UP) == 0
    ev2 = d.run("pinch", 0.2, pos=(560.0, 430.0))
    assert kinds(ev2).count(EventKind.LEFT_UP) == 0
    assert EventKind.MOVE in kinds(ev2)
    ev3 = d.run("point", 0.1, pos=(560.0, 430.0))
    assert kinds(ev3).count(EventKind.LEFT_UP) == 1
    assert kinds(ev3).count(EventKind.CLICK) == 0


def test_movement_beyond_threshold_starts_drag():
    d = Driver()
    ev = d.run("pinch", 0.09, pos=(500.0, 400.0))
    assert EventKind.LEFT_DOWN not in kinds(ev)
    ev2 = d.frame("pinch", pos=(540.0, 420.0))[0]
    assert kinds(ev2).count(EventKind.LEFT_DOWN) == 1


def test_v_hold_triggers_one_right_click():
    d = Driver()
    ev = d.run("v_sign", 0.5)
    assert kinds(ev).count(EventKind.RIGHT_CLICK) == 1
    # 继续保持不应重复触发
    ev2 = d.run("v_sign", 0.5)
    assert EventKind.RIGHT_CLICK not in kinds(ev2)
    ev3 = d.run("point", 0.1)
    ev4 = d.run("v_sign", 0.5)
    assert kinds(ev4).count(EventKind.RIGHT_CLICK) == 1


def test_v_pose_too_short_does_not_trigger():
    d = Driver()
    ev = d.run("v_sign", 0.25)
    ev += d.run("point", 0.1)
    assert EventKind.RIGHT_CLICK not in kinds(ev)


def test_two_finger_scroll_emits_wheel_and_locks_cursor():
    d = Driver()
    d.run("point", 0.05, pos=(500.0, 400.0))
    ev = d.run("two_finger", 0.1, pos=(500.0, 400.0))
    ev = d.run("two_finger", 0.2, pos=(500.0, 400.0))
    assert EventKind.MOVE not in kinds(ev)
    p = (500.0, 320.0)
    for _ in range(10):
        e, _ = d.frame("two_finger", pos=p)
        ev.extend(e)
        p = (p[0], p[1] - 10)
    wheels = [e for e in ev if e.kind == EventKind.WHEEL]
    assert wheels and sum(e.value for e in wheels) > 0
    ev2 = d.run("point", 0.1)
    assert EventKind.MOVE in kinds(ev2)


def test_scroll_requires_stable_pose_before_wheel():
    d = Driver()
    ev = d.run("two_finger", 0.1, pos=(500.0, 400.0))
    assert EventKind.WHEEL not in kinds(ev)
    # 姿态中断则重新计时
    d.run("point", 0.05)
    ev = d.run("two_finger", 0.1, pos=(500.0, 400.0))
    assert EventKind.WHEEL not in kinds(ev)


def test_open_palm_pauses_and_blocks_events_until_resume():
    d = Driver()
    ev = d.run("open_palm", 0.3)
    assert kinds(ev).count(EventKind.PAUSE) == 1
    pause = [e for e in ev if e.kind == EventKind.PAUSE][0]
    assert pause.meta.get("reason") == "open_palm"
    assert d.fsm.paused is True
    ev2 = d.run("point", 0.3)
    assert EventKind.MOVE not in kinds(ev2)
    events = d.fsm.resume(d.t)
    assert kinds(events) == [EventKind.RESUME]
    ev3 = d.run("point", 0.1)
    assert EventKind.MOVE in kinds(ev3)


def test_hand_loss_after_threshold_releases_drag():
    d = Driver()
    d.run("pinch", 0.3)
    assert d.fsm.state == "DRAG"
    # 短时丢失不释放
    ev = []
    for _ in range(3):
        events, _ = d.frame(None)
        ev += events
    assert kinds(ev).count(EventKind.LEFT_UP) == 0
    for _ in range(10):
        events, _ = d.frame(None)
        ev += events
    assert kinds(ev).count(EventKind.LEFT_UP) == 1
    assert d.fsm.state == "LOST"
    ev2 = d.run("point", 0.1, pos=(600.0, 500.0))
    assert EventKind.MOVE in kinds(ev2)
    assert EventKind.CLICK not in kinds(ev2)


def test_mode_switch_releases_and_clears_gesture():
    d = Driver()
    d.run("pinch", 0.3)
    events = d.fsm.set_mode("draw", d.t)
    assert kinds(events).count(EventKind.LEFT_UP) == 1
    assert any(e.kind == EventKind.MODE and e.meta.get("mode") == "draw" for e in events)


def test_pause_releases_active_pen():
    d = Driver(mode="draw")
    d.run("pinch", 0.2)
    assert d.fsm._pen_down is True
    events = d.fsm.pause(d.t, "user")
    assert kinds(events).count(EventKind.PEN_UP) == 1
    assert d.fsm.paused is True


def test_draw_pen_events_and_pressure():
    d = Driver(mode="draw")
    d.run("point", 0.05)
    ev = []
    for _ in range(6):
        e, _ = d.frame("pinch", pinch_ratio=0.1)
        ev += e
    assert EventKind.PEN_DOWN in kinds(ev)
    e, status = d.frame("pinch", pos=(540.0, 400.0))
    assert EventKind.MOVE in kinds(e)
    assert EventKind.PRESSURE in kinds(e)
    assert status.pen_down is True
    ev2 = d.run("point", 0.1)
    assert kinds(ev2).count(EventKind.PEN_UP) == 1
    assert d.fsm._pen_down is False


def test_draw_quick_pinch_creates_dot():
    d = Driver(mode="draw")
    ev = d.run("pinch", 0.05)
    ev += d.run("point", 0.05)
    assert kinds(ev).count(EventKind.PEN_DOWN) == 1
    assert kinds(ev).count(EventKind.PEN_UP) == 1


def test_draw_v_hold_right_click_only_when_idle():
    d = Driver(mode="draw")
    ev = d.run("v_sign", 0.5)
    assert kinds(ev).count(EventKind.RIGHT_CLICK) == 1
    ev2 = d.run("point", 0.1)
    assert EventKind.PEN_DOWN not in kinds(ev2)


def test_suspend_blocks_gestures_without_pausing_user_state():
    d = Driver()
    events = d.fsm.suspend(d.t)
    assert d.fsm.suspended is True
    ev, status = d.frame("pinch")
    assert EventKind.MOVE not in kinds(ev)
    assert status.suspended is True
    assert d.fsm.paused is False
    d.fsm.unsuspend(d.t)
    ev2 = d.run("point", 0.1)
    assert EventKind.MOVE in kinds(ev2)
