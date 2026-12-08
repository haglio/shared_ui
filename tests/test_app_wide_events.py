from __future__ import annotations

import sys
from contextlib import contextmanager

import pytest
import shiboken6
from app_support.threading_utils import wait_until
from PySide6.QtCore import QEvent, QObject, QPoint
from PySide6.QtGui import QHelpEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QLineEdit,
    QPushButton,
    QStyleFactory,
    QVBoxLayout,
    QWidget,
)

from shared_ui import app_wide_events
from shared_ui.app_wide_events import (
    FamilyApplication,
    asking_for_tooltips,
    kept_as_they_were,
    on_every,
    when_a_window_shows,
)


@pytest.fixture
def app(qapp):
    with kept_as_they_were(qapp):
        yield qapp


@pytest.fixture
def put_away():
    kept = []
    yield kept.append
    for each in kept:
        each.close()
        each.deleteLater()


@pytest.fixture
def window(app, put_away):
    shown = QWidget()
    QVBoxLayout(shown)
    put_away(shown)
    shown.show()
    shown.activateWindow()
    wait_until(shown.isActiveWindow, pump=QApplication.processEvents)
    return shown


def _press(window, key=Qt.Key.Key_F7) -> None:
    QTest.keyClick(window.windowHandle(), key)


def _hover(widget) -> None:
    at = QPoint(2, 2)
    with asking_for_tooltips():
        QApplication.sendEvent(widget, QHelpEvent(QEvent.Type.ToolTip, at, widget.mapToGlobal(at)))


def test_the_family_makes_its_own_application(qapp):
    assert isinstance(qapp, FamilyApplication)


def test_a_suite_whose_application_pytest_qt_makes_gets_the_familys(qapp_cls):
    assert qapp_cls is FamilyApplication


def test_a_handler_hears_every_event_of_its_type_and_no_other(window):
    heard = []
    on_every(QEvent.Type.KeyPress, lambda watched, event: heard.append((watched, event.type())) or False)

    _press(window)
    _hover(window)

    assert heard == [(window, QEvent.Type.KeyPress)]


def test_a_key_pressed_in_a_field_is_heard_before_the_field_takes_it(window):
    field = QLineEdit()
    window.layout().addWidget(field)
    field.setFocus()
    wait_until(field.hasFocus, pump=QApplication.processEvents)
    on_every(QEvent.Type.KeyPress, lambda _watched, event: event.key() == Qt.Key.Key_A)

    _press(window, Qt.Key.Key_A)
    _press(window, Qt.Key.Key_B)

    assert field.text() == "b"


def test_the_handler_added_last_is_asked_first_and_one_that_takes_the_event_ends_the_asking(window):
    asked = []
    on_every(QEvent.Type.KeyPress, lambda *_: asked.append("first") or False)
    on_every(QEvent.Type.KeyPress, lambda *_: asked.append("second") or True)

    _press(window)

    assert asked == ["second"]


def test_a_handler_added_again_keeps_its_place(window):
    asked = []

    def first(*_):
        asked.append("first")
        return False

    on_every(QEvent.Type.KeyPress, first)
    on_every(QEvent.Type.KeyPress, lambda *_: asked.append("second") or False)
    on_every(QEvent.Type.KeyPress, first)

    _press(window)

    assert asked == ["second", "first"]


def test_a_handler_taken_off_hears_nothing_more(window):
    heard = []
    take_off = on_every(QEvent.Type.KeyPress, lambda *_: heard.append("key") or False)

    take_off()
    _press(window)

    assert heard == []


def test_a_handler_may_take_itself_off_while_it_is_asked(window):
    asked = []
    take_off = []

    def once(*_):
        asked.append("once")
        take_off[0]()
        return False

    take_off.append(on_every(QEvent.Type.KeyPress, once))
    on_every(QEvent.Type.KeyPress, lambda *_: asked.append("other") or False)

    _press(window)
    _press(window)

    assert asked == ["other", "once", "other"]


def test_a_handler_goes_when_its_owner_does(window):
    heard = []
    owner = QObject()
    on_every(QEvent.Type.KeyPress, lambda *_: heard.append("key") or False, owner=owner)

    shiboken6.delete(owner)
    _press(window)

    assert heard == []


