"""Qt asks a filter put on the application about every event of every object, and a filter
written in Python is a call into Python each time. So the family's handlers are asked only where
their events arrive: on a window's own events, on the focus widget's, and on the application's
only while it asks a widget for its tooltip."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import shiboken6
from PySide6.QtCore import QCoreApplication, QEvent, QObject
from PySide6.QtWidgets import QApplication, QProxyStyle, QWidget

__all__ = ["FamilyApplication", "Handler", "asking_for_tooltips", "kept_as_they_were", "on_every",
           "when_a_window_shows"]

Handler = Callable[[QObject, QEvent], bool]
_KEY = QEvent.Type.KeyPress
_SHOWN = QEvent.Type.Show
_TOOLTIP = QEvent.Type.ToolTip


class _Asks(QObject):
    def __init__(self, hooks: _Hooks, *kinds: QEvent.Type) -> None:
        super().__init__(hooks)
        self._handlers = hooks.handlers
        self._kinds = frozenset(kinds)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 -- Qt's name
        # Qt hands a filter events of objects being destroyed; the base class's answer for one
        # dereferences a freed C++ pointer and aborts.
        kind = event.type()
        if kind not in self._kinds:
            return False
        return any(handler(watched, event) for handler in self._handlers.get(kind, ()))


class _AsksAWindow(_Asks):
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 -- Qt's name
        if event.type() == QEvent.Type.ParentChange and not watched.isWindow():
            watched.removeEventFilter(self)
            return False
        return super().eventFilter(watched, event)


class _FindsTheWindows(QProxyStyle):
    # Qt polishes a widget once, so one made a window after it was first drawn is found only if a
    # style sheet makes Qt polish it again; no app makes one that way.
    def __init__(self, windows: _AsksAWindow) -> None:
        super().__init__(QApplication.style().name())
        self._windows = windows

    def polish(self, *what):
        if isinstance(what[0], QWidget) and what[0].isWindow():
            what[0].installEventFilter(self._windows)
        return super().polish(*what)


class _Hooks(QObject):
    def __init__(self, app: QApplication) -> None:
        super().__init__(app)
        self.handlers: dict[QEvent.Type, tuple[Handler, ...]] = {}
        self._windows = _AsksAWindow(self, _KEY, _SHOWN)
        self._focus = _Asks(self, _KEY)
        self._tooltips = _Asks(self, _TOOLTIP)
        self._focused: QWidget | None = None
        self._asking_for_tooltips = False
        app.setStyle(_FindsTheWindows(self._windows))
        app.focusChanged.connect(self._follow_the_focus)

    def add(self, event_type: QEvent.Type, handler: Handler) -> None:
        held = self.handlers.get(event_type, ())
        if handler not in held:
            self.handlers[event_type] = (handler, *held)
        self._follow_the_focus()

    def take_off(self, event_type: QEvent.Type, handler: Handler) -> None:
        held = tuple(each for each in self.handlers.get(event_type, ()) if each != handler)
        if held:
            self.handlers[event_type] = held
        else:
            self.handlers.pop(event_type, None)
        self._follow_the_focus()

    def put_back(self, kept: dict[QEvent.Type, tuple[Handler, ...]]) -> None:
        self.handlers.clear()
        self.handlers.update(kept)
        self._follow_the_focus()

    def _follow_the_focus(self, *_moved) -> None:
        focus = QApplication.focusWidget() if _KEY in self.handlers else None
        wanted = None if focus is None or focus.isWindow() else focus
        if wanted is self._focused:
            return
        if self._focused is not None and shiboken6.isValid(self._focused):
            self._focused.removeEventFilter(self._focus)
        if wanted is not None:
            wanted.installEventFilter(self._focus)
        self._focused = wanted

    @contextmanager
    def asking_for_tooltips(self) -> Iterator[None]:
        if self._asking_for_tooltips or _TOOLTIP not in self.handlers:
            yield
            return
        self._asking_for_tooltips = True
        self.parent().installEventFilter(self._tooltips)
        try:
            yield
        finally:
            self.parent().removeEventFilter(self._tooltips)
            self._asking_for_tooltips = False


class FamilyApplication(QApplication):
    def __init__(self, argv: list[str]) -> None:
        super().__init__(argv)
        self.hooks = _Hooks(self)

    def event(self, event: QEvent) -> bool:
        # Qt sends a widget its ToolTip from the application's own timer.
        if event.type() == QEvent.Type.Timer:
            with self.hooks.asking_for_tooltips():
                return super().event(event)
        return super().event(event)


def _the_hooks(app: QCoreApplication | None) -> _Hooks:
    app = app or QCoreApplication.instance()
    if not isinstance(app, FamilyApplication):
        raise TypeError("The family's handlers need the family's application: make it with "
                        "shared_ui.gui_thread_collection.the_application or "
                        "shared_ui.application.application.")
    return app.hooks


def on_every(event_type: QEvent.Type, handler: Handler, app: QCoreApplication | None = None,
             *, owner: QObject | None = None) -> Callable[[], None]:
    """Asks the handler added last first, as Qt asks the filter installed last."""
    if event_type not in (_KEY, _SHOWN, _TOOLTIP):
        raise ValueError(f"The family's handlers hear key presses, windows shown and tooltips, "
                         f"never {event_type.name}.")
    hooks = _the_hooks(app)
    hooks.add(event_type, handler)

    def take_off() -> None:
        hooks.take_off(event_type, handler)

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
    return on_every(_SHOWN, _WhenAWindowShows(act), app, owner=owner)


@contextmanager
def asking_for_tooltips(app: QCoreApplication | None = None) -> Iterator[None]:
    with _the_hooks(app).asking_for_tooltips():
        yield


@contextmanager
def kept_as_they_were(app: QCoreApplication | None = None) -> Iterator[None]:
    hooks = _the_hooks(app)
    kept = dict(hooks.handlers)
    try:
        yield
    finally:
        hooks.put_back(kept)
