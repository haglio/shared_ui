from __future__ import annotations

import pytest
from PySide6.QtCore import QRect, Qt, QTimer

from shared_ui.message_shape import HEARD_MARK, MESSAGE_TOP_MARGIN, WARNING, time_to_read_ms
from shared_ui.message_window import FOLLOW_EVERY_MS, MessageWindow

_FUNESTRA = QRect(2560, 0, 800, 600)
_FUNESTRAS_WINDOW = 4242
_LONG = ("an answer that runs on and on about every change it made to the prompt, "
         "far longer than any Funestra is wide")


class _Stacking:
    def __init__(self) -> None:
        self.asked: list[tuple[int, int]] = []

    def __call__(self, own: int, beneath: int) -> bool:
        self.asked.append((own, beneath))
        return True


@pytest.fixture
def stacking() -> _Stacking:
    return _Stacking()


@pytest.fixture
def message(qapp, stacking):
    message = MessageWindow(stack=stacking)
    yield message
    message.close()


def _follow(message: MessageWindow) -> QTimer:
    return message.findChild(QTimer, "follow")


def _once_read(message: MessageWindow) -> QTimer:
    return message.findChild(QTimer, "once read")


def test_the_message_is_a_window_of_its_own_that_windows_over_the_funestra_cover_too(message):
    assert message.isWindow()
    assert not message.windowFlags() & Qt.WindowType.WindowStaysOnTopHint


def test_the_message_takes_neither_the_keyboard_nor_a_click_from_the_funestra_beneath(message):
    assert message.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    assert message.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert message.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


def test_the_message_comes_up_across_the_top_of_the_funestra_in_the_middle(message):
    message.say_over(_FUNESTRA, "scene one")

    note = message.geometry()
    assert message.isVisible()
    assert note.top() == _FUNESTRA.top() + MESSAGE_TOP_MARGIN
    assert abs(note.center().x() - _FUNESTRA.center().x()) <= 1


@pytest.mark.parametrize("mark", ["", HEARD_MARK])
def test_a_message_too_long_for_the_funestra_is_elided_to_fit(message, mark):
    narrow = QRect(2560, 0, 400, 300)

    message.say_over(narrow, _LONG, mark=mark)

    assert (message.geometry().left() >= narrow.left() + MESSAGE_TOP_MARGIN,
            message.geometry().right() < narrow.right() - MESSAGE_TOP_MARGIN,
            "…" in message.text()) == (True, True, True)


def test_a_message_follows_its_funestra_when_the_funestra_widens(message):
    message.say_over(QRect(2560, 0, 400, 300), _LONG)

    message.reposition_over(QRect(2560, 0, 4000, 300))

    assert message.text() == _LONG


def test_a_message_that_fits_is_shown_whole(message):
    message.say_over(_FUNESTRA, "scene one")

    assert message.text() == "scene one"


def test_the_message_comes_up_stacked_directly_on_the_funestras_window(message, stacking):
    message.stay_above(_FUNESTRAS_WINDOW)

    message.say_over(_FUNESTRA, "scene one")

    assert stacking.asked == [(int(message.winId()), _FUNESTRAS_WINDOW)]


def test_the_message_follows_the_funestra_back_up_while_it_shows(message, stacking):
    message.stay_above(_FUNESTRAS_WINDOW)
    message.say_over(_FUNESTRA, "scene one")

    _follow(message).timeout.emit()

    assert (_follow(message).interval(), len(stacking.asked)) == (FOLLOW_EVERY_MS, 2)


def test_a_message_gone_from_the_screen_stops_following_the_funestra(message, stacking):
    message.stay_above(_FUNESTRAS_WINDOW)
    message.say_over(_FUNESTRA, "scene one")
    message.hide()
    stacking.asked.clear()

    _follow(message).timeout.emit()

    assert (stacking.asked, _follow(message).isActive()) == ([], False)


def test_before_the_funestra_names_its_window_the_message_is_stacked_onto_nothing(
        message, stacking):
    message.say_over(_FUNESTRA, "scene one")

    assert stacking.asked == []


def test_a_message_shut_down_is_off_the_screen(message):
    message.say_over(_FUNESTRA, "scene one")

    message.shutdown()

    assert not message.isVisible()


def test_a_message_wider_than_its_funestra_starts_at_the_funestras_left_edge(message):
    message.setMinimumWidth(400)

    message.say_over(QRect(100, 0, 120, 400), "scene one")

    assert message.x() == 100


_ELSEWHERE = QRect(0, 300, 800, 600)


@pytest.mark.parametrize("said", ["Videos only", "Including no other items, so this one stays "
                                                "up a while longer than a word or two would"])
def test_a_flashed_message_stays_up_as_long_as_its_words_take_to_read(message, said):
    message.flash_over(_FUNESTRA, said)

    assert (_once_read(message).interval(), _once_read(message).isActive()) == (
        time_to_read_ms(said), True)


def test_a_flashed_message_once_read_is_hidden(message):
    message.flash_over(_FUNESTRA, "Videos only")

    _once_read(message).timeout.emit()

    assert message.isHidden()


def test_a_message_that_stays_up_is_not_hidden_after_any_reading_time(message):
    message.stay_over(_FUNESTRA, "Request: no hat")

    assert (message.text(), _once_read(message).isActive()) == ("Request: no hat", False)


def test_a_message_flashed_over_one_that_stays_up_gives_way_back_to_it_once_read(
        message, stacking):
    message.stay_above(_FUNESTRAS_WINDOW)
    message.stay_over(_FUNESTRA, "working out no hat")
    message.stay_above(7)
    message.flash_over(_ELSEWHERE, "Videos only", kind=WARNING)

    _once_read(message).timeout.emit()

    assert (message.text(), message.isHidden(), message.y(), stacking.asked[-1][1]) == (
        "working out no hat", False, _FUNESTRA.y() + MESSAGE_TOP_MARGIN, _FUNESTRAS_WINDOW)


def test_the_end_of_a_message_that_stayed_up_takes_it_down(message):
    message.stay_over(_FUNESTRA, "working out no hat")

    message.stay_over(_FUNESTRA, "")

    assert message.isHidden()


def test_the_end_of_a_message_that_stayed_up_leaves_a_flash_still_being_read(message):
    message.stay_over(_FUNESTRA, "working out no hat")
    message.flash_over(_FUNESTRA, "Hat taken off")

    message.stay_over(_FUNESTRA, "")

    assert (message.text(), message.isHidden()) == ("Hat taken off", False)


def test_a_flash_read_after_the_message_that_stayed_up_ended_is_hidden_once_read(message):
    message.stay_over(_FUNESTRA, "working out no hat")
    message.stay_over(_FUNESTRA, "")
    message.flash_over(_FUNESTRA, "Hat taken off")

    _once_read(message).timeout.emit()

    assert message.isHidden()


def test_a_message_that_stays_up_follows_its_funestra_when_it_moves(message):
    message.stay_over(_FUNESTRA, "working out no hat")
    message.flash_over(_FUNESTRA, "Hat taken off")
    message.reposition_over(_ELSEWHERE)

    _once_read(message).timeout.emit()

    assert message.y() == _ELSEWHERE.y() + MESSAGE_TOP_MARGIN


def test_a_message_shut_down_stops_counting_its_reading_time(message):
    message.flash_over(_FUNESTRA, "Videos only")

    message.shutdown()

    assert not _once_read(message).isActive()
