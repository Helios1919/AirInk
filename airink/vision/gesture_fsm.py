"""手势状态机：防误触、点击/拖拽/右键/滚动/落笔/暂停.

纯 Python，不依赖 UI 或平台 API。输入为每帧的 HandFeatures 与映射后的
指针像素坐标，输出 PointerEvent 列表。时间使用单调时钟秒。
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from ..config import GestureConfig
from ..core.events import EventKind, PointerEvent
from .features import POSE_LABELS_ZH, HandFeatures

MOUSE = "mouse"
DRAW = "draw"


@dataclass
class FSMStatus:
    hand_present: bool = False
    paused: bool = True
    suspended: bool = False
    pause_reason: str = "start"
    lost: bool = False
    state: str = "PAUSED"
    gesture: str = "已暂停"
    pose: str = "none"
    v_progress: float = 0.0
    palm_progress: float = 0.0
    pinch_progress: float = 0.0
    pressure: float = 0.0
    pen_down: bool = False
    dragging: bool = False
    scrolling: bool = False
    cursor: tuple[float, float] = (0.0, 0.0)
    last_event: str = ""


class GestureFSM:
    def __init__(self, cfg: GestureConfig, mode: str = MOUSE, start_paused: bool = True) -> None:
        self.cfg = cfg
        self.mode = mode
        self.paused = bool(start_paused)
        self.pause_reason = "start" if start_paused else ""
        self.suspended = False
        self.state = "PAUSED" if start_paused else "HOVER"
        self._cursor: tuple[float, float] = (0.0, 0.0)
        self._pose = "none"
        self._hand_present = False
        self._last_event = ""
        self._lost_since: float | None = None
        self._in_lost = False
        self._palm_start: float | None = None
        self._v_confirm = 0
        self._v_start: float | None = None
        self._v_fired = False
        self._v_progress = 0.0
        self._two_confirm = 0
        self._scroll_start: float | None = None
        self._scroll_last_y: float | None = None
        self._scroll_acc = 0.0
        self._scrolling = False
        self._pinching = False
        self._pinch_candidate = 0
        self._pinch_start = 0.0
        self._pinch_anchor: np.ndarray | None = None
        self._pinch_moved = 0.0
        self._pinch_progress = 0.0
        self._dragging = False
        self._pen_state = "idle"  # idle / pending / down
        self._pen_anchor: np.ndarray | None = None
        self._pen_anchor_t = 0.0
        self._pen_down = False
        self._pressure = 0.0
        self._last_click_t = -1e9
        self._last_click_pos: tuple[float, float] | None = None
        self._cooldown_until = 0.0

    # ------------------------------------------------------------------ 状态控制
    def _emit(self, events: list[PointerEvent], event: PointerEvent) -> None:
        events.append(event)
        if event.kind != EventKind.MOVE:
            self._last_event = event.describe()

    def _release_buttons(self, events: list[PointerEvent], t: float) -> None:
        if self._dragging:
            self._emit(
                events,
                PointerEvent(
                    EventKind.LEFT_UP, self._cursor[0], self._cursor[1], timestamp=t
                ),
            )
            self._dragging = False
        if self._pen_down:
            self._emit(
                events,
                PointerEvent(
                    EventKind.PEN_UP, self._cursor[0], self._cursor[1], timestamp=t
                ),
            )
            self._pen_down = False
        self._pen_state = "idle"

    def _clear_gestures(self) -> None:
        self._palm_start = None
        self._v_confirm = 0
        self._v_start = None
        self._v_fired = False
        self._v_progress = 0.0
        self._two_confirm = 0
        self._scroll_start = None
        self._scroll_last_y = None
        self._scroll_acc = 0.0
        self._scrolling = False
        self._pinching = False
        self._pinch_candidate = 0
        self._pinch_start = 0.0
        self._pinch_anchor = None
        self._pinch_moved = 0.0
        self._pinch_progress = 0.0
        self._dragging = False
        self._pen_state = "idle"
        self._pen_anchor = None
        self._pen_down = False
        self._pressure = 0.0

    def pause(self, t: float, reason: str = "user") -> list[PointerEvent]:
        events: list[PointerEvent] = []
        self._release_buttons(events, t)
        if not self.paused:
            self.paused = True
            self.pause_reason = reason
            self.state = "PAUSED"
            self._emit(events, PointerEvent(EventKind.PAUSE, timestamp=t, meta={"reason": reason}))
        self._clear_gestures()
        return events

    def suspend(self, t: float) -> list[PointerEvent]:
        """临时暂停注入（例如本应用窗口获得焦点），不改变用户暂停状态."""
        events: list[PointerEvent] = []
        self._release_buttons(events, t)
        self._clear_gestures()
        self.suspended = True
        self.state = "SUSPENDED"
        return events

    def unsuspend(self, t: float) -> list[PointerEvent]:
        if not self.suspended:
            return []
        self.suspended = False
        self._clear_gestures()
        self.state = "PAUSED" if self.paused else "HOVER"
        return []

    def reset_gestures(self, t: float) -> list[PointerEvent]:
        """释放按下的键并清空瞬态，不改变 paused/suspended."""
        events: list[PointerEvent] = []
        self._release_buttons(events, t)
        self._clear_gestures()
        if not self.paused:
            self.state = "SUSPENDED" if self.suspended else "HOVER"
        return events

    def resume(self, t: float) -> list[PointerEvent]:
        if not self.paused:
            return []
        self.paused = False
        self.pause_reason = ""
        self._clear_gestures()
        self.state = "SUSPENDED" if self.suspended else "HOVER"
        events: list[PointerEvent] = []
        self._emit(events, PointerEvent(EventKind.RESUME, timestamp=t))
        return events

    def set_mode(self, mode: str, t: float) -> list[PointerEvent]:
        if mode == self.mode:
            return []
        events: list[PointerEvent] = []
        self._release_buttons(events, t)
        self._clear_gestures()
        self.mode = mode
        if not self.paused:
            self.state = "SUSPENDED" if self.suspended else "HOVER"
        self._emit(
            events,
            PointerEvent(EventKind.MODE, timestamp=t, meta={"mode": mode}),
        )
        return events

    # ------------------------------------------------------------------ 主更新
    def update(
        self,
        features: HandFeatures | None,
        pos: tuple[float, float] | None,
        t: float,
    ) -> tuple[list[PointerEvent], FSMStatus]:
        if self.suspended:
            self._hand_present = features is not None
            self._pose = features.pose if features is not None else "none"
            if features is not None:
                self._lost_since = None
            return [], self._status(t, features)
        if features is None:
            events = self._handle_no_hand(t)
            return events, self._status(t, None)

        self._hand_present = True
        self._pose = features.pose
        self._lost_since = None
        if self._in_lost:
            self._in_lost = False
            self._clear_gestures()
            if not self.paused:
                self.state = "HOVER"

        events: list[PointerEvent] = []
        if self.paused:
            return events, self._status(t, features)

        # 张开手掌：最高优先级安全动作
        if features.open_palm:
            if self._palm_start is None:
                self._palm_start = t
            if (t - self._palm_start) * 1000.0 >= self.cfg.palm_pause_ms:
                events.extend(self.pause(t, "open_palm"))
                return events, self._status(t, features)
        else:
            self._palm_start = None

        assert pos is not None
        pos_t = (float(pos[0]), float(pos[1]))
        if self.mode == MOUSE:
            self._update_mouse(features, pos_t, t, events)
        else:
            self._update_draw(features, pos_t, t, events)

        for event in events:
            if event.kind != EventKind.MOVE:
                self._last_event = event.describe()
        return events, self._status(t, features)

    def _handle_no_hand(self, t: float) -> list[PointerEvent]:
        self._hand_present = False
        self._pose = "none"
        events: list[PointerEvent] = []
        if self._lost_since is None:
            self._lost_since = t
        if self.paused or self.suspended:
            return events
        if not self._in_lost and (t - self._lost_since) * 1000.0 >= self.cfg.lost_hand_ms:
            self._release_buttons(events, t)
            self._clear_gestures()
            self._in_lost = True
            self.state = "LOST"
            for event in events:
                self._last_event = event.describe()
        return events

    # ------------------------------------------------------------------ 鼠标模式
    def _update_mouse(
        self,
        f: HandFeatures,
        pos: tuple[float, float],
        t: float,
        events: list[PointerEvent],
    ) -> None:
        cfg = self.cfg
        # 捏合进入/退出（滞回 + 连续帧确认 + 冷却）
        if self._pinching:
            if f.pinch_ratio > cfg.pinch_exit or f.index_angle < cfg.pinch_min_index_angle:
                self._end_mouse_pinch(f, pos, t, events)
        else:
            if f.pinch_ratio < cfg.pinch_enter and f.index_angle >= cfg.pinch_min_index_angle:
                self._pinch_candidate += 1
            else:
                self._pinch_candidate = 0
            if self._pinch_candidate >= cfg.confirm_frames and t >= self._cooldown_until:
                self._pinching = True
                self._pinch_start = t
                self._pinch_anchor = np.array(pos, dtype=float)
                self._pinch_moved = 0.0
                self._v_confirm = 0
                self._v_start = None
                self._v_fired = False
                self._v_progress = 0.0
                self._two_confirm = 0
                self._scrolling = False
                self._scroll_start = None
                self.state = "PINCH_ARMED"

        # 按住 → 拖拽
        if self._pinching:
            if self._pinch_anchor is None:
                self._pinch_anchor = np.array(pos, dtype=float)
            moved = float(np.hypot(pos[0] - self._pinch_anchor[0], pos[1] - self._pinch_anchor[1]))
            self._pinch_moved = max(self._pinch_moved, moved)
            elapsed_ms = (t - self._pinch_start) * 1000.0
            if self._dragging:
                self.state = "DRAG"
            elif elapsed_ms >= cfg.drag_hold_ms or self._pinch_moved > cfg.click_max_px:
                self._dragging = True
                self.state = "DRAG"
                self._emit(events, PointerEvent(EventKind.LEFT_DOWN, pos[0], pos[1], timestamp=t))
            else:
                self.state = "PINCH_ARMED"
            self._pinch_progress = min(1.0, max(0.0, elapsed_ms / max(cfg.drag_hold_ms, 1e-6)))

        # 双指滚动
        cursor_locked = self._scrolling
        if not self._pinching and not self._dragging:
            if f.two_finger:
                self._two_confirm += 1
                if self._two_confirm >= cfg.confirm_frames:
                    if self._scroll_start is None:
                        self._scroll_start = t
                        self._scroll_last_y = float(f.index_tip[1])
                        self._scroll_acc = 0.0
                    if self._scrolling:
                        dy = float(f.index_tip[1]) - (self._scroll_last_y if self._scroll_last_y is not None else float(f.index_tip[1]))
                        self._scroll_last_y = float(f.index_tip[1])
                        self._scroll_acc += -dy * cfg.scroll_gain
                        ticks = int(self._scroll_acc)
                        if ticks != 0:
                            self._scroll_acc -= ticks
                            self._emit(
                                events,
                                PointerEvent(
                                    EventKind.WHEEL, pos[0], pos[1], value=float(ticks), timestamp=t
                                ),
                            )
                    elif (t - self._scroll_start) * 1000.0 >= cfg.scroll_enter_ms:
                        self._scrolling = True
                        self._scroll_last_y = float(f.index_tip[1])
                        self._scroll_acc = 0.0
                cursor_locked = self._scrolling or self._two_confirm >= cfg.confirm_frames
                self.state = "SCROLL" if self._scrolling else "SCROLL_ARMED"
            else:
                self._two_confirm = 0
                self._scrolling = False
                self._scroll_start = None
                self._scroll_last_y = None
                self._scroll_acc = 0.0
        else:
            self._two_confirm = 0
            self._scrolling = False
            self._scroll_start = None

        # V 字保持右键
        if not self._pinching and not self._dragging and not self._scrolling and not f.two_finger:
            if f.v_sign:
                self._v_confirm += 1
                if self._v_confirm >= cfg.confirm_frames:
                    if self._v_start is None:
                        self._v_start = t
                    self._v_progress = min(
                        1.0,
                        max(0.0, (t - self._v_start) * 1000.0 / cfg.right_click_hold_ms),
                    )
                    if self._v_progress >= 1.0 and not self._v_fired:
                        self._emit(
                            events,
                            PointerEvent(EventKind.RIGHT_CLICK, pos[0], pos[1], timestamp=t),
                        )
                        self._v_fired = True
                        self._cooldown_until = t + cfg.cooldown_ms / 1000.0
                    self.state = "V_FIRED" if self._v_fired else "V_ARMED"
            else:
                self._v_confirm = 0
                self._v_start = None
                self._v_fired = False
                self._v_progress = 0.0
        else:
            self._v_confirm = 0
            self._v_start = None
            self._v_fired = False
            self._v_progress = 0.0

        if not cursor_locked:
            self._cursor = pos
            events.insert(
                0,
                PointerEvent(EventKind.MOVE, pos[0], pos[1], timestamp=t),
            )
            if not self._pinching and not self._dragging and not self._scrolling:
                self.state = "HOVER"

    def _end_mouse_pinch(
        self, f: HandFeatures, pos: tuple[float, float], t: float, events: list[PointerEvent]
    ) -> None:
        cfg = self.cfg
        if self._dragging:
            self._emit(events, PointerEvent(EventKind.LEFT_UP, pos[0], pos[1], timestamp=t))
            self._dragging = False
            self._cooldown_until = t + cfg.cooldown_ms / 1000.0
        else:
            duration_ms = (t - self._pinch_start) * 1000.0
            if (
                duration_ms <= cfg.click_max_ms
                and self._pinch_moved <= cfg.click_max_px
                and t >= self._cooldown_until
            ):
                last_t = self._last_click_t
                last_pos = self._last_click_pos
                is_double = bool(
                    last_pos is not None
                    and (t - last_t) * 1000.0 <= cfg.double_click_ms
                    and float(np.hypot(pos[0] - last_pos[0], pos[1] - last_pos[1])) <= 40.0
                )
                self._emit(
                    events,
                    PointerEvent(
                        EventKind.CLICK,
                        pos[0],
                        pos[1],
                        timestamp=t,
                        meta={"double": is_double},
                    ),
                )
                self._last_click_t = t
                self._last_click_pos = pos
                self._cooldown_until = t + cfg.cooldown_ms / 1000.0
        self._pinching = False
        self._pinch_candidate = 0
        self._pinch_start = 0.0
        self._pinch_anchor = None
        self._pinch_moved = 0.0
        self._pinch_progress = 0.0
        self.state = "HOVER"

    # ------------------------------------------------------------------ 绘画模式
    def _update_draw(
        self,
        f: HandFeatures,
        pos: tuple[float, float],
        t: float,
        events: list[PointerEvent],
    ) -> None:
        cfg = self.cfg
        self._pressure = f.pressure(cfg)

        if self._pinching:
            if f.pinch_ratio > cfg.pinch_exit or f.index_angle < cfg.pinch_min_index_angle:
                self._end_pen(pos, t, events)
        else:
            if f.pinch_ratio < cfg.pinch_enter and f.index_angle >= cfg.pinch_min_index_angle:
                self._pinch_candidate += 1
            else:
                self._pinch_candidate = 0
            if self._pinch_candidate >= cfg.confirm_frames and t >= self._cooldown_until:
                self._pinching = True
                self._pinch_start = t
                self._pen_state = "pending"
                self._pen_anchor = np.array(pos, dtype=float)
                self._pen_anchor_t = t
                self._pen_down = False
                self._v_confirm = 0
                self._v_start = None
                self._v_fired = False
                self._v_progress = 0.0

        if self._pinching:
            if self._pen_state == "pending":
                anchor = self._pen_anchor if self._pen_anchor is not None else np.array(pos, dtype=float)
                moved = float(np.hypot(pos[0] - anchor[0], pos[1] - anchor[1]))
                if moved > cfg.anchor_max_px:
                    self._pen_anchor = np.array(pos, dtype=float)
                    self._pen_anchor_t = t
                # 落笔锚点：捏合确认后先等待 anchor_wait_ms 再落笔（期间不绘制）；
                # 即使手仍在移动也以当前点为起点，避免钩状拖痕与“永远不落笔”。
                if (t - self._pinch_start) * 1000.0 >= cfg.anchor_wait_ms:
                    self._pen_state = "down"
                    self._pen_down = True
                    self._emit(
                        events,
                        PointerEvent(
                            EventKind.PEN_DOWN,
                            pos[0],
                            pos[1],
                            value=self._pressure,
                            timestamp=t,
                        ),
                    )
                    self._emit(
                        events,
                        PointerEvent(
                            EventKind.PRESSURE,
                            pos[0],
                            pos[1],
                            value=self._pressure,
                            timestamp=t,
                        ),
                    )
            elif self._pen_state == "down":
                self._emit(
                    events,
                    PointerEvent(
                        EventKind.PRESSURE,
                        pos[0],
                        pos[1],
                        value=self._pressure,
                        timestamp=t,
                    ),
                )

        # V 字右键（仅悬停/未落笔时）
        if not self._pinching:
            if f.v_sign:
                self._v_confirm += 1
                if self._v_confirm >= cfg.confirm_frames:
                    if self._v_start is None:
                        self._v_start = t
                    self._v_progress = min(
                        1.0,
                        max(0.0, (t - self._v_start) * 1000.0 / cfg.right_click_hold_ms),
                    )
                    if self._v_progress >= 1.0 and not self._v_fired:
                        self._emit(
                            events,
                            PointerEvent(EventKind.RIGHT_CLICK, pos[0], pos[1], timestamp=t),
                        )
                        self._v_fired = True
                        self._cooldown_until = t + cfg.cooldown_ms / 1000.0
            else:
                self._v_confirm = 0
                self._v_start = None
                self._v_fired = False
                self._v_progress = 0.0
        else:
            self._v_confirm = 0
            self._v_start = None
            self._v_fired = False
            self._v_progress = 0.0

        self._cursor = pos
        events.insert(0, PointerEvent(EventKind.MOVE, pos[0], pos[1], timestamp=t))

        if self._pinching:
            self.state = "PEN_PENDING" if self._pen_state == "pending" else "PEN_DOWN"
        elif self._v_start is not None:
            self.state = "V_FIRED" if self._v_fired else "V_ARMED"
        else:
            self.state = "HOVER"

    def _end_pen(self, pos: tuple[float, float], t: float, events: list[PointerEvent]) -> None:
        if self._pen_state == "down":
            self._emit(events, PointerEvent(EventKind.PEN_UP, pos[0], pos[1], timestamp=t))
            self._cooldown_until = t + self.cfg.cooldown_ms / 1000.0
        elif self._pen_state == "pending":
            # 快速点一下：落一个笔点
            self._emit(
                events,
                PointerEvent(
                    EventKind.PEN_DOWN, pos[0], pos[1], value=self._pressure, timestamp=t
                ),
            )
            self._emit(events, PointerEvent(EventKind.PEN_UP, pos[0], pos[1], timestamp=t))
            self._cooldown_until = t + self.cfg.cooldown_ms / 1000.0
        self._pinching = False
        self._pinch_candidate = 0
        self._pen_state = "idle"
        self._pen_anchor = None
        self._pen_down = False
        self.state = "HOVER"

    # ------------------------------------------------------------------ 状态快照
    def _status(self, t: float, features: HandFeatures | None) -> FSMStatus:
        if self.paused:
            gesture = "已暂停"
        elif self.suspended:
            gesture = "窗口聚焦 · 注入暂停"
        elif self._in_lost:
            gesture = "手部丢失 · 已冻结"
        elif features is None:
            gesture = "手部短暂丢失"
        elif self.mode == MOUSE:
            if self._dragging:
                gesture = "拖拽"
            elif self._pinching:
                gesture = "捏合确认"
            elif self._scrolling:
                gesture = "双指滚动"
            elif self._two_confirm >= self.cfg.confirm_frames:
                gesture = "滚动准备"
            elif self._v_start is not None and not self._v_fired:
                gesture = "右键确认"
            elif self._v_fired:
                gesture = "右键已触发"
            else:
                gesture = POSE_LABELS_ZH.get(features.pose, "未识别")
        else:
            if self._pen_down:
                gesture = f"落笔 · 笔压 {self._pressure:.0%}"
            elif self._pinching:
                gesture = "笔尖稳定中"
            elif self._v_start is not None and not self._v_fired:
                gesture = "右键确认"
            else:
                gesture = POSE_LABELS_ZH.get(features.pose, "未识别")

        palm_progress = 0.0
        if self._palm_start is not None and not self.paused:
            palm_progress = min(
                1.0, max(0.0, (t - self._palm_start) * 1000.0 / self.cfg.palm_pause_ms)
            )
        return FSMStatus(
            hand_present=features is not None,
            paused=self.paused,
            suspended=self.suspended,
            pause_reason=self.pause_reason,
            lost=(features is None) and not self.paused,
            state=self.state,
            gesture=gesture,
            pose=features.pose if features is not None else "none",
            v_progress=self._v_progress,
            palm_progress=palm_progress,
            pinch_progress=self._pinch_progress,
            pressure=self._pressure,
            pen_down=self._pen_down,
            dragging=self._dragging,
            scrolling=self._scrolling,
            cursor=self._cursor,
            last_event=self._last_event,
        )
