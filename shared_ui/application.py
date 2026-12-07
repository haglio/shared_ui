"""The Qt binding deletes every QObject Python still owns as the QApplication's wrapper is
freed, walking its map of wrappers, and a deletion that makes enough new wrappers has the
map rebuilt under the walk: an access violation. So they are deleted here first."""

from __future__ import annotations

import gc
import logging
import sys
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager

import shiboken6
from PySide6.QtCore import QObject, Qt, QThread
from PySide6.QtWidgets import QApplication, QWidget

from shared_ui.app_wide_events import FamilyApplication
from shared_ui.gui_thread_collection import collect_cycles_on_the_gui_thread
from shared_ui.tooltip_reach import dress_tooltips

_log = logging.getLogger(__name__)
_WINDOWS = (Qt.WindowType.Window, Qt.WindowType.Dialog)

# Windows times a wait in whole milliseconds, a tick of 15.6 ms unless a program asks for finer,
# and Python rounds a wait under one millisecond down to none. A thread wanting Python back
# from a computing thread waits one switch interval before it asks, so under a millisecond it
# asks at once, where Python's own 5 ms costs the window a tick for every file look or Qt call.
_ASKS_FOR_PYTHON_AT_ONCE_S = 0.0005


@contextmanager
def application(argv: list[str]) -> Iterator[QApplication]:
    made_elsewhere = FamilyApplication.instance()
    if made_elsewhere is not None:
        yield made_elsewhere
        return
    app = FamilyApplication(argv)
    dress_tooltips(app)
    collection = collect_cycles_on_the_gui_thread(app)
    handed_over_every = sys.getswitchinterval()
    sys.setswitchinterval(_ASKS_FOR_PYTHON_AT_ONCE_S)
    try:
        yield app
    finally:
        sys.setswitchinterval(handed_over_every)
        collection.stop()
        delete_what_python_still_owns(app)


def the_windows_shown() -> list[QWidget]:
    return [window for window in QApplication.topLevelWidgets()
            if window.isVisible() and window.windowType() in _WINDOWS]


def close_the_windows_it_opened(main: QWidget) -> None:
    for window in QApplication.topLevelWidgets():
        if window is not main and window.isVisible():
            window.close()


def delete_what_python_still_owns(
        app: QApplication, *, candidates: Callable[[], Iterable[object]] = gc.get_objects) -> None:
    owned = [found for found in candidates() if _python_owns(found) and found is not app]
    deleted = 0
    for found in sorted(owned, key=_windows_first):
        if _python_owns(found):
            shiboken6.delete(found)
            deleted += 1
    _log.info("Deleted %d object(s) Python still owned, before the application went", deleted)


def _python_owns(found: object) -> bool:
    try:
        if not isinstance(found, QObject):
            return False
    except ReferenceError:
        return False
    return (shiboken6.isValid(found) and shiboken6.ownedByPython(found)
            and not (isinstance(found, QThread) and found.isRunning()))


def _windows_first(found: QObject) -> bool:
    return not isinstance(found, QWidget)
