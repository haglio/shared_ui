from __future__ import annotations

import pytest
from app_support.threading_utils import wait_until
from PySide6.QtCore import QEvent, QEventLoop, QObject, QPoint, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QMenu, QPushButton, QVBoxLayout, QWidget

from shared_ui import press_timing
from shared_ui.app_wide_events import kept_as_they_were
from shared_ui.press_timing import LINES_A_MINUTE, PressRecord, time_the_presses


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    return _Clock()


@pytest.fixture
def written():
    return []


@pytest.fixture
def record(clock, written):
    return PressRecord(clock=clock, wall=lambda: 1_765_700_000.25 + clock.now - 1000.0,
                       write=written.append, after_a_minute=lambda _then: None)


def test_a_press_answered_within_a_tenth_of_a_second_writes_nothing(record, clock, written):
    record.pressed("QPushButton in GenerateTab")
    clock.now += 0.09
    record.settled()

    assert written == []
    assert not record.anything_open()


def test_a_press_answered_late_writes_its_control_when_it_was_pressed_and_how_long(
        record, clock, written):
    record.pressed("QPushButton in GenerateTab")
    clock.now += 0.25
    record.settled()

    assert len(written) == 1
    assert written[0].startswith("Late press: QPushButton in GenerateTab, pressed at ")
    assert "its result was on screen 0.25 s later" in written[0]


def test_a_press_waits_for_what_its_handling_asked_for_until_that_is_shown_and_painted(
        record, clock, written):
    record.pressed("QPushButton in GenerateTab")
    redraw = record.waiting_for("the gallery's redraw")
    clock.now += 0.03
    record.settled()
    clock.now += 0.4
    record.settled()
    assert written == []
    assert record.anything_open()

    redraw.shown()
    clock.now += 0.02
    record.settled()

    assert len(written) == 1
    assert "its result was on screen 0.45 s later" in written[0]
    assert "handling it and painting took 0.03 s" in written[0]
    assert "then it waited for the gallery's redraw, shown 0.43 s after the press" in written[0]
    assert not record.anything_open()


def test_a_wait_asked_once_the_press_was_handled_holds_up_no_press(record, clock, written):
    record.pressed("QPushButton in GenerateTab")
    clock.now += 0.02
    record.settled()

    record.waiting_for("the gallery's redraw").shown()

    assert not record.anything_open()
    assert written == []


def test_a_result_drawn_at_the_press_is_not_held_up_by_what_is_asked_for_behind_it(
        record, clock, written):
    record.pressed("QPushButton in GenerateTab")
    record.waiting_for("the folder's look")
    record.result_drawn()
    record.waiting_for("the gallery's redraw")
    clock.now += 0.15
    record.settled()

    assert written[0].endswith("its result was on screen 0.15 s later")
    assert not record.anything_open()


def test_a_result_painted_at_the_press_is_not_held_up_by_work_done_before_the_window_waits(
        record, clock, written):
    record.pressed("QPushButton in GalleryPane")
    clock.now += 0.04
    record.result_drawn(painted=True)
    clock.now += 0.4
    record.settled()

    assert written == []
    assert not record.anything_open()


def test_a_result_painted_late_is_timed_to_when_it_was_painted(record, clock, written):
    record.pressed("QPushButton in GalleryPane")
    clock.now += 0.2
    record.result_drawn(painted=True)
    clock.now += 0.4
    record.settled()

    assert written[0].endswith("its result was on screen 0.20 s later")


def test_a_press_the_window_took_in_late_counts_from_when_it_was_pressed(record, clock, written):
    record.pressed("the key Ctrl+Z in GalleryPane", taken_in_after=0.3)
    clock.now += 0.01
    record.settled()

    assert "its result was on screen 0.31 s later" in written[0]
    assert "the window took it in 0.30 s after the press" in written[0]