def test_an_event_about_an_object_already_gone_does_not_take_the_app_down(app):
    on_every(QEvent.Type.KeyPress, lambda *_: False)
    asks = next(child for child in app.hooks.children()
                if type(child).__module__ == "shared_ui.app_wide_events")
    doomed = QWidget()
    shiboken6.delete(doomed)

    assert asks.eventFilter(doomed, QEvent(QEvent.Type.KeyPress)) is False


def test_the_family_hears_only_key_presses_windows_shown_and_tooltips(app):
    with pytest.raises(ValueError, match="never Paint"):
        on_every(QEvent.Type.Paint, lambda *_: False)


def test_a_tooltip_handler_hears_the_tooltip_the_application_asks_for_once_the_pointer_rests(
        window):
    heard = []
    label = QLabel("rest on me")
    label.setToolTip("a tooltip")
    window.layout().addWidget(label)
    wait_until(label.isVisible, pump=QApplication.processEvents)
    on_every(QEvent.Type.ToolTip, lambda watched, _event: heard.append(watched) or False)

    QTest.mouseMove(label, QPoint(4, 4))
    QTest.mouseMove(label, QPoint(5, 5))

    wait_until(lambda: label in heard, pump=QApplication.processEvents)


def test_a_tooltip_handler_is_not_asked_outside_the_applications_asking(window):
    heard = []
    on_every(QEvent.Type.ToolTip, lambda watched, _event: heard.append(watched) or False)
    at = QPoint(2, 2)

    QApplication.sendEvent(window, QHelpEvent(QEvent.Type.ToolTip, at, window.mapToGlobal(at)))

    assert heard == []


def test_no_event_of_a_widget_inside_a_window_is_handed_to_python(window):
    on_every(QEvent.Type.KeyPress, lambda *_: False)
    on_every(QEvent.Type.ToolTip, lambda *_: False)
    when_a_window_shows(lambda _shown: None)
    inside = QLabel("inside")

    with _filters_asked_about() as asked_about:
        window.layout().addWidget(inside)
        inside.resize(300, 40)
        inside.setText("changed")
        inside.repaint()
        QApplication.processEvents()

    assert window in asked_about
    assert inside not in asked_about


@contextmanager
def _filters_asked_about():
    asked_about = []

    def heard(frame, what, _arg):
        if (what == "call" and frame.f_code.co_name == "eventFilter"
                and frame.f_globals.get("__name__") == app_wide_events.__name__):
            asked_about.append(frame.f_locals.get("watched"))

    sys.setprofile(heard)
    try:
        yield asked_about
    finally:
        sys.setprofile(None)


def test_a_window_shown_is_told_and_a_widget_inside_it_is_not(app, put_away):
    shown = []
    when_a_window_shows(shown.append)
    window = QLabel("window")
    put_away(window)
    inside = QLabel("inside", window)

    window.show()
    inside.hide()
    inside.show()

    assert shown == [window]


def test_a_window_put_inside_another_is_no_longer_told(app, put_away):
    shown = []
    when_a_window_shows(shown.append)
    outer = QLabel("outer")
    put_away(outer)
    once_a_window = QLabel("once a window")
    once_a_window.show()

    once_a_window.setParent(outer)
    outer.show()
    once_a_window.show()

    assert shown == [once_a_window, outer]


def test_the_same_act_told_of_windows_twice_is_told_once(app, put_away):
    shown = []
    when_a_window_shows(shown.append)
    when_a_window_shows(shown.append)
    window = QLabel("window")
    put_away(window)

    window.show()

    assert shown == [window]


def test_the_family_draws_as_qts_own_style_draws(unsheeted):
    drawn_by_the_family = QPushButton("press")
    drawn_by_qt = QPushButton("press")
    drawn_by_qt.setStyle(QStyleFactory.create(unsheeted.style().baseStyle().name()))

    assert drawn_by_the_family.grab().toImage() == drawn_by_qt.grab().toImage()


@pytest.fixture
def unsheeted(app):
    sheet = app.styleSheet()
    app.setStyleSheet("")
    yield app
    app.setStyleSheet(sheet)


def test_the_handlers_are_as_they_were_once_kept_as_they_were_ends(qapp, window):
    heard = []
    with kept_as_they_were(qapp):
        on_every(QEvent.Type.KeyPress, lambda *_: heard.append("key") or False)

    _press(window)

    assert heard == []
