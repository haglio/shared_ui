"""Qt asks every filter installed on the application about every event of every object, and a
filter written in Python is a call into Python each time, so the family's application-wide
handlers all share one filter."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from PySide6.QtCore import QCoreApplication, QEvent, QObject
from PySide6.QtWidgets import QApplication, QWidget

__all__ = ["FamilyApplication", "Handler", "asking_for_tooltips", "kept_as_they_were", "on_every",
           "when_a_window_shows"]

Handler = Callable[[QObject, QEvent], bool]


class FamilyApplication(QApplication):
    pass


class _OneFilter(QObject):
    def __init__(self, app: QCoreApplication) -> None:
        super().__init__(app)
        self.handlers: dict[QEvent.Type, tuple[Handler, ...]] = {}
        app.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 -- Qt's name
        # Qt hands an application-wide filter events for objects being destroyed;
        # the base class's answer for one dereferences a freed C++ pointer and aborts.
        return any(handler(watched, event) for handler in self.handlers.get(event.type(), ()))

    def add(self, event_type: QEvent.Type, handler: Handler) -> None:
        held = self.handlers.get(event_type, ())
        if handler not in held:
            self.handlers[event_type] = (handler, *held)

    def take_off(self, event_type: QEvent.Type, handler: Handler) -> None:
        held = tuple(each for each in self.handlers.get(event_type, ()) if each != handler)
        if held:
            self.handlers[event_type] = held
        else:
            self.handlers.pop(event_type, None)


def _the_filter(app: QCoreApplication | None) -> _OneFilter:
    app = app or QCoreApplication.instance()
    found = app.findChild(_OneFilter)
    return found if found is not None else _OneFilter(app)


def on_every(event_type: QEvent.Type, handler: Handler, app: QCoreApplication | None = None,
             *, owner: QObject | None = None) -> Callable[[], None]:
    """Asks the handler added last first, as Qt asks the filter installed last."""
    one = _the_filter(app)
    one.add(event_type, handler)

    def take_off() -> None:
        one.take_off(event_type, handler)

    if owner is not None:
        owner.destroyed.connect(take_off)
    return take_off


@dataclass(frozen=True)
class _WhenAWindowShows:
    act: Callable[[QWidget], None]

    def __call__(self, watched: QObject, _event: QEvent) -> bool:
        if isinstance(watched, QWidget) and watched.isWindow():
            self.act(watched)
        return False


def when_a_window_shows(act: Callable[[QWidget], None], app: QCoreApplication | None = None,
                        *, owner: QObject | None = None) -> Callable[[], None]:
    """Qt sends Show before it maps the window, so before Windows makes its taskbar button."""
    return on_every(QEvent.Type.Show, _WhenAWindowShows(act), app, owner=owner)


@contextmanager
def asking_for_tooltips(_app: QCoreApplication | None = None) -> Iterator[None]:
    yield


@contextmanager
def kept_as_they_were(app: QCoreApplication | None = None) -> Iterator[None]:
    before = app or QCoreApplication.instance()
    kept = {} if before is None else dict(_the_filter(before).handlers)
    try:
        yield
    finally:
        after = app or QCoreApplication.instance()
        if after is not None:
            one = _the_filter(after)
            one.handlers.clear()
            one.handlers.update(kept)
