from __future__ import annotations

from app_support.copied import CHECK_MARK_SHOWN_MS
from PySide6.QtCore import QSize, QTimer
from PySide6.QtWidgets import QPushButton

from shared_ui.colors import TEXT_SECONDARY
from shared_ui.copied import show_the_check_mark
from shared_ui.icons import icon_pixmap, qt_icon


def _looks(button: QPushButton) -> bytes:
    return bytes(button.icon().pixmap(button.iconSize()).toImage().constBits())


def _check_mark(button: QPushButton) -> bytes:
    return bytes(icon_pixmap("check", button.iconSize().width(), TEXT_SECONDARY).toImage().constBits())


def _an_icon_button() -> QPushButton:
    button = QPushButton()
    button.setIconSize(QSize(14, 14))
    button.setIcon(qt_icon("copy", color=TEXT_SECONDARY, size=14))
    return button


def test_a_copy_button_wears_the_check_mark_for_about_a_second_and_then_its_own_icon_again():
    button = _an_icon_button()
    before = _looks(button)

    show_the_check_mark(button, color=TEXT_SECONDARY)
    while_shown = _looks(button)
    back, = button.findChildren(QTimer)
    interval = back.interval()
    back.timeout.emit()

    assert (while_shown, _looks(button), interval) == (_check_mark(button), before, CHECK_MARK_SHOWN_MS)


def test_a_button_with_words_shows_the_check_mark_alone_and_then_its_words_again():
    button = QPushButton("Copy error message")

    show_the_check_mark(button, color=TEXT_SECONDARY)
    said = button.text()
    marked = _looks(button) == _check_mark(button)
    button.findChildren(QTimer)[0].timeout.emit()

    assert (said, marked, button.text(), button.icon().isNull()) == ("", True, "Copy error message", True)


def test_a_second_press_while_the_check_mark_shows_keeps_it_a_second_longer_and_still_goes_back():
    button = _an_icon_button()
    before = _looks(button)

    show_the_check_mark(button, color=TEXT_SECONDARY)
    show_the_check_mark(button, color=TEXT_SECONDARY)
    timers = button.findChildren(QTimer)
    timers[0].timeout.emit()

    assert (len(timers), _looks(button)) == (1, before)


def test_a_check_mark_put_back_early_leaves_no_timer_to_fire_on_the_button_later():
    button = _an_icon_button()

    show_the_check_mark(button, color=TEXT_SECONDARY)
    back, = button.findChildren(QTimer)
    back.timeout.emit()

    assert not back.isActive()
