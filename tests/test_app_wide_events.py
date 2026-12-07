from __future__ import annotations

import pytest
import shiboken6
from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtGui import QKeyEvent, Qt
from PySide6.QtWidgets import QApplication, QLabel

from shared_ui.app_wide_events import (
    FamilyApplication,
    kept_as_they_were,
    on_every,
    when_a_window_shows,
)
from shared_ui.testing import hover


@pytest.fixture
def app(qapp):
    with kept_as_they_were(qapp):
        yield qapp


def _press(widget) -> bool:
    return QApplication.sendEvent(widget, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F7,
                                                    Qt.KeyboardModifier.NoModifier))


def test_the_family_makes_its_own_application(qapp):
    assert isinstance(qapp, FamilyApplication)


def test_a_suite_whose_application_pytest_qt_makes_gets_the_familys(qapp_cls):
    assert qapp_cls is FamilyApplication


def test_a_handler_hears_every_event_of_its_type_and_no_other(app):
    heard = []
    on_every(QEvent.Type.KeyPress, lambda watched, event: heard.append((watched, event.type())) or False)
    label = QLabel()

    _press(label)
    hover(label)

    assert heard == [(label, QEvent.Type.KeyPress)]


def test_the_handler_added_last_is_asked_first_and_one_that_takes_the_event_ends_the_asking(app):
    asked = []
    on_every(QEvent.Type.KeyPress, lambda *_: asked.append("first") or False)
    on_every(QEvent.Type.KeyPress, lambda *_: asked.append("second") or True)

    _press(QLabel())

    assert asked == ["second"]


def test_a_handler_added_again_keeps_its_place(app):
    asked = []

    def first(*_):
        asked.append("first")
        return False

    on_every(QEvent.Type.KeyPress, first)
    on_every(QEvent.Type.KeyPress, lambda *_: asked.append("second") or False)
    on_every(QEvent.Type.KeyPress, first)

    _press(QLabel())

    assert asked == ["second", "first"]


def test_a_handler_taken_off_hears_nothing_more(app):
    heard = []
    take_off = on_every(QEvent.Type.KeyPress, lambda *_: heard.append("key") or False)

    take_off()
    _press(QLabel())

    assert heard == []


def test_a_handler_may_take_itself_off_while_it_is_asked(app):
    asked = []
    take_off = []

    def once(*_):
        asked.append("once")
        take_off[0]()
        return False

    take_off.append(on_every(QEvent.Type.KeyPress, once))
    on_every(QEvent.Type.KeyPress, lambda *_: asked.append("other") or False)

    _press(QLabel())
    _press(QLabel())

    assert asked == ["other", "once", "other"]


def test_a_handler_goes_when_its_owner_does(app):
    heard = []
    owner = QObject()
    on_every(QEvent.Type.KeyPress, lambda *_: heard.append("key") or False, owner=owner)

    shiboken6.delete(owner)
    _press(QLabel())

    assert heard == []


def test_an_event_about_an_object_already_gone_does_not_take_the_app_down(app):
    on_every(QEvent.Type.Timer, lambda *_: False)
    one = next(child for child in app.children()
               if type(child).__module__ == "shared_ui.app_wide_events")
    doomed = QTimer()
    shiboken6.delete(doomed)

    assert one.eventFilter(doomed, QEvent(QEvent.Type.Timer)) is False


def test_every_handler_of_the_application_is_asked_through_one_filter(app):
    on_every(QEvent.Type.KeyPress, lambda *_: False)
    on_every(QEvent.Type.ToolTip, lambda *_: False)
    when_a_window_shows(lambda _window: None)

    filters = [child for child in app.children()
               if type(child).__module__ == "shared_ui.app_wide_events"]

    assert len(filters) == 1


def test_a_window_shown_is_told_and_a_widget_inside_it_is_not(app):
    shown = []
    when_a_window_shows(shown.append)
    window = QLabel("window")
    inside = QLabel("inside", window)

    window.show()
    inside.hide()
    inside.show()

    assert shown == [window]
    window.close()


def test_the_same_act_told_of_windows_twice_is_told_once(app):
    shown = []
    when_a_window_shows(shown.append)
    when_a_window_shows(shown.append)
    window = QLabel("window")

    window.show()

    assert shown == [window]
    window.close()


def test_the_handlers_are_as_they_were_once_kept_as_they_were_ends(qapp):
    heard = []
    with kept_as_they_were(qapp):
        on_every(QEvent.Type.KeyPress, lambda *_: heard.append("key") or False)

    _press(QLabel())

    assert heard == []

