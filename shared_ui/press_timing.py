from __future__ import annotations

import logging
import sys
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

from PySide6.QtCore import (
    QAbstractEventDispatcher,
    QCoreApplication,
    QEvent,
    QObject,
    QPoint,
    Qt,
    QTimer,
)
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from shared_ui.app_wide_events import when_a_window_shows
from shared_ui.late_lines import A_MINUTE_S, LATE_AFTER_S, LateMinute, clock_time
from shared_ui.text_boxes import typing_in_a_box

logger = logging.getLogger(__name__)

LINES_A_MINUTE = 6
GIVEN_UP_AFTER_S = 60.0
LOOKS_AGAIN_EVERY_MS = 5000
NAMED_UP_TO = 3
STAMP_TRUSTED_UP_TO_S = 10.0
PRESSES_KEPT = 8


class Waiting:
    def __init__(self, what: str, clock: Callable[[], float]) -> None:
        self.what = what
        self._clock = clock
        self.shown_at: float | None = None

    def shown(self) -> None:
        if self.shown_at is None:
            self.shown_at = self._clock()


@dataclass
class _Press:
    name: str
    pressed_at: float
    pressed_on_the_wall: float
    taken_in_after: float = 0.0
    handled_at: float | None = None
    waits: list[Waiting] = field(default_factory=list)
    drawn: bool = False

    def answered(self) -> bool:
        return self.handled_at is not None and not self._unshown()

    def on_screen_at(self, now: float) -> float:
        return now if self.waits else self.handled_at

    def given_up(self, now: float) -> bool:
        return self.handled_at is not None and now - self.pressed_at >= GIVEN_UP_AFTER_S

    def _unshown(self) -> list[Waiting]:
        return [wait for wait in self.waits if wait.shown_at is None]

    def _heading(self) -> str:
        return f"Late press: {self.name}, pressed at {clock_time(self.pressed_on_the_wall)}"

    def said_given_up(self) -> str:
        unshown = " and ".join(wait.what for wait in self._unshown())
        return (f"{self._heading()}; what it waited for, {unshown}, was not on screen "
                f"{GIVEN_UP_AFTER_S:.0f} s after the press")

    def said(self, now: float) -> str:
        said = f"{self._heading()}, its result was on screen {now - self.pressed_at:.2f} s later"
        if self.taken_in_after:
            said += f"; the window took it in {self.taken_in_after:.2f} s after the press"
        if self.waits:
            said += f"; handling it and painting took {self.handled_at - self.pressed_at:.2f} s"
            for wait in self.waits:
                said += (f"; then it waited for {wait.what}, shown "
                         f"{wait.shown_at - self.pressed_at:.2f} s after the press")
        return said


class PressRecord:
    def __init__(self, *, clock: Callable[[], float] = time.monotonic,
                 wall: Callable[[], float] = time.time,
                 write: Callable[[str], None] = logger.info,
                 after_a_minute: Callable[[Callable[[], None]], None]) -> None:
        self._clock = clock
        self._wall = wall
        self._write = write
        self._after_a_minute = after_a_minute
        self._open: list[_Press] = []
        self._recent: deque[tuple[str, float]] = deque(maxlen=PRESSES_KEPT)
        self.minute = LateMinute("Late presses", LINES_A_MINUTE)
        self._unwritten: list[tuple[str, float]] = []

    def pressed(self, name: str, *, taken_in_after: float = 0.0) -> None:
        press = _Press(name, self._clock() - taken_in_after, self._wall() - taken_in_after,
                       taken_in_after)
        self._open.append(press)
        self._recent.append((name, press.pressed_on_the_wall))

    def last_press_before(self, on_the_wall: float) -> tuple[str, float] | None:
        return max((press for press in tuple(self._recent) if press[1] <= on_the_wall),
                   key=lambda press: press[1], default=None)

    def waiting_for(self, what: str) -> Waiting:
        handling = self._being_handled()
        wait = Waiting(what, self._clock)
        if handling is not None and not handling.drawn:
            handling.waits.append(wait)
        return wait

    def result_drawn(self, *, painted: bool = False) -> None:
        handling = self._being_handled()
        if handling is None:
            return
        handling.drawn = True
        handling.waits.clear()
        if painted:
            handling.handled_at = self._clock()

    def _being_handled(self) -> _Press | None:
        return next((press for press in reversed(self._open) if press.handled_at is None), None)

    def anything_open(self) -> bool:
        return bool(self._open)

    def settled(self) -> None:
        now = self._clock()
        still_open = []
        for press in self._open:
            if press.handled_at is None:
                press.handled_at = now
            on_screen_at = press.on_screen_at(now)
            lasted = on_screen_at - press.pressed_at
            if press.answered():
                if lasted > LATE_AFTER_S:
                    self._note(press.name, lasted, press.said(on_screen_at))
            elif press.given_up(now):
                self._note(press.name, lasted, press.said_given_up())
            else:
                still_open.append(press)
        self._open = still_open

    def _note(self, name: str, lasted: float, said: str) -> None:
        if not self.minute.any():
            self._after_a_minute(self._sum_up_the_minute)
        if self.minute.written_by_itself(lasted):
            self._write(said)
        else:
            self._unwritten.append((name, lasted))

    def _sum_up_the_minute(self) -> None:
        unwritten = sorted(self._unwritten, key=lambda each: -each[1])
        self._unwritten = []
        said = self.minute.summed_up()
        if unwritten:
            said += ": " + ", ".join(f"{name} {lasted:.2f}" for name, lasted in unwritten)
        self._write(said)


_MODIFIER_KEYS = frozenset({Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_Meta,
                            Qt.Key.Key_AltGr})
