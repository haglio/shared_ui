from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import textwrap
import threading
import weakref
from pathlib import Path

import shiboken6
from PySide6.QtCore import QObject, Qt, QThread
from PySide6.QtWidgets import QWidget

from shared_ui import application as application_module
from shared_ui.application import (
    application,
    close_the_windows_it_opened,
    delete_what_python_still_owns,
    the_windows_shown,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_a_close_leaves_the_bindings_own_cleanup_nothing_to_delete():
    child = textwrap.dedent("""
        import gc, json, sys
        import shiboken6
        from PySide6.QtCore import QCoreApplication, QObject
        from PySide6.QtWidgets import QWidget
        from shared_ui.application import application

        kept = []

        def owned():
            count = 0
            for found in gc.get_objects():
                try:
                    if isinstance(found, QObject) and not isinstance(found, QCoreApplication):
                        count += shiboken6.isValid(found) and shiboken6.ownedByPython(found)
                except ReferenceError:
                    pass
            return count

        with application(sys.argv[:1]):
            kept.append(QWidget())
        print(json.dumps([owned()]), flush=True)
    """)
    ran = subprocess.run([sys.executable, "-c", child], cwd=REPO_ROOT, timeout=120,
                         env=os.environ | {"QT_QPA_PLATFORM": "offscreen"},
                         capture_output=True, encoding="utf-8", errors="replace",
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False)

    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert json.loads(ran.stdout.splitlines()[-1]) == [0]


def test_an_application_made_elsewhere_is_handed_through_and_left_alone(qapp):
    window = QWidget()

    with application([]) as app:
        assert app is qapp

    assert shiboken6.isValid(window)


def test_an_application_made_here_has_what_python_owns_deleted_as_the_block_ends(monkeypatch):
    made, deleted_for = [], []

    class _NoApplicationYet:
        @staticmethod
        def instance():
            return None

        def __init__(self, argv):
            made.append(argv)

    monkeypatch.setattr(application_module, "QApplication", _NoApplicationYet)
    monkeypatch.setattr(application_module, "delete_what_python_still_owns", deleted_for.append)
    monkeypatch.setattr(application_module, "dress_tooltips", lambda _app: None)
    monkeypatch.setattr(application_module, "collect_cycles_on_the_gui_thread",
                        lambda _app: _CollectionStandIn([], _app))

    with application(["an app"]) as app:
        assert deleted_for == []

    assert made == [["an app"]]
    assert deleted_for == [app]


def test_an_application_made_here_has_its_tooltips_dressed(monkeypatch):
    dressed = []

    class _NoApplicationYet:
        @staticmethod
        def instance():
            return None

        def __init__(self, argv):
            pass

    monkeypatch.setattr(application_module, "QApplication", _NoApplicationYet)
    monkeypatch.setattr(application_module, "delete_what_python_still_owns", lambda _app: None)
    monkeypatch.setattr(application_module, "dress_tooltips", dressed.append)
    monkeypatch.setattr(application_module, "collect_cycles_on_the_gui_thread",
                        lambda _app: _CollectionStandIn([], _app))

    with application(["an app"]) as app:
        assert dressed == [app]


class _CollectionStandIn:
    def __init__(self, made_for, app):
        made_for.append(app)
        self.stopped = False

    def stop(self):
        self.stopped = True


def test_an_application_made_here_collects_cycles_on_its_gui_thread_until_the_block_ends(
        monkeypatch):
    made_for, collections = [], []

    class _NoApplicationYet:
        @staticmethod
        def instance():
            return None

        def __init__(self, argv):
            pass

    def collect(app):
        collections.append(_CollectionStandIn(made_for, app))
        return collections[-1]

    monkeypatch.setattr(application_module, "QApplication", _NoApplicationYet)
    monkeypatch.setattr(application_module, "delete_what_python_still_owns", lambda _app: None)
    monkeypatch.setattr(application_module, "dress_tooltips", lambda _app: None)
    monkeypatch.setattr(application_module, "collect_cycles_on_the_gui_thread", collect)

    with application(["an app"]) as app:
        assert made_for == [app]
        assert not collections[0].stopped

    assert collections[0].stopped


def test_what_is_no_qt_object_is_passed_over(qapp):
    window = QWidget()

    delete_what_python_still_owns(qapp, candidates=lambda: [object(), "a word", window])

    assert not shiboken6.isValid(window)


class _Gone:
    pass


def test_a_weak_proxy_whose_object_is_gone_is_passed_over(qapp):
    gone = _Gone()
    proxy = weakref.proxy(gone)
    del gone
    window = QWidget()

    delete_what_python_still_owns(qapp, candidates=lambda: [proxy, window])

    assert not shiboken6.isValid(window)


class _StillRunning(QThread):
    def isRunning(self) -> bool:  # noqa: N802 - Qt's name
        return True


def test_a_thread_still_running_is_left_running(qapp):
    thread = _StillRunning()

    delete_what_python_still_owns(qapp, candidates=lambda: [thread])

    assert shiboken6.isValid(thread)


def test_the_windows_go_before_what_they_were_using(qapp):
    used = QObject()
    window = QWidget()
    still_there = []
    window.destroyed.connect(lambda: still_there.append(shiboken6.isValid(used)))

    delete_what_python_still_owns(qapp, candidates=lambda: [used, window])

    assert still_there == [True]


def test_what_went_with_an_earlier_deletion_is_passed_over(qapp):
    window = QWidget()
    taken_along = QObject()
    window.destroyed.connect(lambda: shiboken6.delete(taken_along))

    delete_what_python_still_owns(qapp, candidates=lambda: [window, taken_along])

    assert not shiboken6.isValid(taken_along)


def test_what_qt_owns_is_left_to_its_parent(qapp):
    window = QWidget()
    child = QWidget(window)

    delete_what_python_still_owns(qapp, candidates=lambda: [child])

    assert shiboken6.isValid(child)


def test_the_application_itself_is_left_alone(qapp):
    delete_what_python_still_owns(qapp, candidates=lambda: [qapp])

    assert shiboken6.isValid(qapp)


def test_the_log_says_how_many_it_deleted(qapp, caplog):
    windows = [QWidget(), QWidget()]

    with caplog.at_level(logging.INFO, logger="shared_ui.application"):
        delete_what_python_still_owns(qapp, candidates=lambda: windows)

    assert "Deleted 2 object(s) Python still owned" in caplog.text


def test_the_windows_a_main_window_opened_close_with_it():
    main, opened = QWidget(), QWidget()
    main.show()
    opened.show()

    close_the_windows_it_opened(main)

    assert not opened.isVisible()
    assert main.isVisible()
    shiboken6.delete(opened)
    shiboken6.delete(main)


def test_the_windows_shown_are_its_visible_windows_and_dialogs_never_its_tool_windows(qapp):
    window, tool, hidden = QWidget(), QWidget(None, Qt.WindowType.Tool), QWidget()
    window.show()
    tool.show()
    try:
        shown = the_windows_shown()
    finally:
        for each in (window, tool, hidden):
            each.close()
            each.deleteLater()

    assert window in shown
    assert tool not in shown
    assert hidden not in shown


def _made_here(monkeypatch):
    class _NoApplicationYet:
        @staticmethod
        def instance():
            return None

        def __init__(self, argv):
            pass

    monkeypatch.setattr(application_module, "QApplication", _NoApplicationYet)
    monkeypatch.setattr(application_module, "delete_what_python_still_owns", lambda _app: None)
    monkeypatch.setattr(application_module, "dress_tooltips", lambda _app: None)
    monkeypatch.setattr(application_module, "collect_cycles_on_the_gui_thread",
                        lambda _app: _CollectionStandIn([], _app))


def _steps_another_thread_computes_per_file_look(looks: int) -> float:
    stop = threading.Event()
    steps = [0]

    def compute():
        while not stop.is_set():
            steps[0] += 1

    computing = threading.Thread(target=compute, daemon=True)
    computing.start()
    try:
        for _ in range(looks):
            os.stat(__file__)
        return steps[0] / looks
    finally:
        stop.set()
        computing.join()


STEPS_OF_A_WINDOW_LEFT_WAITING = 20_000


def test_a_file_look_on_the_window_thread_waits_on_no_other_thread_of_the_program(monkeypatch):
    _made_here(monkeypatch)

    with application(["an app"]):
        steps = _steps_another_thread_computes_per_file_look(100)

    assert steps < STEPS_OF_A_WINDOW_LEFT_WAITING


def test_the_program_hands_python_between_threads_as_before_once_the_application_ends(
        monkeypatch):
    _made_here(monkeypatch)
    before = sys.getswitchinterval()

    with application(["an app"]):
        pass

    assert sys.getswitchinterval() == before
