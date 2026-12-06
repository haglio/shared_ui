from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox, QWidget

from shared_ui.asking import asked, asked_at, placed_at, yes_or_no
from shared_ui.testing import Asked, questions_answered


@pytest.fixture
def box(qapp):
    shown = yes_or_no(None, "Close It", "Are you sure?")
    shown.show()
    qapp.processEvents()
    yield shown
    shown.close()
    shown.deleteLater()


def test_enter_answers_yes(box):
    QTest.keyClick(box, Qt.Key.Key_Return)

    assert box.clickedButton() is box.button(QMessageBox.StandardButton.Yes)


def test_the_yes_button_is_the_default(box):
    assert box.button(QMessageBox.StandardButton.Yes).isDefault()


def test_escape_answers_no(box):
    QTest.keyClick(box, Qt.Key.Key_Escape)

    assert box.clickedButton() is box.button(QMessageBox.StandardButton.No)


def test_the_box_asks_the_question_under_its_title(box):
    assert (box.windowTitle(), box.text()) == ("Close It", "Are you sure?")


@pytest.mark.parametrize(("answer", "is_yes"), [
    (QMessageBox.StandardButton.Yes, True),
    (QMessageBox.StandardButton.No, False),
])
def test_asked_is_whether_the_answer_was_yes(qapp, monkeypatch, answer, is_yes):
    questions_answered(monkeypatch, answer)

    assert asked(None, "Close It", "Are you sure?") is is_yes


def test_asked_asks_with_yes_as_the_default(qapp, monkeypatch):
    asked_ = questions_answered(monkeypatch, QMessageBox.StandardButton.No)

    asked(None, "Close It", "Are you sure?")

    [question] = asked_
    assert question.default == QMessageBox.StandardButton.Yes


def test_a_box_of_its_own_is_answered_and_recorded_with_its_default(qapp, monkeypatch):
    asked_ = questions_answered(monkeypatch, QMessageBox.StandardButton.No)

    answer = yes_or_no(None, "Close It", "Are you sure?").exec()

    assert answer == QMessageBox.StandardButton.No
    assert asked_ == [Asked(None, "Close It", "Are you sure?", QMessageBox.StandardButton.Yes)]


SCREEN = QRect(0, 0, 1920, 1080)


def test_a_question_is_centered_on_the_point_it_was_asked_at():
    assert placed_at(QPoint(900, 500), QSize(300, 120), SCREEN) == QPoint(750, 440)


def test_a_question_asked_near_a_screen_edge_stays_wholly_on_that_screen():
    assert placed_at(QPoint(1910, 5), QSize(300, 120), SCREEN) == QPoint(1620, 0)
    assert placed_at(QPoint(-1915, 1075), QSize(300, 120), QRect(-1920, 0, 1920, 1080)) ==         QPoint(-1920, 960)


def test_a_question_asked_at_a_point_has_yes_as_the_default(qapp, monkeypatch):
    over = QWidget()
    asked_ = questions_answered(monkeypatch, QMessageBox.StandardButton.No)

    asked_at(QPoint(900, 500), over, "Clear ComfyUI's queue", "Clear it?")

    [box] = asked_
    assert box.default == QMessageBox.StandardButton.Yes
    over.deleteLater()


def test_a_question_asked_at_a_point_is_placed_there_before_it_opens(qapp, monkeypatch):
    over = QWidget()
    placed_before_opening = []

    def opening(box):
        placed_before_opening.append(box.testAttribute(Qt.WidgetAttribute.WA_Moved))
        return QMessageBox.StandardButton.No
    monkeypatch.setattr(QMessageBox, "exec", opening)

    asked_at(QPoint(900, 500), over, "Clear ComfyUI's queue", "Clear it?")

    assert placed_before_opening == [True]
    over.deleteLater()