def test_the_lines_of_a_minute_stop_at_a_cap_and_a_line_sums_the_minute_up(clock, written):
    minutes = []
    record = PressRecord(clock=clock, wall=lambda: 1_765_700_000.0, write=written.append,
                         after_a_minute=minutes.append)
    for each in range(LINES_A_MINUTE + 2):
        record.pressed(f"QPushButton {each}")
        clock.now += 0.2 + each / 100
        record.settled()

    assert len(written) == LINES_A_MINUTE
    assert len(minutes) == 1
    minutes[0]()
    assert written[-1] == (f"Late presses over 60 s: {LINES_A_MINUTE + 2}, 1.88 s in all, "
                           f"worst 0.27 s, 2 not written one by one: QPushButton 7 0.27, "
                           f"QPushButton 6 0.26")

    record.pressed("QPushButton again")
    clock.now += 0.2
    record.settled()
    assert len(minutes) == 2
    assert written[-1].startswith("Late press: QPushButton again")


def test_a_result_never_shown_is_written_a_minute_after_the_press(record, clock, written):
    record.pressed("QPushButton in GenerateTab")
    record.waiting_for("the gallery's redraw")
    clock.now += 0.02
    record.settled()
    clock.now += 60.0
    record.settled()

    assert written[-1].endswith("what it waited for, the gallery's redraw, was not on screen "
                                "60 s after the press")
    assert not record.anything_open()


def test_it_says_which_press_came_last_before_a_moment_and_when(record, clock):
    assert record.last_press_before(1_765_700_010.0) is None
    record.pressed("QPushButton in GenerateTab")
    clock.now += 2.0
    record.pressed("the key Delete", taken_in_after=0.5)

    assert record.last_press_before(1_765_700_001.0) == ("QPushButton in GenerateTab",
                                                         1_765_700_000.25)
    assert record.last_press_before(1_765_700_010.0) == ("the key Delete", 1_765_700_001.75)


def _pump() -> None:
    waited = []
    QTimer.singleShot(10, lambda: waited.append(True))
    while not waited:
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.WaitForMoreEvents)


class _Panel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        self.save = QPushButton("Save")
        self.save.setObjectName("save")
        self.typed = QLineEdit()
        layout.addWidget(self.save)
        layout.addWidget(self.typed)


@pytest.fixture
def since_the_stamp():
    return 0.0


@pytest.fixture
def timed(qapp, clock, since_the_stamp):
    written = []
    with kept_as_they_were(qapp):
        timing = time_the_presses(qapp, write=written.append, clock=clock,
                                  since_stamped=lambda _stamp: since_the_stamp)
        panel = _Panel()
        panel.show()
        panel.activateWindow()
        wait_until(panel.isActiveWindow, pump=QApplication.processEvents)
        yield panel, written
        timing.stop()
        panel.close()
        panel.deleteLater()


def _stalls(clock: _Clock):
    def stall(*_given) -> None:
        clock.now += 0.15
    return stall


class _SlowRelease(QObject):
    def __init__(self, clock: _Clock) -> None:
        super().__init__()
        self._stall = _stalls(clock)

    def eventFilter(self, _watched: QObject, event: QEvent) -> bool:  # noqa: N802 -- Qt's name
        if event.type() == QEvent.Type.MouseButtonRelease:
            self._stall()
        return False


def _click(widget: QWidget) -> None:
    window = widget.window()
    QTest.mouseClick(window.windowHandle(), Qt.MouseButton.LeftButton,
                     pos=widget.mapTo(window, widget.rect().center()))


def test_a_click_whose_handling_stalls_the_window_is_written_with_the_buttons_name(timed, clock):
    panel, written = timed
    panel.save.clicked.connect(_stalls(clock))

    _click(panel.save)
    wait_until(lambda: written, pump=_pump)

    assert written[0].startswith("Late press: QPushButton save in _Panel, pressed at ")


def test_a_quick_click_writes_nothing(timed):
    panel, written = timed

    _click(panel.save)
    wait_until(lambda: not press_timing.the_press_timing().anything_open(), pump=_pump)

    assert written == []


def test_a_key_is_written_by_its_name(timed, clock):
    panel, written = timed
    panel.typed.setFocus()
    panel.typed.returnPressed.connect(_stalls(clock))

    QTest.keyClick(panel.windowHandle(), Qt.Key.Key_Return)
    wait_until(lambda: written, pump=_pump)

    assert written[0].startswith("Late press: the key Return in QLineEdit in _Panel, pressed at ")