_COMMAND_KEYS = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier


def _since_windows_stamped(timestamp_ms: int) -> float:
    if sys.platform != "win32":
        return 0.0
    from app_support import win32  # noqa: PLC0415  (winreg, which it imports, is Windows' own)

    return win32.seconds_since_tick(timestamp_ms)


def _one(widget: QWidget) -> str:
    kind = type(widget).__name__
    return f"{kind} {widget.objectName()}" if widget.objectName() else kind


def _the_apps_own(widget: QWidget) -> bool:
    return not type(widget).__module__.startswith("PySide6")


def named(widget: QWidget) -> str:
    names = [_one(widget)]
    above = widget.parentWidget()
    while above is not None and len(names) < NAMED_UP_TO:
        if _the_apps_own(above):
            names.append(_one(above))
        above = above.parentWidget()
    return " in ".join(names)


def _clicked(at: QPoint) -> str:
    widget = QApplication.widgetAt(at)
    if widget is None:
        return "a place with no control"
    if isinstance(widget, QMenu) and (entry := widget.actionAt(widget.mapFromGlobal(at))):
        return f"entry {widget.actions().index(entry) + 1} of {named(widget)}"
    return named(widget)


def _key_named(event) -> str | None:
    if event.key() in _MODIFIER_KEYS:
        return None
    focus = QApplication.focusWidget()
    typed = event.text()
    if (typing_in_a_box() and typed and typed.isprintable()
            and not event.modifiers() & _COMMAND_KEYS):
        return None
    key = QKeySequence(event.keyCombination()).toString()
    return f"the key {key} in {named(focus)}" if focus is not None else f"the key {key}"


class PressTiming(QObject):
    def __init__(self, app: QCoreApplication, *, write: Callable[[str], None] = logger.info,
                 clock: Callable[[], float] = time.monotonic,
                 since_stamped: Callable[[int], float] = _since_windows_stamped) -> None:
        super().__init__(app)
        self._since_stamped = since_stamped
        self.record = PressRecord(clock=clock, write=write, after_a_minute=self._after_a_minute)
        self._dispatcher = QAbstractEventDispatcher.instance(app.thread())
        self._listening = False
        self._looks_again = QTimer(self)
        self._looks_again.setInterval(LOOKS_AGAIN_EVERY_MS)
        self._looks_again.timeout.connect(self._settled)
        self._stop_watching = when_a_window_shows(self._watch, app, owner=self)

    def press(self, name: str, *, taken_in_after: float = 0.0) -> None:
        self.record.pressed(name, taken_in_after=taken_in_after)
        if not self._listening:
            self._dispatcher.aboutToBlock.connect(self._settled)
            self._looks_again.start()
            self._listening = True

    def waiting_for(self, what: str) -> Waiting:
        return self.record.waiting_for(what)

    def result_drawn(self, *, painted: bool = False) -> None:
        self.record.result_drawn(painted=painted)

    def anything_open(self) -> bool:
        return self.record.anything_open()

    def a_background_turn_begins(self) -> None:
        if self._listening:
            self._settled()

    def stop(self) -> None:
        self._stop_watching()
        self._stop_listening()
        app = self.parent()
        if the_press_timing(app) is self:
            app.press_timing = None

    def eventFilter(self, _watched: QObject, event: QEvent) -> bool:  # noqa: N802 -- Qt's name
        kind = event.type()
        if kind == QEvent.Type.MouseButtonRelease:
            self._pressed(_clicked(event.globalPosition().toPoint()), event)
        elif kind == QEvent.Type.KeyPress and not event.isAutoRepeat():
            name = _key_named(event)
            if name is not None:
                self._pressed(name, event)
        return False

    def _pressed(self, name: str, event) -> None:
        behind = self._since_stamped(event.timestamp())
        self.press(name, taken_in_after=behind if behind <= STAMP_TRUSTED_UP_TO_S else 0.0)

    def _watch(self, window: QWidget) -> None:
        handle = window.windowHandle()
        if handle is not None:
            handle.installEventFilter(self)

    def _settled(self) -> None:
        self.record.settled()
        if not self.record.anything_open():
            self._stop_listening()

    def _stop_listening(self) -> None:
        if self._listening:
            self._dispatcher.aboutToBlock.disconnect(self._settled)
            self._looks_again.stop()
            self._listening = False

    def _after_a_minute(self, then: Callable[[], None]) -> None:
        QTimer.singleShot(round(A_MINUTE_S * 1000), self, then)


def time_the_presses(app: QCoreApplication | None = None, *,
                     write: Callable[[str], None] = logger.info,
                     clock: Callable[[], float] = time.monotonic,
                     since_stamped: Callable[[int], float] = _since_windows_stamped,
                     ) -> PressTiming:
    app = app or QCoreApplication.instance()
    timing = PressTiming(app, write=write, clock=clock, since_stamped=since_stamped)
    app.press_timing = timing
    logger.info(timing.record.minute.announced())
    return timing


def the_press_timing(app: QCoreApplication | None = None) -> PressTiming | None:
    return getattr(app or QCoreApplication.instance(), "press_timing", None)


def pressed(name: str) -> None:
    timing = the_press_timing()
    if timing is not None:
        timing.press(name)


def waiting_for(what: str) -> Waiting:
    timing = the_press_timing()
    return timing.waiting_for(what) if timing is not None else Waiting(what, time.monotonic)


def result_drawn(*, painted: bool = False) -> None:
    timing = the_press_timing()
    if timing is not None:
        timing.result_drawn(painted=painted)


def a_background_turn_begins() -> None:
    timing = the_press_timing()
    if timing is not None:
        timing.a_background_turn_begins()
