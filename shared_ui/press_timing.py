from __future__ import annotations

import ctypes
import logging
import sys
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime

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
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QTextEdit,
    QWidget,
)

from shared_ui.app_wide_events import when_a_window_shows

logger = logging.getLogger(__name__)

LATE_AFTER_S = 0.1
LINES_A_MINUTE = 6
A_MINUTE_S = 60.0
GIVEN_UP_AFTER_S = 60.0
LOOKS_AGAIN_EVERY_MS = 5000
NAMED_UP_TO = 3
TICKS_TRUSTED_UP_TO_MS = 10_000
PRESSES_KEPT = 8
_TICKS_WRAP = 2**32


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

    def answered(self) -> bool:
        return self.handled_at is not None and not self._unshown()

    def given_up(self, now: float) -> bool:
        return self.handled_at is not None and now - self.pressed_at >= GIVEN_UP_AFTER_S

    def _unshown(self) -> list[Waiting]:
        return [wait for wait in self.waits if wait.shown_at is None]

    def _heading(self) -> str:
        return f"Late press: {self.name}, pressed at {_clock_time(self.pressed_on_the_wall)}"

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
        self._minute: list[tuple[str, float]] = []

    def pressed(self, name: str, *, taken_in_after: float = 0.0) -> None:
        press = _Press(name, self._clock() - taken_in_after, self._wall() - taken_in_after,
                       taken_in_after)
        self._open.append(press)
        self._recent.append((name, press.pressed_on_the_wall))

    def last_press_before(self, on_the_wall: float) -> tuple[str, float] | None:
        return max((press for press in tuple(self._recent) if press[1] <= on_the_wall),
                   key=lambda press: press[1], default=None)

    def waiting_for(self, what: str) -> Waiting:
        handling = next((press for press in reversed(self._open) if press.handled_at is None),
                        None)
        wait = Waiting(what, self._clock)
        if handling is not None:
            handling.waits.append(wait)
        return wait

    def anything_open(self) -> bool:
        return bool(self._open)

    def settled(self) -> None:
        now = self._clock()
        still_open = []
        for press in self._open:
            if press.handled_at is None:
                press.handled_at = now
            lasted = now - press.pressed_at
            if press.answered():
                if lasted > LATE_AFTER_S:
                    self._note(press.name, lasted, press.said(now))
            elif press.given_up(now):
                self._note(press.name, lasted, press.said_given_up())
            else:
                still_open.append(press)
        self._open = still_open

    def _note(self, name: str, lasted: float, said: str) -> None:
        if not self._minute:
            self._after_a_minute(self._sum_up_the_minute)
        self._minute.append((name, lasted))
        if len(self._minute) <= LINES_A_MINUTE:
            self._write(said)

    def _sum_up_the_minute(self) -> None:
        late, self._minute = self._minute, []
        worst = max(late, key=lambda each: each[1])
        unwritten = sorted(late[LINES_A_MINUTE:], key=lambda each: -each[1])
        said = (f"Late presses over {A_MINUTE_S:.0f} s: {len(late)}, worst {worst[1]:.2f} s "
                f"({worst[0]}), {len(unwritten)} not written one by one")
        if unwritten:
            said += ": " + ", ".join(f"{name} {lasted:.2f}" for name, lasted in unwritten)
        self._write(said)


def _clock_time(on_the_wall: float) -> str:
    return datetime.fromtimestamp(on_the_wall, UTC).astimezone().strftime("%H:%M:%S.%f")[:-3]


_MODIFIER_KEYS = frozenset({Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_Meta,
                            Qt.Key.Key_AltGr})
_TYPED_INTO = (QLineEdit, QTextEdit, QPlainTextEdit, QAbstractSpinBox)
_COMMAND_KEYS = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier


def _windows_ticks() -> int:
    return ctypes.windll.kernel32.GetTickCount()


def taken_in_after(timestamp_ms: int, ticks_now_ms: int | None) -> float:
    if ticks_now_ms is None:
        return 0.0
    behind = (ticks_now_ms - timestamp_ms) % _TICKS_WRAP
    return behind / 1000 if behind <= TICKS_TRUSTED_UP_TO_MS else 0.0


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


def _typed_into(widget: QWidget | None) -> bool:
    return isinstance(widget, _TYPED_INTO) or (isinstance(widget, QComboBox)
                                                 and widget.isEditable())


def _key_named(event) -> str | None:
    if event.key() in _MODIFIER_KEYS:
        return None
    focus = QApplication.focusWidget()
    typed = event.text()
    if (_typed_into(focus) and typed and typed.isprintable()
            and not event.modifiers() & _COMMAND_KEYS):
        return None
    key = QKeySequence(event.keyCombination()).toString()
    return f"the key {key} in {named(focus)}" if focus is not None else f"the key {key}"


class PressTiming(QObject):
    def __init__(self, app: QCoreApplication, *, write: Callable[[str], None] = logger.info,
                 ticks: Callable[[], int] | None = None,
                 clock: Callable[[], float] = time.monotonic) -> None:
        super().__init__(app)
        self.record = PressRecord(clock=clock, write=write, after_a_minute=self._after_a_minute)
        self._ticks = ticks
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

    def anything_open(self) -> bool:
        return self.record.anything_open()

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
        ticks_now = self._ticks() if self._ticks is not None else None
        self.press(name, taken_in_after=taken_in_after(event.timestamp(), ticks_now))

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
                     clock: Callable[[], float] = time.monotonic) -> PressTiming:
    app = app or QCoreApplication.instance()
    timing = PressTiming(app, write=write, clock=clock,
                         ticks=_windows_ticks if sys.platform == "win32" else None)
    app.press_timing = timing
    logger.info("Late presses: each whose result is on screen more than %.1f s after it is "
                "written, %d a minute at most, and a minute that had one ends in a line summing "
                "them up", LATE_AFTER_S, LINES_A_MINUTE)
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
