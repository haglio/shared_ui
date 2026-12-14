"""The Qt binding deletes every QObject Python still owns as the QApplication's wrapper is
freed, walking its map of wrappers, and a deletion that makes enough new wrappers has the
map rebuilt under the walk: an access violation. So they are deleted here first."""

from __future__ import annotations

import gc
import logging
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager

import shiboken6
from PySide6.QtCore import QObject, Qt, QThread
from PySide6.QtWidgets import QApplication, QWidget

from shared_ui.app_wide_events import FamilyApplication
from shared_ui.gui_thread_collection import collect_cycles_on_the_gui_thread
from shared_ui.python_handover import asking_for_python_at_once
from shared_ui.tooltip_reach import dress_tooltips

_log = logging.getLogger(__name__)
_WINDOWS = (Qt.WindowType.Window, Qt.WindowType.Dialog)


@contextmanager
def application(argv: list[str]) -> Iterator[QApplication]:
    made_elsewhere = FamilyApplication.instance()
    if made_elsewhere is not None:
        yield made_elsewhere
        return
    app = FamilyApplication(argv)
    dress_tooltips(app)
    collection = collect_cycles_on_the_gui_thread(app)
    try:
        with asking_for_python_at_once():
            yield app
    finally:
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