def test_a_letter_typed_into_a_text_box_is_never_written(timed, clock):
    panel, written = timed
    panel.typed.setFocus()
    panel.typed.textChanged.connect(_stalls(clock))

    QTest.keyClick(panel.windowHandle(), Qt.Key.Key_Q)
    for _ in range(20):
        _pump()

    assert panel.typed.text() == "q"
    assert written == []


def test_a_menu_entry_is_written_by_its_place_in_the_menu(timed, clock):
    panel, written = timed
    menu = QMenu(panel)
    menu.addAction("First")
    menu.addAction("Second")
    slow = _SlowRelease(clock)
    menu.installEventFilter(slow)
    menu.popup(panel.mapToGlobal(QPoint(0, 0)))
    wait_until(menu.isVisible, pump=_pump)

    QTest.mouseRelease(menu.windowHandle(), Qt.MouseButton.LeftButton,
                       pos=menu.actionGeometry(menu.actions()[1]).center())
    wait_until(lambda: written, pump=_pump)

    assert written[0].startswith("Late press: entry 2 of QMenu in _Panel, pressed at ")


def test_a_press_waits_for_what_its_handling_says_it_waits_for(timed, clock):
    panel, written = timed
    waits = []
    panel.save.clicked.connect(lambda: waits.append(press_timing.waiting_for("the redraw")))

    _click(panel.save)
    wait_until(lambda: waits, pump=_pump)
    for _ in range(5):
        _pump()
    assert written == []
    clock.now += 0.15
    waits[0].shown()
    wait_until(lambda: written, pump=_pump)

    assert "then it waited for the redraw" in written[0]


def test_a_spoken_command_is_timed_like_a_click(timed, clock):
    _panel, written = timed

    press_timing.pressed("the spoken command PLAY")
    clock.now += 0.15
    wait_until(lambda: written, pump=_pump)

    assert written[0].startswith("Late press: the spoken command PLAY, pressed at ")


def test_a_press_is_timed_off_windows_own_stamp_unless_told_otherwise(qapp, clock):
    written = []
    with kept_as_they_were(qapp):
        timing = time_the_presses(qapp, write=written.append, clock=clock)
        button = QPushButton()
        button.show()
        button.clicked.connect(_stalls(clock))
        _click(button)
        wait_until(lambda: written, pump=_pump)
        timing.stop()
        button.close()
        button.deleteLater()

    assert written[0].startswith("Late press: QPushButton, pressed at ")


def test_nothing_is_timed_where_the_presses_are_not_timed(qapp):
    assert press_timing.the_press_timing(qapp) is None
    press_timing.pressed("the spoken command PLAY")
    press_timing.waiting_for("the redraw").shown()
    press_timing.result_drawn()


def test_a_press_says_its_result_is_drawn_through_the_apps_own_timing(timed, clock):
    panel, written = timed
    handled = []

    def painted_then_slow():
        press_timing.result_drawn(painted=True)
        clock.now += 0.4
        handled.append(True)
    panel.save.clicked.connect(painted_then_slow)

    _click(panel.save)
    wait_until(lambda: handled and not press_timing.the_press_timing().anything_open(), pump=_pump)

    assert written == []


@pytest.mark.parametrize(("since_the_stamp", "said"), [
    (0.25, "the window took it in 0.25 s after the press"),
    (900.0, "its result was on screen 0.15 s later"),
])
def test_a_press_counts_from_windows_stamp_on_it_unless_that_is_too_long_ago_to_be_true(
        timed, clock, said):
    panel, written = timed
    panel.save.clicked.connect(_stalls(clock))

    _click(panel.save)
    wait_until(lambda: written, pump=_pump)

    assert said in written[0]


def test_work_left_to_background_turns_is_not_counted_in_the_press_that_started_it(timed, clock):
    panel, written = timed
    turns = []

    def a_turn() -> None:
        press_timing.a_background_turn_begins()
        clock.now += 0.15
        turns.append(True)
        if len(turns) < 4:
            QTimer.singleShot(0, a_turn)

    panel.save.clicked.connect(lambda: QTimer.singleShot(0, a_turn))

    _click(panel.save)
    wait_until(lambda: len(turns) == 4 and not press_timing.the_press_timing().anything_open(),
               pump=_pump)

    assert written == []
