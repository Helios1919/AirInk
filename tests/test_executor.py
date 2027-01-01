from __future__ import annotations

from airink.actions.backends import NullBackend, RecordingBackend
from airink.actions.executor import InputExecutor, make_backend
from airink.core.events import EventKind, PointerEvent


def test_executor_dispatches_events():
    backend = RecordingBackend()
    ex = InputExecutor(backend)
    ex.apply_many(
        [
            PointerEvent(EventKind.MOVE, 10, 20),
            PointerEvent(EventKind.LEFT_DOWN),
            PointerEvent(EventKind.LEFT_UP),
            PointerEvent(EventKind.CLICK, 11, 21),
            PointerEvent(EventKind.RIGHT_CLICK, 12, 22),
            PointerEvent(EventKind.WHEEL, value=3),
            PointerEvent(EventKind.PEN_DOWN, value=0.8),
            PointerEvent(EventKind.PEN_UP),
        ]
    )
    kinds = [c.kind for c in backend.calls]
    assert kinds == [
        "move",
        "left_down",
        "left_up",
        "click",
        "right_click",
        "wheel",
        "left_down",
        "left_up",
    ]
    assert backend.calls[0].x == 10 and backend.calls[0].y == 20
    assert backend.calls[5].value == 3


def test_executor_release_all():
    backend = RecordingBackend()
    ex = InputExecutor(backend)
    ex.apply(PointerEvent(EventKind.LEFT_DOWN))
    ex.release_all()
    assert backend.calls[-1].kind == "release_all"


def test_make_backend_never_raises():
    assert isinstance(make_backend(simulate=True), RecordingBackend)
    assert make_backend(simulate=False) is not None
